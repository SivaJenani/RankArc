"""Crop each question out of the page images after the OCR worker returns text.

The worker only sends geometry (page number and the band as fractions of the
page height), so this pass rasterises the page and cuts the band with the same
boundaries, thumbnail and file naming the local scan reader uses. There is no
OCR here, so it costs a fraction of a second a page instead of a minute.

A question the worker could not place simply gets no image; the paper is never
failed because a crop was missing.
"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

CROP_DPI = 200


def save_crops(pdf_path: str, paper_id: int, upload_dir: str, crops: list[dict]) -> dict[int, str]:
    """Return {question number: image url} for every band that could be cropped."""
    if not crops:
        return {}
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
                    if number not in urls:  # first band wins when numbering repeats
                        urls[number] = f"/api/papers/{paper_id}/assets/{filename}"
    except Exception:
        logger.exception("Could not crop question images; the questions are still saved")
    return urls
