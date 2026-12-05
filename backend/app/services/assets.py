"""Persist question images in the database; restore them to disk on demand."""
import logging
from pathlib import Path

from sqlalchemy import select

logger = logging.getLogger(__name__)


def _read_new(directory, known):
    return [(path.name, path.read_bytes()) for path in directory.glob("*.png") if path.name not in known]


async def persist_assets(upload_dir):
    """Copy every image in the questions folder that the database does not have yet."""
    import asyncio

    from app.db import SessionLocal
    from app.models.asset import QuestionAsset
    directory = Path(upload_dir) / "questions"
    if not directory.is_dir():
        return 0
    try:
        async with SessionLocal() as db:
            known = set((await db.execute(select(QuestionAsset.filename))).scalars().all())
            new = await asyncio.to_thread(_read_new, directory, known)
            for name, data in new:
                db.add(QuestionAsset(filename=name, content=data))
            await db.commit()
            return len(new)
    except Exception:
        logger.exception("Could not copy question images to the database")
        return 0


async def restore_asset(filename, upload_dir, db):
    """Return the image path, rebuilding the file from the database after a restart."""
    from app.models.asset import QuestionAsset
    path = Path(upload_dir) / "questions" / filename
    if path.is_file():
        return path
    row = await db.get(QuestionAsset, filename)
    if row is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(row.content)
    return path


_MAX_KEPT_BYTES = 40 * 1024 * 1024
_RESUME_TASKS = []


async def store_paper_file(paper_id, file_path):
    """Keep the upload in the database until processing ends (files up to 40 MB)."""
    import asyncio

    from app.db import SessionLocal
    from app.models.asset import PaperFile
    try:
        path = Path(file_path)
        if not path.is_file() or path.stat().st_size > _MAX_KEPT_BYTES:
            return False
        data = await asyncio.to_thread(path.read_bytes)
        async with SessionLocal() as db:
            await db.merge(PaperFile(paper_id=paper_id, content=data))
            await db.commit()
        return True
    except Exception:
        logger.exception("Could not keep the upload for restart recovery")
        return False


async def drop_paper_file(paper_id):
    from sqlalchemy import delete

    from app.db import SessionLocal
    from app.models.asset import PaperFile
    try:
        async with SessionLocal() as db:
            await db.execute(delete(PaperFile).where(PaperFile.paper_id == paper_id))
            await db.commit()
    except Exception:
        logger.exception("Could not remove the kept upload")


async def resume_unfinished():
    """After a restart, run again every upload that was cut off. One at a time."""
    import asyncio
    import json

    from app.config import get_settings
    from app.db import SessionLocal
    from app.models.asset import PaperFile
    from app.models.paper import Paper, PaperStatus
    from app.services.llm_extractor import process_paper, set_paper_progress
    settings = get_settings()
    try:
        async with SessionLocal() as db:
            papers = (await db.execute(
                select(Paper).where(Paper.status.in_([PaperStatus.uploading, PaperStatus.processing]))
            )).scalars().all()
            todo = []
            for paper in papers:
                row = await db.get(PaperFile, paper.id)
                if row is None or not paper.file_path:
                    meta = json.loads(paper.meta or "{}")
                    meta["processing_error"] = ("Processing was interrupted by a server restart and the file was not kept. "
                                                "Please upload it again.")
                    paper.meta = json.dumps(meta)
                    paper.status = PaperStatus.failed
                    continue
                path = Path(paper.file_path)
                if not path.is_file():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(row.content)
                todo.append((paper.id, str(path)))
            await db.commit()
        for paper_id, path in todo:
            set_paper_progress(paper_id, 5, "Resuming after a server restart")
            _RESUME_TASKS.append(asyncio.create_task(process_paper(paper_id, path, settings)))
        if todo:
            logger.info("Resumed %s unfinished upload(s)", len(todo))
    except Exception:
        logger.exception("Could not resume unfinished uploads")
