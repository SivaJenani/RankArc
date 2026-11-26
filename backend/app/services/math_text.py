"""Preserve source superscripts without guessing from ordinary trailing digits."""
import re
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from statistics import median

SUPERSCRIPTS = str.maketrans("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")
SUBSCRIPTS = str.maketrans("0123456789+-=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ")


def superscript(text):
    if all(character in "0123456789+-=()ni" for character in text):
        return text.translate(SUPERSCRIPTS)
    return "^{" + text + "}"


def subscript(text):
    if all(character in "0123456789+-=()aehijklmnoprstuvx" for character in text):
        return text.translate(SUBSCRIPTS)
    return "_{" + text + "}"


def pdf_words(page):
    words = page.get_text("words", sort=True)
    lines = {}
    for block in page.get_text("rawdict")["blocks"]:
        for index, line in enumerate(block.get("lines", [])):
            spans = line["spans"]
            if not spans:
                continue
            size = max((span["size"] for span in spans), default=0)
            baseline = median(span["origin"][1] for span in spans if span["size"] == size)
            lines[(block["number"], index)] = [
                (char, "super" if span["flags"] & 1 else
                 "sub" if span["size"] < size * .9 and span["origin"][1] > baseline + size * .1
                 and line.get("dir") == (1.0, 0.0) else "normal")
                for span in spans for char in span["chars"]
            ]
    result = []
    for word in words:
        chars = [(char["c"], raised) for char, raised in lines.get((word[5], word[6]), [])
                 if word[0] <= (char["bbox"][0] + char["bbox"][2]) / 2 <= word[2]
                 and word[1] <= (char["bbox"][1] + char["bbox"][3]) / 2 <= word[3]]
        text = word[4]
        if "".join(char for char, _ in chars) == text:
            formatters = {"super": superscript, "sub": subscript, "normal": lambda value: value}
            text = "".join(formatters[raised]("".join(char for char, _ in group))
                           for raised, group in groupby(chars, key=lambda item: item[1]))
        result.append((*word[:4], text, *word[5:]))
    return result


@lru_cache(maxsize=32)
def _source_replacements(path, modified):
    import fitz
    variants = {}
    with fitz.open(path) as document:
        for page in document:
            for original, formatted in zip(page.get_text("words", sort=True), pdf_words(page)):
                variants.setdefault(original[4], set()).add(formatted[4])
    return {original: next(iter(options)) for original, options in variants.items()
            if len(options) == 1 and original not in options}


def source_formatter(file_path):
    """Restore legacy flattened tokens only when their source formatting is unambiguous."""
    if not file_path or not file_path.lower().endswith(".pdf"):
        return lambda text: text
    try:
        replacements = _source_replacements(file_path, Path(file_path).stat().st_mtime_ns)
    except Exception:
        return lambda text: text
    if not replacements:
        return lambda text: text
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(key) for key in sorted(replacements, key=len, reverse=True)) + r")(?!\w)")
    return lambda text: pattern.sub(lambda match: replacements[match[0]], text) if text else text
