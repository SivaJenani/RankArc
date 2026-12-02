import asyncio
import json
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from app.core.security import get_current_user
from app.db import get_db
from app.models.profile import AspirantProfile
from app.models.user import User
from app.services.parser import extract_text
from app.services.syllabus import syllabus_error

router = APIRouter(tags=["profile"])


def profile_read(profile):
    return {"exam": profile.exam if profile else "",
            "syllabus_filename": profile.syllabus_filename if profile else None}


@router.get("/")
async def get_profile(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return profile_read(await db.get(AspirantProfile, user.id))


@router.put("/")
async def save_profile(
    request: Request,
    exam_type: str = Form(...),
    custom_exam: str = Form(default=""),
    syllabus: UploadFile | None = File(default=None),
    syllabus_text: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if exam_type not in {"TNPSC", "SSC", "UPSC", "Other"}:
        raise HTTPException(422, "Select TNPSC, SSC, UPSC or Other.")
    exam = custom_exam.strip() if exam_type == "Other" else exam_type
    if not 2 <= len(exam) <= 120:
        raise HTTPException(422, "Enter an exam name between 2 and 120 characters.")
    text = None
    filename = None
    if syllabus_text is None and 'syllabus_text' in await request.form():
        syllabus_text = ''
    if syllabus and syllabus_text is not None:
        raise HTTPException(422, "Choose either a syllabus file or pasted text, not both.")
    if syllabus_text is not None:
        text = syllabus_text.strip()
        filename = "Pasted syllabus text"
    if syllabus:
        filename = Path((syllabus.filename or "").replace("\\", "/")).name[:255]
        suffix = Path(filename).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt"}:
            raise HTTPException(422, "Upload the official syllabus as a PDF, DOCX or TXT file.")
        content = await syllabus.read(10 * 1024 * 1024 + 1)
        if not content or len(content) > 10 * 1024 * 1024:
            raise HTTPException(422, "Upload a nonempty syllabus under 10 MB.")
        if suffix == ".pdf":
            import fitz
            try:
                with fitz.open(stream=content, filetype="pdf") as document:
                    if document.needs_pass or len(document) > 300:
                        raise ValueError("Locked or too long")
            except Exception as exc:
                raise HTTPException(422, "Upload a valid, unlocked syllabus PDF of at most 300 pages.") from exc
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / f"syllabus{suffix}"
            path.write_bytes(content)
            try:
                text = (content.decode("utf-8-sig") if suffix == ".txt"
                        else await asyncio.to_thread(extract_text, str(path)))
                if "\x00" in text:
                    raise ValueError("Binary text")
            except Exception as exc:
                raise HTTPException(422, "The syllabus could not be read. Upload a searchable PDF, DOCX or UTF-8 TXT file.") from exc
    if text is not None:
        if len(text.strip()) < 40 or len(text) > 500_000:
            raise HTTPException(422, "Upload a readable syllabus containing its subject and topic details (up to 500,000 characters).")
        if error := syllabus_error(text):
            raise HTTPException(422, error)
    profile = await db.get(AspirantProfile, user.id, with_for_update=True)
    syllabus_changed = text is not None or (profile is not None and profile.exam != exam)
    if not profile:
        profile = AspirantProfile(user_id=user.id, exam=exam)
        db.add(profile)
    if profile.exam != exam:
        profile.syllabus_text = None
        profile.syllabus_filename = None
    profile.exam = exam
    if text is not None:
        profile.syllabus_text = text
        profile.syllabus_filename = filename
    if syllabus_changed:
        # Saved comparisons refer to the previous syllabus, even when a new
        # document has the same filename. Do not keep showing stale matches.
        from app.models.paper import Paper
        papers = (await db.execute(select(Paper).where(Paper.owner_id == user.id))).scalars()
        for paper in papers:
            try:
                metadata = json.loads(paper.meta or '{}')
            except (ValueError, TypeError):
                continue
            if isinstance(metadata, dict) and 'syllabus_review' in metadata:
                del metadata['syllabus_review']
                paper.meta = json.dumps(metadata)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Your profile changed in another request. Please save again.") from exc
    return profile_read(profile)
