"""Endpoints the GitHub Actions OCR worker calls, guarded by the shared secret.

Only a job that is waiting right now can be served, so this cannot be used to
read arbitrary uploads, and the job is dropped once it finishes. The secret is
compared in constant time and never appears in a log line.
"""
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from app.services import ocr_worker

router = APIRouter()


def _authorise(secret: str | None) -> None:
    if not ocr_worker.secret_ok(secret):
        raise HTTPException(status_code=401, detail="Not authorised")


@router.get("/{job_id}/source")
async def job_source(job_id: str, x_worker_secret: str | None = Header(default=None)):
    _authorise(x_worker_secret)
    job = ocr_worker.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="No such job")
    path = Path(job.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The upload is no longer on disk")
    return FileResponse(path, media_type="application/pdf", filename="paper.pdf")


@router.post("/{job_id}/result")
async def job_result(
    job_id: str,
    request: Request,
    x_worker_secret: str | None = Header(default=None),
):
    _authorise(x_worker_secret)
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="The body must be JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="The body must be a JSON object")
    if not ocr_worker.deliver(job_id, payload):
        raise HTTPException(status_code=404, detail="No such job")
    return JSONResponse({"ok": True})
