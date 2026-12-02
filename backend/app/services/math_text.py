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


def join_math_words(values):
    return re.sub(r"(?<=[\w)\]])[ \t]+(?=[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ])", "", " ".join(values))


def _raised_from_neighbor(span, block_spans):
    text = "".join(char["c"] for char in span["chars"])
    if not re.fullmatch(r"[0-9+\-n]+", text):
        return False
    return any(
        neighbor is not span and span["size"] < neighbor["size"] * .85
        and 0 <= span["bbox"][0] - neighbor["bbox"][2] <= neighbor["size"] * .35
        and neighbor["size"] * .2 <= neighbor["origin"][1] - span["origin"][1] <= neighbor["size"] * .8
        and "".join(char["c"] for char in neighbor["chars"]).strip()
        for neighbor in block_spans
    )


def pdf_words(page):
    words = page.get_text("words", sort=True)
    char_rows = {}
    for block in page.get_text("rawdict")["blocks"]:
        block_spans = [span for line in block.get("lines", []) for span in line["spans"]]
        raised_spans = {id(span) for span in block_spans if span["flags"] & 1 or _raised_from_neighbor(span, block_spans)}
        for line in block.get("lines", []):
            spans = line["spans"]
            if not spans:
                continue
            size = max((span["size"] for span in spans), default=0)
            baseline = median(span["origin"][1] for span in spans if span["size"] == size)
            for span in spans:
                if not span["chars"]:
                    continue
                # Some PDFs raise the last digit within one otherwise normal
                # span (999² is extracted as "9992"). Span flags and font size
                # cannot detect that; compare each digit's baseline with its
                # neighbors in the same span.
                span_baseline = median(char["origin"][1] for char in span["chars"])
                for char in span["chars"]:
                    raised_digit = (char["c"] in "0123456789+-=()ni"
                                    and char["origin"][1] < span_baseline - span["size"] * .25)
                    kind = ("super" if id(span) in raised_spans or raised_digit else
                            "sub" if span["size"] < size * .9 and span["origin"][1] > baseline + size * .1
                            and line.get("dir") == (1.0, 0.0) else "normal")
                    middle_y = (char["bbox"][1] + char["bbox"][3]) / 2
                    char_rows.setdefault(int(middle_y // 8), []).append((char, kind))
    result = []
    for word in words:
        candidates = [item for row in range(int(word[1] // 8), int(word[3] // 8) + 1)
                      for item in char_rows.get(row, [])
                      if word[0] <= (item[0]["bbox"][0] + item[0]["bbox"][2]) / 2 <= word[2]
                      and word[1] <= (item[0]["bbox"][1] + item[0]["bbox"][3]) / 2 <= word[3]]
        candidates.sort(key=lambda item: item[0]["bbox"][0])
        chars = [(char["c"], raised) for char, raised in candidates]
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
            original_words = page.get_text("words", sort=True)
            formatted_words = pdf_words(page)
            for index, (original, formatted) in enumerate(zip(original_words, formatted_words)):
                variants.setdefault(original[4], set()).add(formatted[4])
                if index and original[5] == original_words[index - 1][5]:
                    original_pair = original_words[index - 1][4] + " " + original[4]
                    formatted_pair = join_math_words([formatted_words[index - 1][4], formatted[4]])
                    variants.setdefault(original_pair, set()).add(formatted_pair)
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
