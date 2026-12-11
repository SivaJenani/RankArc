"""Question images for papers read on the OCR worker.

Paused while the question bands are being rebuilt: the worker's bands do not
line up with the questions on a two column page, so a band crop shows several
questions and its text twice. Until the bands are rectangles that hold exactly
one question, this pass stores no image at all rather than a wrong one.

The crop code stays below, unused, so it comes back with the corrected bands.
"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

CROP_DPI = 200
CROPS_ENABLED = False


def save_crops(pdf_path: str, paper_id: int, upload_dir: str, crops: list[dict]) -> dict[int, str]:
    """Return {question number: image url}. Empty while crops are paused."""
    if not CROPS_ENABLED or not crops:
        return {}
    return _crop_bands(pdf_path, paper_id, upload_dir, crops)


def _crop_bands(pdf_path: str, paper_id: int, upload_dir: str, crops: list[dict]) -> dict[int, str]:
    try:
        import fitz
        from PIL import Image
    except Exception:
        logger.warning("Cropping needs PyMuPDF and Pillow; skipping question images")
        return {}

    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    by_page: dict[int, list[dict]] = {}
    for crop in crops:
        try:
            by_page.setdefault(int(crop["page"]), []).append(crop)
        except (KeyError, TypeError, ValueError):
            continue

    urls: dict[int, str] = {}
    try:
        with fitz.open(pdf_path) as doc:
            for page_number, bands in by_page.items():
                if page_number < 1 or page_number > doc.page_count:
                    continue
                page = doc[page_number - 1]
                pix = page.get_pixmap(dpi=CROP_DPI, colorspace=fitz.csGRAY, alpha=False)
                image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                for band in bands:
                    try:
                        y0 = int(float(band["y0"]) * image.height)
                        y1 = int(float(band["y1"]) * image.height)
                        number = int(band["number"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if y1 - y0 < 8:
                        continue
                    crop = image.crop((0, max(0, y0), image.width, min(image.height, y1)))
                    crop.thumbnail((1500, 4000))
                    filename = uuid.uuid4().hex + ".png"
                    crop.save(output / filename, optimize=True)
                    if number not in urls:
                        urls[number] = f"/api/papers/{paper_id}/assets/{filename}"
    except Exception:
        logger.exception("Could not crop question images; the questions are still saved")
    return urls
