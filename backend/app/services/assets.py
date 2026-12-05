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
