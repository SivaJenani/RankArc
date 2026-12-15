"""Background extraction with local parsers/OCR only. No external model calls."""
import asyncio
import json
import logging
import re
import traceback
from datetime import datetime
from typing import Any

from sqlalchemy import select

from app.services.local_extractor import extract_questions

logger = logging.getLogger(__name__)
_PAPER_PROGRESS: dict[int, dict[str, Any]] = {}
# Set once a paper starts processing: keeps the same percentage on the paper row,
# so a restart or a second worker cannot lose it and the UI keeps its progress.
_PROGRESS_WRITER = None
_PROCESSING_LOCK = asyncio.Lock()

# A PDF that is nothing but page images can only be read by the last-resort OCR,
# which needs minutes per page on free compute. Past this size the upload cannot
# finish, so say so at once instead of leaving the paper "processing" for hours.
NO_TEXT_MESSAGE = ("No text could be read from this PDF. It looks like page images only. "
                   "Upload the original PDF, not a compressed or scanned copy.")
NO_QUESTIONS_MESSAGE = ("Text was read, but the questions could not be identified. "
                        "The numbering or layout may be unusual.")
# A long paper is read to the end: the page count no longer fails the upload and
# the OCR has no time budget. Progress on the paper row is what tells the user it
# is still working, instead of a timeout turning an hour of work into a failure.


def _pdf_details(file_path):
    """Measured shape of a PDF: pages, text characters, producer, fonts, ToUnicode."""
    empty = {"pages": 0, "characters": 0, "producer": "", "fonts": 0, "tounicode": False}
    if not file_path.lower().endswith(".pdf"):
        return empty
    try:
        import fitz
        with fitz.open(file_path) as doc:
            pages = len(doc)
            characters = sum(len("".join(page.get_text().split())) for page in doc)
            producer = (doc.metadata or {}).get("producer") or ""
            fonts = 0
            tounicode = False
            for page in doc:
                found = page.get_fonts()
                fonts += len(found)
                if found and not tounicode:
                    for entry in found:
                        try:
                            if doc.xref_get_key(entry[0], "ToUnicode")[0] != "null":
                                tounicode = True
                                break
                        except Exception:
                            continue
                if fonts and tounicode:
                    break
        return {"pages": pages, "characters": characters, "producer": producer,
                "fonts": fonts, "tounicode": tounicode}
    except Exception:
        return empty


def _pdf_shape(file_path):
    """(page count, has a usable text layer, producer, details); (0, True, "", details) if unreadable."""
    details = _pdf_details(file_path)
    if not details["pages"]:
        return 0, True, "", details
    return details["pages"], details["characters"] >= 200, details["producer"], details


def _file_diagnostic(file_path):
    """What the row should record about a file that failed, so the cause stays checkable."""
    import os
    details = _pdf_details(file_path)
    try:
        size = os.path.getsize(file_path)
    except OSError:
        size = None
    return {"bytes": size, **details}


def set_paper_progress(paper_id, progress, step):
    """Record progress in memory and, when a writer is installed, on the paper row."""
    value = max(0, min(100, progress))
    _PAPER_PROGRESS[paper_id] = {"progress": value, "step": step}
    writer = _PROGRESS_WRITER
    if writer is not None:
        try:
            writer(paper_id, value, step)
        except Exception:  # bookkeeping must never break the extraction itself
            logger.debug("Progress write skipped for paper %s", paper_id, exc_info=True)


def get_paper_progress(paper_id):
    return _PAPER_PROGRESS.get(paper_id, {"progress": 0, "step": "Waiting for processing"})


async def _store_progress(paper_id, progress, step):
    """Write the percentage and step onto the paper row itself."""
    import time

    from app.db import SessionLocal
    from app.models.paper import Paper
    try:
        async with SessionLocal() as db:
            paper = await db.get(Paper, paper_id)
            if paper is None or paper.status not in ("processing", "uploading"):
                return
            meta = json.loads(paper.meta or "{}")
            meta["progress"] = int(progress)
            meta["progress_step"] = step
            meta["progress_at"] = time.time()
            paper.meta = json.dumps(meta)
            await db.commit()
    except Exception:
        logger.debug("Could not store progress for paper %s", paper_id, exc_info=True)


def _progress_writer(loop):
    """Throttled writer: at most one row update every five seconds, and on 100%."""
    import time
    state = {"at": 0.0, "value": -1}

    def write(paper_id, progress, step):
        now = time.monotonic()
        if progress == state["value"] or (now - state["at"] < 5 and progress < 100):
            return
        state.update(at=now, value=progress)
        asyncio.run_coroutine_threadsafe(_store_progress(paper_id, progress, step), loop)

    return write


def extract_meta_and_questions(raw_text, api_key="", paper_id=None):
    # api_key remains an ignored compatibility parameter. Never spend credits.
    return extract_questions(raw_text)


def _read_document_primary(file_path, paper_id, settings, selected_exam=None):
    import fitz
    from app.services.parser import extract_text
    from app.services.scan_extractor import extract_scanned_paper
    from app.services.column_extractor import is_column_paper, extract_column_paper
    from app.services.numbered_paper import extract_numbered_paper
    from app.services.response_sheet import is_response_sheet, extract_response_sheet
    if file_path.lower().endswith(".pdf"):
        with fitz.open(file_path) as doc:
            if doc.needs_pass:
                raise ValueError("This PDF is locked. Upload an unlocked copy.")
            if len(doc) > 300:
                raise ValueError("Split this document into files of at most 300 pages.")
            if is_response_sheet(doc):
                return extract_response_sheet(file_path, paper_id, settings.upload_dir,
                                              lambda p, s: set_paper_progress(paper_id, p, s))
            # Searchable papers can contain diagrams and full-page adverts. Keep
            # their native text when questions use Q1 / choices 1-5 / Answer: 1.
            native_text = "\n".join(page.get_text() for page in doc)
            numbered_questions = re.findall(r"(?m)^\s*Q\s*\d{1,4}\s*[.)]", native_text)
            numbered_answers = re.findall(r"(?im)^\s*Answer\s*:\s*[1-5]\b", native_text)
            if len(numbered_questions) >= 3 and len(numbered_answers) >= 3:
                return extract_numbered_paper(file_path, paper_id, settings.upload_dir,
                                              lambda p, s: set_paper_progress(paper_id, p, s))
            if is_column_paper(doc):
                return extract_column_paper(file_path, paper_id, settings.upload_dir,
                                            lambda p, s: set_paper_progress(paper_id, p, s))
            # A scanned page anywhere, not just the cover, selects image-first mode.
            any_graphics = any(bool(p.get_images()) or bool(p.get_drawings()) for p in doc)
            scanned = any(len(p.get_text().strip()) < 40 and bool(p.get_images()) for p in doc)
        if scanned or any_graphics:
            return extract_scanned_paper(file_path, paper_id, settings.upload_dir,
                                        lambda p, s: set_paper_progress(paper_id, p, s), selected_exam)
    raw = extract_text(file_path)
    if not raw.strip():
        raise ValueError("No readable content found. Upload a clearer scan, searchable PDF or DOCX.")
    set_paper_progress(paper_id, 75, "Splitting questions and preserving options")
    return extract_questions(raw)


_FATAL_HINTS = ("pdf is locked", "unlocked", "password protected", "at most 300")


def _fallback_readers(file_path, paper_id, settings, selected_exam):
    def plain_text():
        from app.services.parser import extract_text
        raw = extract_text(file_path)
        if not raw.strip():
            raise ValueError("No readable text.")
        return extract_questions(raw)

    def attach_figures(meta, questions):
        """Crop the page's figures and give each one to its question."""
        try:
            from app.services.figure_regions import attach_figure_images
            set_paper_progress(paper_id, 80, "Cropping figures")
            added = attach_figure_images(file_path, paper_id, settings.upload_dir, questions)
            if added:
                meta.setdefault("warnings", []).append(
                    f"{added} figure(s) were cropped from the page for their questions.")
        except Exception:
            logger.exception("Figures could not be cropped; the questions are still saved")
        return meta, questions

    def scanned():
        from app.services.scan_extractor import extract_scanned_paper
        meta, questions = extract_scanned_paper(file_path, paper_id, settings.upload_dir,
                                                lambda p, s: set_paper_progress(paper_id, p, s), selected_exam)
        return attach_figures(meta, questions)

    def ocr_worker():
        """Read the paper on the GitHub Actions worker. Raises when it is not usable,
        so the local readers below run exactly as they did before."""
        from app.services.ocr_worker import worker_text
        result = worker_text(file_path, paper_id, lambda p, s: set_paper_progress(paper_id, p, s))
        if result is None:
            raise ValueError("The OCR worker is not available.")
        raw, crops = result
        meta, questions = extract_questions(raw, tolerant=True)
        if not questions:
            raise ValueError(NO_QUESTIONS_MESSAGE)
        # The worker sends only where each question sits on the page; the crop
        # itself is cut here, with the same boundaries the local reader uses.
        # The worker sends where each question sits, but a band crop repeats the
        # question text in the test view. Figures are found from the page itself.
        attach_figures(meta, questions)
        meta["extraction_method"] = "github-actions-ocr"
        meta["warnings"].append("This file was read on the OCR worker. Check every question against the PDF.")
        return meta, questions

    def ocr_tolerant():
        from app.services.ocr_fallback import ocr_pdf_text
        # No time budget: a long paper is read to the end and reports progress.
        raw = ocr_pdf_text(file_path, lambda p, s: set_paper_progress(paper_id, p, s),
                           tamil=bool(selected_exam and selected_exam.upper().startswith("TNPSC")),
                           budget_seconds=None)
        meta, questions = extract_questions(raw, tolerant=True)
        if not questions:
            pages, has_text, producer, details = _pdf_shape(file_path)
            raise ValueError(NO_TEXT_MESSAGE if not has_text else NO_QUESTIONS_MESSAGE)
        meta["extraction_method"] = "column-aware-ocr"
        meta["warnings"].append("This file was read with the fallback reader. Check every question against the PDF.")
        return attach_figures(meta, questions)

    # The worker goes first when it is switched on: it reads the whole paper in
    # minutes instead of an hour on this instance. Anything wrong with it and
    # the readers below behave exactly as they did before.
    readers = [("ocr-worker", ocr_worker), ("plain-text", plain_text),
               ("scan", scanned), ("ocr-text", ocr_tolerant)]
    return tuple(readers)


def _pdf_has_no_text(file_path, pages: int = 3, min_chars: int = 100) -> bool:
    """True when the opening pages carry almost no text layer, i.e. a scan."""
    import fitz
    try:
        with fitz.open(file_path) as doc:
            sample = "".join(page.get_text() for page in list(doc)[:pages])
    except Exception:
        return False
    return len(sample.strip()) < min_chars


def _read_document(file_path, paper_id, settings, selected_exam=None):
    """Try the specialised reader first, then simpler readers, so one parser's
    bug or strict layout rule never blocks a valid upload."""
    import gc
    # A paper with no text layer goes to the OCR worker first: it reads the whole
    # paper in minutes instead of an hour on this instance. If the worker is off
    # or anything about it fails, the local readers below run exactly as before.
    tried_worker = False
    if file_path.lower().endswith(".pdf"):
        try:
            from app.services.ocr_worker import worker_enabled
            if worker_enabled() and _pdf_has_no_text(file_path):
                tried_worker = True
                for name, reader in _fallback_readers(file_path, paper_id, settings, selected_exam):
                    if name == "ocr-worker":
                        return reader()
        except Exception:
            logger.exception("The OCR worker could not read this paper; reading locally")
    try:
        result = _read_document_primary(file_path, paper_id, settings, selected_exam)
        # Ask a second reader when pages continue a question, and also when the
        # question numbering did not make sense (most numbers looked like starts
        # were thrown away), because a wrong split loses whole questions.
        needs_check = (result[0].get("continuation_pages")
                       or result[0].get("question_starts_reliable") is False)
        if not (file_path.lower().endswith(".pdf") and needs_check):
            return result
        # Pages that only continue earlier questions suggest a layout the scan reader
        # may under-read. Keep the best of the readers by question count.
        best = result
        gc.collect()
        for name, reader in _fallback_readers(file_path, paper_id, settings, selected_exam):
            if name == "scan" or (name == "ocr-worker" and tried_worker):
                continue
            try:
                set_paper_progress(paper_id, 40, f"Double-checking with another reader ({name})")
                candidate = reader()
                if len(candidate[1]) > len(best[1]):
                    best = candidate
            except Exception as exc:
                logger.warning("Cross-check reader %s failed: %s", name, exc)
            finally:
                gc.collect()
        return best
    except Exception as first:
        if not file_path.lower().endswith(".pdf") or any(h in str(first).lower() for h in _FATAL_HINTS):
            raise
        logger.warning("Primary reader failed (%s: %s); trying fallbacks", type(first).__name__, first)
        # Drop the traceback so page images held by its frames are freed (512MB hosts).
        scan_ran = any("scan_extractor" in frame.filename for frame in traceback.extract_tb(first.__traceback__))
        first.__traceback__ = None
        # An image-only PDF too long for the OCR fallback cannot be read at all on
        # this host. Fail now with the plain reason instead of stalling for hours.
        failures = [first]
        gc.collect()
        for name, reader in _fallback_readers(file_path, paper_id, settings, selected_exam):
            if name == "scan" and scan_ran:
                continue  # the scan reader already ran and failed; do not repeat the OCR
            try:
                set_paper_progress(paper_id, 40, f"Trying another reader ({name})")
                return reader()
            except Exception as exc:
                logger.warning("Fallback %s failed: %s", name, exc)
                exc.__traceback__ = None
                failures.append(exc)
            finally:
                gc.collect()
        # Report the most useful message: the first readable ValueError, else the crash.
        for exc in failures:
            if isinstance(exc, ValueError):
                raise exc
        raise failures[0]


async def process_paper(paper_id, file_path, settings=None):
    from app.config import get_settings
    from app.db import SessionLocal
    from app.models.paper import Paper, PaperStatus
    from app.models.question import Option, Question
    settings = settings or get_settings()
    # Installed once per process; it only writes while a paper is processing.
    global _PROGRESS_WRITER
    if _PROGRESS_WRITER is None:
        _PROGRESS_WRITER = _progress_writer(asyncio.get_running_loop())
    set_paper_progress(paper_id, 5, "Queued for local extraction")
    # One OCR job at a time on a small/free instance. Other requests stay responsive.
    async with _PROCESSING_LOCK:
        async with SessionLocal() as db:
            try:
                paper = await db.get(Paper, paper_id)
                if not paper:
                    return
                if paper.status == PaperStatus.ready:
                    return
                existing = (await db.execute(select(Question.id).where(Question.paper_id == paper_id).limit(1))).first()
                if existing:
                    raise ValueError("This upload already has questions. It was not overwritten.")
                paper.status = PaperStatus.processing
                await db.commit()
                set_paper_progress(paper_id, 12, "Reading document locally")
                selected_exam = json.loads(paper.meta or "{}").get("selected_exam")
                detected_exam = None
                if selected_exam:
                    from app.services.exam_validation import validate_document_exam
                    set_paper_progress(paper_id, 13, "Verifying the selected exam")
                    detected_exam = await asyncio.to_thread(validate_document_exam, file_path, selected_exam)
                meta, questions = await asyncio.to_thread(_read_document, file_path, paper_id, settings, selected_exam)
                if selected_exam:
                    meta.update(selected_exam=selected_exam, detected_exam=detected_exam)
                    from app.models.profile import AspirantProfile
                    from app.services.syllabus import evaluate_syllabus, syllabus_error
                    profile = await db.get(AspirantProfile, paper.owner_id)
                    if profile and profile.exam.casefold() == selected_exam.casefold() and profile.syllabus_text:
                        meta["syllabus_review"] = {
                            **({"error": error, "matched_topics": [], "questions_checked": 0}
                               if (error := syllabus_error(profile.syllabus_text))
                               else evaluate_syllabus(profile.syllabus_text, questions)),
                            "exam": profile.exam,
                            "filename": profile.syllabus_filename,
                        }
                set_paper_progress(paper_id, 88, f"Saving {len(questions)} questions")
                # All question writes and metadata commit together. No partial paper.
                paper.meta = json.dumps(meta)
                for entry in questions:
                    question = Question(paper_id=paper_id, question_number=entry["question_number"],
                        question_text=entry["question_text"], question_type=entry.get("question_type", "mcq"),
                        image_url=entry.get("image_url"), explanation=entry.get("explanation"),
                        paper_set=entry.get("paper_set"), created_at=datetime.utcnow(), updated_at=datetime.utcnow())
                    db.add(question)
                    await db.flush()
                    for item in entry["options"]:
                        option = Option(question_id=question.id, label=item["label"], option_text=item["option_text"],
                                        image_url=item.get("image_url"), is_correct=item.get("is_correct", False))
                        db.add(option)
                        await db.flush()
                        if option.is_correct:
                            question.correct_option_id = option.id
                paper.status = PaperStatus.needs_review if meta.get("pending_verification") else PaperStatus.ready
                paper.updated_at = datetime.utcnow()
                await db.commit()
                from app.services.assets import persist_assets
                await persist_assets(settings.upload_dir)
                step = (f"Review {len(meta['pending_verification'])} extracted questions against the PDF before testing."
                        if meta.get("pending_verification") else f"Ready: {len(questions)} questions.")
                set_paper_progress(paper_id, 100, step)
                from app.services.assets import drop_paper_file
                await drop_paper_file(paper_id)
            except Exception as exc:
                await db.rollback()
                logger.exception("Extraction failed for paper %s", paper_id)
                # Do not leak paths, stack traces or server configuration to the UI.
                reason = str(exc) if isinstance(exc, ValueError) else "The document could not be processed. Try an unlocked, valid PDF or DOCX."
                paper = await db.get(Paper, paper_id)
                if paper:
                    paper.status = PaperStatus.failed
                    failure_meta = json.loads(paper.meta or "{}")
                    failure_meta["processing_error"] = reason
                    # Record the measurements so the failure can be answered from the
                    # row itself, without the file: size, pages, characters, fonts.
                    failure_meta["file_diagnostic"] = await asyncio.to_thread(_file_diagnostic, file_path)
                    from app.models.asset import PaperFile
                    failure_meta["upload_kept"] = (await db.get(PaperFile, paper_id)) is not None
                    from app.services.exam_validation import ExamValidationError
                    if isinstance(exc, ExamValidationError):
                        failure_meta["exam_validation"] = exc.details
                    paper.meta = json.dumps(failure_meta)
                    await db.commit()
                set_paper_progress(paper_id, 0, reason)
                # The upload is kept when a paper fails so the cause stays checkable;
                # it is dropped only once a paper has been read successfully.
