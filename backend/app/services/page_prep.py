"""Cheap page preparation before OCR: grayscale, deskew, local-contrast binarisation.

Pure Pillow, no new dependency. Every step works on one page at a time so the peak
stays inside a 512 MB instance: a 200 dpi grayscale page is about 4 MB, and the
blurred copy used for the local background is the same size.
"""
import logging

from PIL import Image, ImageChops, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

MIN_SKEW = 0.4  # degrees; below this a rotation costs more than it fixes
MAX_SKEW = 6.0  # anything bigger is not a skew, and rotating would damage the page
STEP = 0.25
GAIN = 1.08  # a rotation must sharpen the text lines by this much to be worth it


def to_gray(image):
    return image.convert("L") if image.mode != "L" else image


def _line_score(image):
    """How crisp the text lines are: adjacent rows differ sharply on a level page."""
    width, height = image.size
    rows = image.point(lambda v: 255 if v < 140 else 0).resize((1, height))
    data = list(rows.getdata())
    return sum(abs(data[i] - data[i - 1]) for i in range(1, len(data)))


def deskew(image):
    """Rotate a skewed page upright, measured from the text lines themselves.

    Tesseract's OSD only reports a coarse 0/90/180/270 orientation, which flips
    pages that are already upright, so the skew is found here by trying a few
    small angles on a thumbnail and keeping the one whose text lines are the
    sharpest. Returns (image, angle); any failure returns the page untouched.
    """
    try:
        small = to_gray(image).copy()  # thumbnail() edits in place
        small.thumbnail((900, 900))
        base = _line_score(small)
        if not base:
            return image, 0.0
        best_angle, best_score = 0.0, base
        angle = -MAX_SKEW
        while angle <= MAX_SKEW + 1e-9:
            if abs(angle) >= MIN_SKEW:
                trial = small.rotate(angle, resample=Image.BILINEAR, fillcolor=255)
                score = _line_score(trial)
                if score > best_score:
                    best_angle, best_score = angle, score
            angle += STEP
        if best_score < base * GAIN:
            return image, 0.0
        return image.rotate(best_angle, resample=Image.BILINEAR, fillcolor=255), best_angle
    except Exception as exc:
        logger.debug("Deskew skipped: %s", exc)
        return image, 0.0


def binarise(image, radius=25, threshold=18):
    """Local-contrast threshold: subtract a blurred copy, keep the dark detail.

    Same idea as adaptive thresholding, done with Pillow's C filters so a page
    costs a fraction of a second rather than a numpy round trip.
    """
    gray = ImageOps.autocontrast(to_gray(image))
    background = gray.filter(ImageFilter.GaussianBlur(radius))
    ink = ImageChops.subtract(background, gray)          # dark text becomes bright
    ink = ImageOps.autocontrast(ink)
    return ink.point(lambda v: 0 if v > threshold else 255)


def _ink_profile(image):
    """Ink density per pixel column over the body of the page (0..1)."""
    gray = to_gray(image)
    width, height = gray.size
    body = gray.crop((0, int(height * .06), width, int(height * .94)))
    rows = body.point(lambda v: 255 if v < 150 else 0).resize((width, 1))
    return [value / 255 for value in rows.getdata()]


def gutter(image):
    """x of the space between two columns, or None for a one-column page.

    A scanned two-column paper is usually bound down the middle, which shows up
    as a thin dark line in the gutter; that line is the most reliable marker and
    is found first. Without it the quietest window in the middle band is used,
    which is what a clean digital page looks like.
    """
    profile = _ink_profile(image)
    width = len(profile)
    if not width:
        return None
    ordered = sorted(profile)
    median = ordered[len(ordered) // 2] or 0.0
    if median <= 0.0:
        return None
    lo, hi = int(width * .40), int(width * .60)
    folds = [x for x in range(lo, hi) if profile[x] >= max(median * 3, .30)]
    if folds:
        return sum(folds) // len(folds)
    half = max(12, width // 80)
    best_x, best = None, None
    for x in range(int(width * .32), int(width * .68)):
        window = profile[x - half:x + half]
        if not window:
            continue
        density = sum(window) / len(window)
        score = density + abs(x - width / 2) / width * .02
        if best is None or score < best:
            best_x, best = x, score
    if best_x is None or best > median * .35:
        return None
    left = sum(profile[:best_x]) / max(best_x, 1)
    right = sum(profile[best_x:]) / max(width - best_x, 1)
    if min(left, right) < median * .15:
        return None
    return best_x


def columns(image):
    """Split a two-column page; one part when the page has no gutter.

    The gutter is found on a binarised copy because paper noise fills the gap on
    the raw grayscale page, but the crops keep the grayscale page: Tesseract
    reads gray better than a hard threshold.
    """
    cut = gutter(binarise(image)) or gutter(image)
    if cut is None:
        return [image]
    pad = max(6, image.width // 200)
    return [image.crop((0, 0, max(cut - pad, 1), image.height)),
            image.crop((min(cut + pad, image.width - 1), 0, image.width, image.height))]


def prepare(image, deskew_page=True):
    """(parts, angle): upright, binarised page parts ready for OCR."""
    gray = to_gray(image)
    if deskew_page:
        gray, angle = deskew(gray)
    else:
        angle = 0.0
    return binarise(gray), angle
