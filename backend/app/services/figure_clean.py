"""Clean tables and figures for question display, using PyMuPDF only.

Tables become real table markup. Figures are cropped tightly. Repeated page
headers/footers (banners, running titles, page numbers) are never included in
a crop. A page watermark is part of the page, so it can only be avoided by
cropping tighter.
"""
import re

HEADER_ZONE = .16
FOOTER_ZONE = .90


def _norm(text):
    return re.sub(r"\d+", "#", " ".join(text.lower().split()))


def _key(rect):
    return tuple(round(v / 6) for v in rect)


def page_margins(doc):
    """Return {page_index: (header_bottom, footer_top)} for items repeated on several pages."""
    items = []
    for index, page in enumerate(doc):
        height = page.rect.height
        found = []
        try:
            for block in page.get_text("blocks"):
                if block[6] == 0 and block[3] < height * HEADER_ZONE and block[4].strip():
                    found.append(("h", "t:" + _norm(block[4]), block[3]))
                elif block[6] == 0 and block[1] > height * FOOTER_ZONE and block[4].strip():
                    found.append(("f", "t:" + _norm(block[4]), block[1]))
            for drawing in page.get_drawings():
                rect = drawing["rect"]
                if rect.y1 < height * HEADER_ZONE and rect.height > 2:
                    found.append(("h", "d:" + str(_key(rect)), rect.y1))
                elif rect.y0 > height * FOOTER_ZONE and rect.height > 2:
                    found.append(("f", "d:" + str(_key(rect)), rect.y0))
            for info in page.get_image_info():
                rect = info["bbox"]
                if rect[3] < height * HEADER_ZONE:
                    found.append(("h", "i:" + str(_key(rect)), rect[3]))
                elif rect[1] > height * FOOTER_ZONE:
                    found.append(("f", "i:" + str(_key(rect)), rect[1]))
        except Exception:
            pass
        items.append(found)
    counts = {}
    for found in items:
        for zone, key, _ in set((z, k, 0) for z, k, _ in found):
            counts[(zone, key)] = counts.get((zone, key), 0) + 1
    need = 2
    result = {}
    for index, (page, found) in enumerate(zip(doc, items)):
        top = 0.0
        bottom = page.rect.height
        for zone, key, edge in found:
            if counts[(zone, key)] >= need:
                if zone == "h":
                    top = max(top, edge + 3)
                else:
                    bottom = min(bottom, edge - 3)
        result[index] = (top, bottom)
    return result


def _inside(inner, outer, slack=2):
    return (inner[0] >= outer[0] - slack and inner[1] >= outer[1] - slack
            and inner[2] <= outer[2] + slack and inner[3] <= outer[3] + slack)


def find_region_tables(page, rect):
    """Confident ruled tables in rect: [(bbox, rows)] with rows of cell strings."""
    import fitz
    tables = []
    try:
        found = page.find_tables(clip=rect)
    except Exception:
        return tables
    for table in found.tables:
        try:
            rows = table.extract()
        except Exception:
            continue
        rows = [[" ".join((cell or "").split()) for cell in row] for row in rows]
        rows = merge_header_rows(rows)
        if len(rows) < 2 or max(len(row) for row in rows) < 2:
            continue
        if any(len(row) != len(rows[0]) for row in rows):
            continue
        cells = [cell for row in rows for cell in row]
        if sum(bool(cell) for cell in cells) < len(cells) * .8 or len(cells) > 120:
            continue
        # A real table is bounded by drawn rules; skip text-alignment guesses.
        box = fitz.Rect(table.bbox)
        rules = [d for d in page.get_drawings() if _inside(d["rect"], box, 3)]
        if len(rules) < len(rows) + 1:
            continue
        tables.append((tuple(box), rows))
    return tables


def merge_header_rows(rows):
    """Fold a two-row header with merged cells into one row.

    A cell spanning several columns (or two rows) comes out of the PDF reader
    as one filled cell followed by empty ones. When the second row fills the
    gaps, the sub-labels (I, II, III...) are the real column headers and the
    spanning label above them is dropped. If the header still has holes after
    this, the caller falls back to an image.
    """
    if len(rows) < 3 or not rows[0] or len(rows[0]) != len(rows[1]):
        return rows
    first, second = rows[0], rows[1]
    if all(first):
        return rows
    if not any(not c for c in first) or sum(bool(c) for c in first) < 1:
        return rows
    merged = []
    for top, bottom in zip(first, second):
        if top and bottom:
            merged.append(bottom)       # spanning label above, real header below
        else:
            merged.append(bottom or top)
    if not all(merged):
        return rows
    return [merged] + rows[2:]


def table_markup(rows):
    rows = [[cell or "-" for cell in row] for row in rows]
    if all(cell and not re.search(r"\s", cell) and len(cell) <= 8 for row in rows for cell in row):
        return "[matrix]\n" + "\n".join(" ".join(row) for row in rows) + "\n[/matrix]"
    return "[table]\n" + "\n".join(" | ".join(cell.replace("|", "/") for cell in row) for row in rows) + "\n[/table]"


def find_region_figure(page, rect, tables, margin_top, margin_bottom):
    """Union bbox of drawings/images that form a figure, or None."""
    import fitz
    parts = []
    width = rect.width
    try:
        drawings = [d["rect"] for d in page.get_drawings()]
        drawings += [fitz.Rect(i["bbox"]) for i in page.get_image_info()]
    except Exception:
        return None
    for r in drawings:
        r = fitz.Rect(r)
        if not _inside(r, rect, 1):
            continue
        if r.y1 <= margin_top or r.y0 >= margin_bottom:
            continue
        if any(_inside(r, t[0], 3) for t in tables):
            continue
        # Column separators and long rules are not figure content.
        if (r.width < 1.5 or r.height < 1.5) and max(r.width, r.height) > rect.height * .6:
            continue
        if r.width > width * .95 and r.height < 3:
            continue
        parts.append(r)
    if len(parts) < 3 and not any(r.width >= 25 and r.height >= 25 for r in parts):
        return None
    union = fitz.Rect(parts[0])
    for r in parts[1:]:
        union |= r
    if union.width < 25 or union.height < 25 or union.width > width * 1.02 and union.height > rect.height * .9:
        return None
    return union


def fit_region(page, rect, word_boxes, header, footer):
    """Grow rect to hold whole figures it touches, then trim empty space.

    Images and drawings that cross the question band are never clipped: the
    band grows to their full bounding box (with padding). Page-wide
    backgrounds and watermarks are ignored. Empty space and stray page
    numbers below the last content are trimmed.
    """
    import fitz
    col_left = rect.x0
    col_right = rect.x1
    pieces = []
    try:
        for info in page.get_image_info():
            pieces.append(fitz.Rect(info["bbox"]))
        for d in page.get_drawings():
            r = d["rect"]
            if r.width >= 3 or r.height >= 3:
                pieces.append(fitz.Rect(r))
    except Exception:
        pieces = []
    big_w = page.rect.width * .9
    big_h = page.rect.height * .4
    own = []
    for r in pieces:
        if r.is_empty or r.width > big_w or r.height > big_h:
            continue
        cx = (r.x0 + r.x1) / 2
        if not (col_left - 2 <= cx <= col_right + 2):
            continue
        if r.y1 <= header or r.y0 >= footer:
            continue
        inter = r & rect
        if inter.is_empty or inter.get_area() < r.get_area() * .2:
            continue
        own.append(r)
    grown = fitz.Rect(rect)
    for r in own:
        grown |= r
    grown.x0 = max(grown.x0, col_left - 6)
    grown.x1 = min(grown.x1, col_right + 6)
    grown.y0 = max(grown.y0, header, 0)
    grown.y1 = min(grown.y1, footer, page.rect.height)
    content = None
    for r in own:
        content = fitz.Rect(r) if content is None else content | r
    for w in word_boxes:
        wr = fitz.Rect(w[:4])
        if (wr & grown).is_empty:
            continue
        content = wr if content is None else content | wr
    if content is None:
        return grown
    trimmed = fitz.Rect(grown.x0, max(grown.y0, content.y0 - 2), grown.x1, min(grown.y1, content.y1 + 6))
    return trimmed if trimmed.height > 12 else grown


def figure_words(words, bbox, hits):
    """Short labels printed inside a figure (dice numbers, axis labels) belong to the image."""
    inside = [i for i in hits if _inside_center(words[i], bbox)]
    if inside and len(inside) <= 24 and sum(len(words[i][4]) for i in inside) / len(inside) <= 3:
        return set(inside)
    return set()


def _inside_center(word, bbox):
    x = (word[0] + word[2]) / 2
    y = (word[1] + word[3]) / 2
    return bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3]
