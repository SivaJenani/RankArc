"""Hand a scanned paper to the GitHub Actions OCR worker, with a local fallback.

The worker is off unless OCR_WORKER_ENABLED is true and the GitHub token, repo
and shared secret are all set. If it is off, unset, refused, silent for too
long, or reports a failure, this returns None and the caller reads the paper
locally with Tesseract exactly as it does today. A paper is never lost to the
worker.

Nothing about a paper is stored on GitHub. The runner fetches the PDF from this
process at /api/ocr/jobs/{job}/source, authenticated with the shared secret, and
posts the text back to /api/ocr/jobs/{job}/result. Only a job that is waiting
right now can be served, and the job disappears once it is done.
"""
from __future__ import annotations

import hmac
import json
import logging
import secrets
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


@dataclass
class Job:
    job_id: str
    paper_id: int
    file_path: str
    created_at: float = field(default_factory=time.time)
    text: str = ""
    crops: list = field(default_factory=list)
    state: str = ""
    error: str = ""
    event: threading.Event = field(default_factory=threading.Event)


_JOBS: dict[str, Job] = {}
_LOCK = threading.Lock()


def worker_enabled() -> bool:
    from app.config import get_settings

    s = get_settings()
    return bool(
        s.ocr_worker_enabled
        and s.github_ocr_token
        and s.ocr_worker_secret
        and s.ocr_worker_base_url
    )


def secret_ok(given: str | None) -> bool:
    from app.config import get_settings

    expected = get_settings().ocr_worker_secret
    if not expected or not given:
        return False
    return hmac.compare_digest(given, expected)


def register(paper_id: int, file_path: str) -> Job:
    job = Job(job_id=secrets.token_hex(8), paper_id=paper_id, file_path=str(file_path))
    with _LOCK:
        _JOBS[job.job_id] = job
    return job


def get_job(job_id: str) -> Job | None:
    with _LOCK:
        return _JOBS.get(job_id)


def forget(job_id: str) -> None:
    with _LOCK:
        _JOBS.pop(job_id, None)


def deliver(job_id: str, payload: dict) -> bool:
    job = get_job(job_id)
    if job is None:
        return False
    job.state = str(payload.get("state") or "")
    job.text = payload.get("text") or ""
    crops = payload.get("crops")
    job.crops = crops if isinstance(crops, list) else []
    job.error = str(payload.get("error") or "")
    job.event.set()
    return True


def _dispatch(job_id: str) -> None:
    from app.config import get_settings

    s = get_settings()
    url = (
        f"{GITHUB_API}/repos/{s.github_ocr_repo}/actions/workflows/"
        f"{s.github_ocr_workflow}/dispatches"
    )
    body = json.dumps(
        {
            "ref": s.github_ocr_ref,
            "inputs": {"mode": "job", "job": job_id, "dpi": str(s.ocr_worker_dpi)},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {s.github_ocr_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "rankarc-ocr-worker/1",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()


def worker_text(file_path, paper_id: int, progress=None) -> tuple[str, list] | None:
    """OCR text and crop geometry from the worker, or None to read it locally."""
    from app.config import get_settings

    if not worker_enabled():
        return None
    s = get_settings()
    job = register(paper_id, file_path)
    try:
        if progress:
            progress(6, "Queued on the OCR worker")
        try:
            _dispatch(job.job_id)
        except Exception:
            logger.exception("OCR worker dispatch failed; reading locally")
            return None
        if progress:
            progress(8, "Reading on the OCR worker")
        if not job.event.wait(timeout=s.ocr_worker_timeout_seconds):
            logger.warning(
                "OCR worker job %s did not answer within %ss; reading locally",
                job.job_id,
                s.ocr_worker_timeout_seconds,
            )
            return None
        if job.state != "ready" or not job.text:
            logger.warning(
                "OCR worker job %s failed (%s); reading locally",
                job.job_id,
                job.error or job.state or "no state",
            )
            return None
        if progress:
            progress(78, "OCR worker finished")
        return job.text, list(job.crops)
    finally:
        forget(job.job_id)
