"""Last-resort reader for PDFs the strict readers reject: column-aware local OCR
(Tesseract only, no new dependencies) feeding the tolerant text parser."""
import gc
import logging
import os
import re

# One page at a time on a 512 MB host. 200 dpi keeps a grayscale page near 4 MB and
# is the setting measured to stay inside an hour for a 60-page paper on free compute.
OCR_DPI = int(os.environ.get("OCR_DPI", "200"))
OCR_CONFIG = "--oem 1 --psm 6 -c preserve_interword_spaces=1"
OCR_PAGE_TIMEOUT = 180
logger = logging.getLogger(__name__)


def _gutter(image):
    """(start, end) of an empty vertical band near the page middle, else None."""
    from PIL import ImageOps
    gray = ImageOps.autocontrast(image.convert("L"))
    width, height = gray.size
    # Mean darkness per column over the body of the page.
    body = gray.crop((0, int(height * .08), width, int(height * .92)))
    strip = body.point(lambda v: 255 if v < 140 else 0).resize((width, 1))
    profile = list(strip.getdata())
    empty = [v < 255 * .035 for v in profile]
    lo, hi = int(width * .35), int(width * .65)
    # Widest empty run in the middle band; thin rules (<= 8px) inside it are ignored.
    best, start, gap = None, None, 0
    for x in range(lo, hi):
        if empty[x]:
            start = x if start is None else start
            gap = 0
            end = x
        elif start is not None:
            gap += 1
            if gap > 8:
                if best is None or end - start > best[1] - best[0]:
                    best = (start, end)
                start, gap = None, 0
    if start is not None and (best is None or end - start > best[1] - best[0]):
        best = (start, end)
    if not best or best[1] - best[0] < width * .012:
        return None
    cut = (best[0] + best[1]) // 2
    gutter = best
    # Both halves must hold real text, otherwise it is a margin, not a gutter.
    left_ink = sum(profile[:cut]) / 255
    right_ink = sum(profile[cut:]) / 255
    return gutter if min(left_ink / cut, right_ink / (width - cut)) > .005 else None


class OcrBudgetExceeded(RuntimeError):
    """The last-resort OCR ran past its time budget on a long image-only PDF."""


def ocr_pdf_text(pdf_path, progress=None, tamil=False, budget_seconds=None):
    import time
    import fitz
    from app.services.ocr import pytesseract
    from PIL import Image
    pages = []
    hindi_state = {}
    deadline = time.monotonic() + budget_seconds if budget_seconds else None
    lang = "tam+eng" if tamil and "tam" in pytesseract.get_languages() else "eng"
    with fitz.open(pdf_path) as doc:
        for pno, page in enumerate(doc):
            # Stop early instead of grinding for hours on free compute: the caller
            # turns this into a plain "this PDF is images only" failure.
            if deadline and pno and time.monotonic() > deadline:
                raise OcrBudgetExceeded(f"stopped after {pno} of {len(doc)} pages")
            if progress:
                progress(40 + int(40 * pno / max(len(doc), 1)), f"Reading page {pno + 1}/{len(doc)} with column-aware OCR")
            native = page.get_text().strip()
            if len(re.sub(r"\s", "", native)) >= 40 and "\ufffd" not in native:
                pages.append(native)
                continue
            # Grayscale keeps one page near 4MB, which matters on 512MB hosts.
            pix = page.get_pixmap(dpi=OCR_DPI, colorspace=fitz.csGRAY, alpha=False)
            image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            del pix
            if lang == "eng" and "hindi" not in hindi_state:
                from app.services.ocr import devanagari_scan
                hindi_state["hindi"] = devanagari_scan(image)
            if lang == "eng" and hindi_state.get("hindi"):
                page_lang = "hin+eng"
            else:
                page_lang = lang
            # Upright, binarised, then split at the gutter: each column is read on its
            # own so the two columns can never interleave.
            from app.services.page_prep import columns, prepare
            prepared, _angle = prepare(image)
            del image
            parts = columns(prepared)
            del prepared
            text = "\n".join(pytesseract.image_to_string(part, lang=page_lang, config=OCR_CONFIG,
                                                          timeout=OCR_PAGE_TIMEOUT)
                             for part in parts)
            pages.append(text)
            del parts
            page = None
            gc.collect()
    text = "\n".join(pages)
    # Repair the marks OCR damages on a question paper, then report the structure.
    from app.services.ocr_structure import structure
    repaired = structure(text)
    logger.debug("OCR structure: %s", repaired["counts"])
    return repaired["text"]
