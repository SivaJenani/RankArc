"""Structure layer for image-only pages.

OCR gives a flat run of text. Before the parser sees it, this module repairs the
three things OCR reliably damages on a question paper: the mark after a question
number (``2,`` instead of ``2.``), the option markers (``(1}``, ``[2)``,
``(l)``), and simple maths that came out as ASCII (``x^2``, ``\\sqrt{3}``,
``\\frac{1}{2}``).

Fractions and radicals that are drawn as vector bars are recovered elsewhere
(``fractions.py``, ``radicals.py``) from PDF geometry. An image-only page has no
geometry to read, so on that path only the text-level repairs below can run.
"""
import re

from app.services import math_text

# A question number at the start of a line, with the mark OCR may have damaged.
Q_LINE = re.compile(r"(?m)^[ \t]*(\d{1,3})[ \t]*([.,;:])(?=[ \t]*\S)")
Q_OK = re.compile(r"(?m)^[ \t]*(\d{1,3})[ \t]*([.)\]])(?=[ \t]*\S)")
# An option marker: (1) [2) {3} (l) (I)
OPT_MARK = re.compile(r"(?<!\S)[\(\[]?[ \t]*([1-4lI])[ \t]*[\)\]\}]")
# Options written as a run on one line: "1. 2. 3. 4."
OPT_RUN = re.compile(r"(?<!\S)([1-4])[.)][ \t]+(?=\S)")
POWER = re.compile(r"(?<=[\w)\]]) ?\^ ?\{?(-?\d+)\}?")
SUB = re.compile(r"(?<=[A-Za-z)\]])\{?_(?:\{)?(\d+)\}?")
SQRT = re.compile(r"\\sqrt\{([^{}]*)\}")
FRAC = re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}")


def _fix_question_marks(text):
    """``2,`` at the start of a line is a damaged ``2.``, never a list comma."""
    return Q_LINE.sub(lambda m: f"{m.group(1)}.", text)


def _fix_option_marks(text):
    def fix(match):
        digit = {"l": "1", "I": "1"}.get(match.group(1), match.group(1))
        return f"({digit})"

    text = OPT_MARK.sub(fix, text)
    return text


def _repair_math(text):
    """Text-level maths repair, reusing the shared superscript/subscript maps."""
    text = SQRT.sub(lambda m: "\u221a" + m.group(1), text)
    text = FRAC.sub(lambda m: f"({m.group(1)})/({m.group(2)})", text)
    text = POWER.sub(lambda m: math_text.superscript(m.group(1)), text)
    text = SUB.sub(lambda m: math_text.subscript(m.group(1)), text)
    return math_text.join_math_words([text])


def _blocks(text):
    """Split the text at line-start question numbers."""
    starts = [match for match in Q_OK.finditer(text)]
    blocks = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        body = text[match.end():end]
        options = OPT_MARK.findall(body)
        run = OPT_RUN.findall(body.split("\n")[0] if body else "")
        blocks.append({
            "number": int(match.group(1)),
            "options": len(set(options)) or len(set(run)),
            "text": body.strip(),
        })
    return blocks


def structure(text):
    """Repair OCR text and describe the questions found in it.

    Returns ``{"text": str, "questions": [...], "counts": {...}}``. The text is
    always usable even when no question could be split out.
    """
    fixed = _repair_math(_fix_option_marks(_fix_question_marks(text)))
    blocks = _blocks(fixed)
    numbers = [block["number"] for block in blocks]
    counts = {
        "questions": len(blocks),
        "with_four_options": sum(1 for block in blocks if block["options"] >= 4),
        "numbered_in_order": sum(1 for a, b in zip(numbers, numbers[1:]) if b == a + 1),
    }
    return {"text": fixed, "questions": blocks, "counts": counts}
