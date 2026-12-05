from datetime import datetime
import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db import get_db
from app.models.attempt import Attempt, AttemptAnswer
from app.models.paper import Paper
from app.models.question import Option, Question
from app.models.user import User
from app.schemas.attempts import (
    AnswerResultItem,
    AttemptHistory,
    AttemptRead,
    AttemptResult,
    AttemptSubmit,
)
from app.schemas.questions import OptionRead, QuestionRead

router = APIRouter(tags=["attempts"])


@router.post("/start/{paper_id}", status_code=status.HTTP_201_CREATED)
async def start_attempt(
    paper_id: int,
    paper_set: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Create a new attempt and return attempt_id + questions (answers hidden).
    Optional query param ?paper_set=<label> to filter to a specific paper set.
    """
    # Verify paper exists
    paper_result = await db.execute(select(Paper).where(Paper.id == paper_id))
    paper: Paper | None = paper_result.scalar_one_or_none()
    if not paper or paper.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paper not found")

    # Fetch questions (optionally filtered by set)
    stmt = select(Question).where(Question.paper_id == paper_id)
    if paper_set:
        stmt = stmt.where(Question.paper_set == paper_set)
    stmt = stmt.order_by(Question.question_number)
    q_result = await db.execute(stmt)
    questions = q_result.scalars().all()

    if not questions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Paper has no questions yet. Wait for processing to complete.",
        )

    if paper.status != "ready":
        raise HTTPException(status_code=422, detail="This paper is not ready. Review processing status first.")
    # Create attempt
    attempt = Attempt(
        user_id=current_user.id,
        paper_id=paper_id,
        started_at=datetime.utcnow(),
        total_questions=len(questions),
        status="in_progress",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(attempt)
    await db.flush()
    for q in questions:
        db.add(AttemptAnswer(attempt_id=attempt.id, question_id=q.id))
    await db.commit()
    await db.refresh(attempt)

    return {
        "attempt_id": attempt.id,
        "paper_id": paper_id,
        "total_questions": len(questions),
        "started_at": attempt.started_at.isoformat(),
        "questions": await _test_questions(db, questions),
        "duration_seconds": _get_duration_from_paper(paper),
    }


@router.get("/{attempt_id}/questions")
async def get_attempt_questions(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_attempt(attempt_id, current_user.id, db)
    rows = await db.scalars(
        select(Question).join(AttemptAnswer, AttemptAnswer.question_id == Question.id)
        .where(AttemptAnswer.attempt_id == attempt_id).order_by(Question.question_number)
    )
    return await _test_questions(db, rows.all())


async def _options_by_question(db, question_ids):
    """Fetch options for many questions in one query (avoids one round trip per question)."""
    out: dict[int, list] = {}
    if not question_ids:
        return out
    rows = await db.execute(
        select(Option).where(Option.question_id.in_(question_ids)).order_by(Option.question_id, Option.label)
    )
    for o in rows.scalars().all():
        out.setdefault(o.question_id, []).append(o)
    return out


async def _test_questions(db, questions):
    from app.services.math_text import source_formatter
    paper = await db.get(Paper, questions[0].paper_id) if questions else None
    format_text = source_formatter(paper.file_path if paper else None)
    from app.services.sections import question_section
    categories = json.loads(paper.meta or "{}").get("categories", []) if paper else []
    # Build question list WITHOUT revealing correct answers
    questions_out: list[dict] = []
    _opts_by_q = await _options_by_question(db, [x.id for x in questions])
    for q in questions:
        opts = _opts_by_q.get(q.id, [])
        # Hide is_correct and correct_option_id
        safe_opts = [
            OptionRead(id=o.id, label=o.label, option_text=format_text(o.option_text), image_url=o.image_url, is_correct=False)
            for o in opts
        ]
        questions_out.append(
            {
                "id": q.id,
                "question_number": q.question_number,
                "paper_set": q.paper_set,
                "section": question_section(categories, q.question_number, q.paper_set),
                "question_text": format_text(q.question_text),
                "question_type": q.question_type,
                "explanation": None,
                "correct_option_id": None,
                "image_url": q.image_url,
                "options": [o.model_dump() for o in safe_opts],
            }
        )

    return questions_out


def _get_duration_from_paper(paper: Paper) -> int | None:
    """Extract duration_seconds from paper.meta if available."""
    if not paper.meta:
        return None
    try:
        meta = json.loads(paper.meta)
        mins = meta.get("duration_minutes")
        if mins:
            return int(mins) * 60
    except Exception:
        pass
    return None


@router.post("/{attempt_id}/submit", response_model=AttemptRead)
async def submit_attempt(
    attempt_id: int,
    payload: AttemptSubmit,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AttemptRead:
    """Save all answers, calculate score, and mark the attempt as completed."""
    attempt = await _get_owned_attempt(attempt_id, current_user.id, db)

    if attempt.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This attempt has already ended.",
        )

    claimed = await db.execute(update(Attempt).where(
        Attempt.id == attempt.id, Attempt.status == "in_progress"
    ).values(status="submitting"))
    if claimed.rowcount != 1:
        raise HTTPException(status_code=409, detail="This attempt has already ended.")

    recorded = (await db.execute(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id))).scalars().all()
    if not recorded or len(recorded) != attempt.total_questions:
        raise HTTPException(status_code=409, detail="This attempt predates the safety update. Please start a new attempt.")
    allowed = {answer.question_id: answer for answer in recorded}
    ids = [answer.question_id for answer in payload.answers]
    if len(ids) != len(set(ids)) or any(i not in allowed for i in ids):
        raise HTTPException(status_code=422, detail="Answers must reference distinct questions from this attempt.")
    question_rows = (await db.execute(select(Question).where(Question.id.in_(allowed), Question.paper_id == attempt.paper_id))).scalars().all()
    questions = {q.id: q for q in question_rows}
    if len(questions) != len(allowed):
        raise HTTPException(status_code=409, detail="The source paper changed. Please start a new attempt.")
    option_rows = (await db.execute(select(Option).where(Option.question_id.in_(allowed)))).scalars().all()
    option_ids = {o.id: o.question_id for o in option_rows}
    # Validate every answer before changing any row.
    for answer in payload.answers:
        if answer.selected_option_id is not None and option_ids.get(answer.selected_option_id) != answer.question_id:
            raise HTTPException(status_code=422, detail="Selected option does not belong to this question.")
        if answer.time_spent_seconds is not None and answer.time_spent_seconds < 0:
            raise HTTPException(status_code=422, detail="Time spent cannot be negative.")
    correct_count = 0
    for answer in payload.answers:
        row = allowed[answer.question_id]
        question = questions[answer.question_id]
        row.selected_option_id = answer.selected_option_id
        row.time_spent_seconds = answer.time_spent_seconds
        row.is_correct = None
        if answer.selected_option_id is not None and question.correct_option_id is not None:
            row.is_correct = int(answer.selected_option_id == question.correct_option_id)
            correct_count += int(row.is_correct)
    total = attempt.total_questions
    fully_keyed = all(q.correct_option_id is not None for q in questions.values())
    score = correct_count / total * 100 if total and fully_keyed else None

    attempt.score = score
    attempt.submitted_at = datetime.utcnow()
    attempt.status = "completed"
    attempt.updated_at = datetime.utcnow()

    await db.commit()
    await db.refresh(attempt)
    return AttemptRead.model_validate(attempt)


@router.post("/{attempt_id}/discontinue")
async def discontinue_attempt(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    attempt = await _get_owned_attempt(attempt_id, current_user.id, db)
    if attempt.status == "discontinued":
        return {"id": attempt.id, "status": "discontinued"}
    result = await db.execute(update(Attempt).where(
        Attempt.id == attempt.id, Attempt.status == "in_progress"
    ).values(status="discontinued", updated_at=datetime.utcnow()))
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="This attempt has already ended.")
    await db.commit()
    return {"id": attempt.id, "status": "discontinued"}


@router.get("/{attempt_id}/result", response_model=AttemptResult)
async def get_attempt_result(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AttemptResult:
    """Return score and per-question breakdown with correct answers revealed."""
    attempt = await _get_owned_attempt(attempt_id, current_user.id, db)

    if attempt.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Attempt has not been submitted yet.",
        )

    # Fetch all answers for this attempt
    aa_result = await db.execute(
        select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)
    )
    attempt_answers = aa_result.scalars().all()

    answer_items: list[AnswerResultItem] = []
    from app.services.math_text import source_formatter
    paper = await db.get(Paper, attempt.paper_id)
    format_text = source_formatter(paper.file_path if paper else None)
    _qs = (await db.execute(
        select(Question).where(Question.id.in_([a.question_id for a in attempt_answers]), Question.paper_id == attempt.paper_id)
    )).scalars().all() if attempt_answers else []
    _q_by_id = {x.id: x for x in _qs}
    _opts_by_q = await _options_by_question(db, list(_q_by_id))
    for aa in attempt_answers:
        question: Question | None = _q_by_id.get(aa.question_id)
        if not question:
            continue

        opts = _opts_by_q.get(question.id, [])
        opts_read = [OptionRead.model_validate(o).model_copy(update={"option_text": format_text(o.option_text)}) for o in opts]

        answer_items.append(
            AnswerResultItem(
                question_id=question.id,
                question_text=format_text(question.question_text),
                selected_option_id=aa.selected_option_id,
                correct_option_id=question.correct_option_id,
                is_correct=bool(aa.is_correct) if aa.is_correct is not None else None,
                explanation=question.explanation,
                image_url=question.image_url,
                options=opts_read,
            )
        )

    return AttemptResult(
        attempt=AttemptRead.model_validate(attempt),
        answers=answer_items,
    )


@router.get("/history", response_model=list[AttemptHistory])
async def attempt_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AttemptHistory]:
    """List all past attempts for the current user, with paper title."""
    result = await db.execute(
        select(Attempt, Paper.title.label("paper_title"))
        .join(Paper, Paper.id == Attempt.paper_id)
        .where(Attempt.user_id == current_user.id)
        .order_by(Attempt.started_at.desc())
    )
    rows = result.all()
    return [
        AttemptHistory(
            id=attempt.id,
            paper_id=attempt.paper_id,
            paper_title=paper_title,
            score=attempt.score,
            total_questions=attempt.total_questions,
            started_at=attempt.started_at,
            submitted_at=attempt.submitted_at,
            status=attempt.status,
        )
        for attempt, paper_title in rows
    ]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_owned_attempt(attempt_id: int, user_id: int, db: AsyncSession) -> Attempt:
    result = await db.execute(select(Attempt).where(Attempt.id == attempt_id))
    attempt: Attempt | None = result.scalar_one_or_none()
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found")
    if attempt.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return attempt
