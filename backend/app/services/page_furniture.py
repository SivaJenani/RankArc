"""Keep the printed running head, the running foot and stray marks out of question text.

A booklet prints the same header and footer on every page, and a scan sometimes leaves a
short stub of one behind. Both the plain-text reader and the scanned-page reader use these
helpers so the same page furniture is removed the same way in each.
"""
import re

PAGE_NUMBER = re.compile(r"(?i)\bpage\s*[-\s]*\d+\b")
# A line that starts like a question or an option is content, never page furniture.
CONTENT_START = re.compile(r"^[ \t]{0,3}(?:Q(?:uestion)?[ \t]*\.?[ \t]*)?\d{1,4}[ \t]*[.)、:]|^[ \t]{0,3}\([A-Ea-e1-5]\)")
FRAGMENT = re.compile(r"[A-Z]{2,4}")


def line_key(line):
    """Compare a printed line with the same line on another page, ignoring the page number."""
    text = re.sub(r"[^A-Za-z0-9]+", " ", line).strip().lower()
    text = re.sub(r"\d+", "#", text)
    return text if len(text.replace("#", "").strip()) >= 2 else ""


def drop_running_lines(text):
    """Remove the header and footer lines: the ones naming a page, or repeating on another page."""
    lines = text.splitlines()
    counts = {}
    for line in lines:
        key = line_key(line)
        if key:
            counts[key] = counts.get(key, 0) + 1
    kept = []
    for line in lines:
        key = line_key(line)
        repeats = (key and counts.get(key, 0) >= 2 and "(" not in line
                   and len(line) <= 90 and not CONTENT_START.match(line))
        if PAGE_NUMBER.search(line) or repeats:
            continue
        kept.append(line)
    return "\n".join(kept)


def drop_trailing_fragment(text):
    """Drop a lone capital stub such as the "LN" a watermark leaves under a stem.

    Single letters are kept: they are the labels of a diagram, and a unit printed after a
    number, such as "5 CM", stays with the number it belongs to.
    """
    lines = text.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if lines:
        tail = lines[-1].strip()
        if FRAGMENT.fullmatch(tail) and not re.search(r"[AEIOU]", tail):
            lines.pop()
        else:
            ending = re.search(r"^(.*[.?:])\s+([A-Z]{2,4})$", tail)
            if ending and not re.search(r"[AEIOU]", ending[2]):
                lines[-1] = ending[1]
    return "\n".join(lines).strip()


def clean_question_text(text):
    """Apply both rules to a finished question text."""
    return drop_trailing_fragment(drop_running_lines(text))
