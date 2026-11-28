"""Recover numeric and algebraic fractions from PDF text positions and drawn bars."""
import re
from statistics import median
from app.services.math_text import join_math_words


def fraction_words(page, words):
    consumed = set()
    fractions = []
    recognized_bars = []
    for drawing in page.get_drawings():
        bar = drawing["rect"]
        if not 2 < bar.width < 80 or bar.height > 1.5:
            continue
        candidates = []
        for index, word in enumerate(words):
            value = word[4].replace("\u200b", "")
            middle_x = (word[0] + word[2]) / 2
            middle_y = (word[1] + word[3]) / 2
            if index not in consumed and value and re.fullmatch(r"[0-9A-Za-z⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ+−\-*/=().]+", value) and (
                bar.x0 - 2 <= middle_x <= bar.x1 + 2
                and word[2] - word[0] <= bar.width + 4
                and abs(middle_y - bar.y0) < 16
            ):
                candidates.append((index, word, value, middle_y))
        # A PDF formula block can contain several runs for powers and operators.
        # Both halves must belong to one block, avoiding the next translated line.
        blocks = {item[1][5] for item in candidates}
        spanning = [block for block in blocks
                    if any(item[1][5] == block and item[3] < bar.y0 for item in candidates)
                    and any(item[1][5] == block and item[3] > bar.y1 for item in candidates)]
        if len(spanning) != 1:
            continue
        above = sorted([item for item in candidates if item[1][5] == spanning[0] and item[3] < bar.y0], key=lambda item: item[1][0])
        below = sorted([item for item in candidates if item[1][5] == spanning[0] and item[3] > bar.y1], key=lambda item: item[1][0])
        height = max(item[1][3] - item[1][1] for item in above + below)
        token = "\\frac{" + join_math_words(item[2] for item in above) + "}{" + join_math_words(item[2] for item in below) + "}"
        fractions.append((bar.x0, bar.y0 - height / 2, bar.x1, bar.y0 + height / 2,
                          token, *above[0][1][5:]))
        consumed.update(item[0] for item in above + below)
        recognized_bars.append(tuple(bar))
    if not fractions:
        return words, recognized_bars
    combined = [word for index, word in enumerate(words) if index not in consumed and word[4].strip("\u200b")]
    combined.extend(fractions)
    # Put reconstructed fractions back into their surrounding text line.
    line_height = median(word[3] - word[1] for word in combined)
    rows = []
    for word in sorted(combined, key=lambda item: (item[1] + item[3]) / 2):
        center = (word[1] + word[3]) / 2
        if not rows or center - rows[-1][0] > line_height * .45:
            rows.append((center, []))
        rows[-1][1].append(word)
    return [word for _, row in rows for word in sorted(row, key=lambda item: item[0])], recognized_bars
