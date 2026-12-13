"""Find the figures on a scanned page and attach each one to its question.

A figure is the ink on the page that is not text: after Tesseract's word boxes
are cleared, whatever ink is left is grouped into regions, labels and single
letters nearby are pulled in, and the region is attached to the question it sits
under. Crops are padded and then grown outward while ink touches the edge, so a
label on the boundary is included rather than sliced.

Pure Python on purpose: the backend image stack has no numpy, and one paper is a
few pages, so a slower loop that always works beats a new dependency.
"""
from __future__ import annotations

import logging
import re
import subprocess
import uuid
from collections import deque
from pathlib import Path

logger = logging.getLogger(__name__)

DPI = 200
INK_LEVEL = 150          # grey level below which a pixel counts as ink (the watermark stays out)
NUMBER_RE = re.compile(r"^\s*(\d{1,3})\s*[.,:)\]]")
OPTION_ONE = re.compile(r"[\(\[]1[\)\]]")
HEADER_CUT = 0.10        # ignore the page header band
FOOTER_CUT = 0.93        # and the footer band
_SCALE = 3               # the blob search runs on every third pixel
_INK_TABLE = bytes(1 if value < INK_LEVEL else 0 for value in range(256))


def _ink_map(image):
    """One byte per pixel: 1 where the page is inked."""
    return image.tobytes().translate(_INK_TABLE)


def _any_ink(ink, width, x0, x1, y0, y1):
    x0, x1 = max(0, x0), max(0, x1)
    for y in range(max(0, y0), y1):
        row = y * width
        if 1 in ink[row + x0:row + x1]:
            return True
    return False


def _tesseract_words(image, tag):
    png = Path("/tmp") / ("figwords_%s.png" % tag)
    image.save(png)
    out = subprocess.run(["tesseract", str(png), "stdout", "tsv"], capture_output=True, text=True).stdout
    rows = out.splitlines()
    if not rows:
        return []
    header = rows[0].split("\t")
    idx = {name: i for i, name in enumerate(header)}
    words = []
    for line in rows[1:]:
        parts = line.split("\t")
        if len(parts) < len(header) or parts[idx["level"]] != "5":
            continue
        text = parts[idx["text"]].strip()
        try:
            conf = float(parts[idx["conf"]])
            left, top = int(parts[idx["left"]]), int(parts[idx["top"]])
            width, height = int(parts[idx["width"]]), int(parts[idx["height"]])
        except ValueError:
            continue
        if not text or conf < 15:
            continue
        words.append((left, top, width, height, text, conf))
    return words


def _components(ink, width, height):
    """Ink blobs at one third resolution: [x0, y0, x1, y1, pixels]."""
    sub_w, sub_h = width // _SCALE, height // _SCALE
    sub = bytearray(sub_w * sub_h)
    for y in range(sub_h):
        start = (y * _SCALE) * width
        row = ink[start:start + sub_w * _SCALE]
        sub[y * sub_w:(y + 1) * sub_w] = row[::_SCALE]
    seen = bytearray(sub_w * sub_h)
    boxes = []
    for start in range(sub_w * sub_h):
        if not sub[start] or seen[start]:
            continue
        queue = deque([start])
        seen[start] = 1
        minx = maxx = start % sub_w
        miny = maxy = start // sub_w
        count = 0
        while queue:
            cell = queue.popleft()
            count += 1
            y, x = divmod(cell, sub_w)
            if x < minx: minx = x
            if x > maxx: maxx = x
            if y < miny: miny = y
            if y > maxy: maxy = y
            for ny in (y - 1, y, y + 1):
                if ny < 0 or ny >= sub_h:
                    continue
                base = ny * sub_w
                for nx in (x - 1, x, x + 1):
                    if nx < 0 or nx >= sub_w:
                        continue
                    ncell = base + nx
                    if sub[ncell] and not seen[ncell]:
                        seen[ncell] = 1
                        queue.append(ncell)
        boxes.append([minx * _SCALE, miny * _SCALE, maxx * _SCALE, maxy * _SCALE, count])
    return boxes


def _merge(boxes, gap):
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        merged = []
        for box in boxes:
            hit = None
            for other in merged:
                if (box[0] <= other[2] + gap and box[2] >= other[0] - gap
                        and box[1] <= other[3] + gap and box[3] >= other[1] - gap):
                    hit = other
                    break
            if hit is None:
                merged.append(box)
            else:
                hit[0] = min(hit[0], box[0]); hit[1] = min(hit[1], box[1])
                hit[2] = max(hit[2], box[2]); hit[3] = max(hit[3], box[3])
                hit[4] += box[4]
                changed = True
        boxes = merged
    return boxes


def _page_figures(image, page_no):
    """[(question number, [x0, y0, x1, y1])] for one page image."""
    width, height = image.size
    words = _tesseract_words(image, str(page_no))
    residual = bytearray(_ink_map(image))
    for (left, top, w, h, _text, conf) in words:
        if conf < 40:
            continue
        x0, x1 = max(0, left - 3), min(width, left + w + 3)
        if x1 <= x0:
            continue
        blank = bytes(x1 - x0)
        for y in range(max(0, top - 3), min(height, top + h + 3)):
            row = y * width
            residual[row + x0:row + x1] = blank
    ink = bytes(residual)
    comps = _components(ink, width, height)

    big = [[a, b, c, d, n] for a, b, c, d, n in comps if (c - a) > 26 or (d - b) > 26]
    big = [b for b in big if (b[3] - b[1]) < 0.5 * height and (b[2] - b[0]) < 0.5 * width]
    regions = _merge(big, gap=45)
    regions = [r for r in regions if (r[2] - r[0]) >= 60 and (r[3] - r[1]) >= 50]

    grown = []
    for region in regions:
        x0, y0, x1, y1 = region[0], region[1], region[2], region[3]
        changed = True
        while changed:
            changed = False
            for (a, b, c, d, _n) in comps:
                cx, cy = (a + c) / 2, (b + d) / 2
                if (x0 - 25) <= cx <= (x1 + 25) and (y0 - 25) <= cy <= (y1 + 25):
                    nx0, ny0, nx1, ny1 = min(x0, a), min(y0, b), max(x1, c), max(y1, d)
                    if (nx0, ny0, nx1, ny1) != (x0, y0, x1, y1):
                        x0, y0, x1, y1 = nx0, ny0, nx1, ny1
                        changed = True
        grown.append([x0, y0, x1, y1, region[4]])
    grown = _merge(grown, gap=35)

    kept = []
    for box in grown:
        w, h = box[2] - box[0], box[3] - box[1]
        if w < 90 and h < 90:
            continue
        if h > 3 * w and w < 120:
            continue
        if w > 6 * h and h < 60:
            continue
        kept.append(box)
    kept = [b for b in kept
            if b[1] >= HEADER_CUT * height and b[3] <= FOOTER_CUT * height and (b[2] - b[0]) < 0.8 * width]

    # widen to the ink in the same band, so a graph beside its axis or a label at
    # the margin is inside the crop
    wide = []
    for box in kept:
        x0, y0, x1, y1 = box[0], box[1], box[2], box[3]
        lo, hi = max(0, x0 - 120), min(width, x1 + 120)
        band_top, band_bottom = max(0, y0 - 10), min(height, y1 + 10)
        columns = [x for x in range(lo, hi) if _any_ink(ink, width, x, x + 1, band_top, band_bottom)]
        if columns:
            x0, x1 = columns[0], columns[-1] + 1
        wide.append([x0, y0, x1, y1, box[4]])
    wide = _merge(wide, gap=40)
    wide.sort(key=lambda b: (b[1], b[0]))

    col_split = width * 0.5
    numbers, option_ones = [], []
    for (left, top, w, h, text, _conf) in words:
        column = "L" if (left + w / 2) < col_split else "R"
        match = NUMBER_RE.match(text)
        if match:
            numbers.append({"n": int(match.group(1)), "col": column, "y": top + h})
        if OPTION_ONE.fullmatch(text):
            option_ones.append({"col": column, "y": top + h})

    found = []
    for box in wide:
        side = "L" if ((box[0] + box[2]) / 2) < col_split else "R"
        above = [q for q in numbers if q["col"] == side and q["y"] <= box[1]]
        number = None
        if above:
            anchor = max(above, key=lambda q: q["y"])
            # a question whose own number OCR missed still starts an option group
            steps = len([o for o in option_ones if o["col"] == side and anchor["y"] < o["y"] < box[1]])
            number = anchor["n"] + steps
        found.append({"page": page_no, "number": number, "box": box[:4]})
    return found


def find_figures(pdf_path, max_pages=None):
    """Locate every figure in the PDF: page, question number and pixel box."""
    import fitz
    from PIL import Image

    figures = []
    with fitz.open(pdf_path) as doc:
        total = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        for index in range(total):
            pix = doc[index].get_pixmap(dpi=DPI, colorspace=fitz.csGRAY, alpha=False)
            image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            figures.extend(_page_figures(image, index + 1))
    return figures


def _crop(image, box):
    width, height = image.size
    ink = _ink_map(image)
    x0, y0 = max(0, box[0] - 16), max(0, box[1] - 16)
    x1, y1 = min(width, box[2] + 16), min(height, box[3] + 16)
    for _ in range(10):
        grew = False
        if x0 > 0 and _any_ink(ink, width, x0, x0 + 12, y0, y1):
            x0 = max(0, x0 - 8); grew = True
        if x1 < width and _any_ink(ink, width, x1 - 12, x1, y0, y1):
            x1 = min(width, x1 + 8); grew = True
        if y0 > 0 and _any_ink(ink, width, x0, x1, y0, y0 + 12):
            y0 = max(0, y0 - 8); grew = True
        if y1 < height and _any_ink(ink, width, x0, x1, y1 - 12, y1):
            y1 = min(height, y1 + 8); grew = True
        if not grew:
            break
    return image.crop((x0, y0, x1, y1))


def save_figure_images(pdf_path, paper_id, upload_dir):
    """Crop every figure, save it, and return {question number: image url}."""
    import fitz
    from PIL import Image

    figures = find_figures(pdf_path)
    if not figures:
        return {}
    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    urls = {}
    with fitz.open(pdf_path) as doc:
        pages = {}
        for figure in figures:
            number = figure["number"]
            if number is None or number in urls:
                continue
            page_no = figure["page"]
            if page_no < 1 or page_no > doc.page_count:
                continue
            if page_no not in pages:
                pix = doc[page_no - 1].get_pixmap(dpi=DPI, colorspace=fitz.csGRAY, alpha=False)
                pages[page_no] = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            crop = _crop(pages[page_no], figure["box"])
            if crop.width < 40 or crop.height < 30:
                continue
            crop.thumbnail((1500, 4000))
            filename = uuid.uuid4().hex + ".png"
            crop.save(output / filename, optimize=True)
            urls[number] = f"/api/papers/{paper_id}/assets/{filename}"
    return urls


def attach_figure_images(pdf_path, paper_id, upload_dir, questions):
    """Give each question its own figure image, unless it already has one."""
    try:
        urls = save_figure_images(pdf_path, paper_id, upload_dir)
    except Exception:
        logger.exception("Figure detection failed; the questions are still saved")
        return 0
    attached = 0
    for question in questions:
        if question.get("image_url"):
            continue
        number = question.get("question_number") or question.get("number")
        url = urls.get(number)
        if url:
            question["image_url"] = url
            attached += 1
    return attached
