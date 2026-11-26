"""Recover two printed lists while OCR word positions are still available."""

import re
from statistics import median

ROW_NUMBER = re.compile(r"^\(?([1-9])[.)]$")
LETTER = re.compile(r"^\(([a-h])\)$", re.I)


def matching_stem(words):
    if not words:
        return None
    height = median(w[4] for w in words if w[4] > 0)
    lines = []
    for word in sorted(words, key=lambda w: w[2] + w[4] / 2):
        cy = word[2] + word[4] / 2
        if not lines or cy - lines[-1][0] > height * 0.72:
            lines.append((cy, []))
        lines[-1][1].append(word)
    rows = [sorted(row, key=lambda w: w[1]) for _, row in lines]
    # A matching grid has a left marker, then a second, aligned numbering
    # column on the same baseline. Accept a damaged glyph only inside this grid.
    for first, row in enumerate(rows):
        if not re.fullmatch(r"\(?[\w@]\)", row[0][0]):
            continue
        anchor = next((w for w in row[2:-1] if ROW_NUMBER.fullmatch(w[0]) and "1" in w[0]), None)
        if anchor is None:
            continue
        left_x, right_x = row[0][1], anchor[1]
        cells = []
        matches = 0
        for line in rows[first:]:
            marker = line[0]
            left_marker = abs(marker[1] - left_x) < height and re.fullmatch(
                r"\(?[\w@]?\)", marker[0]
            )
            divide = next(
                (
                    i
                    for i, w in enumerate(line)
                    if abs(w[1] - right_x) < height and ROW_NUMBER.fullmatch(w[0])
                ),
                None,
            )
            if left_marker and divide is not None and 1 < divide < len(line) - 1:
                expected = len(cells) + 1
                if expected > 8:
                    break
                matches += int(ROW_NUMBER.fullmatch(line[divide][0])[1]) == expected
                cells.append([line[1:divide], line[divide + 1 :]])
            elif (
                cells
                and not left_marker
                and marker[1] > left_x + height
                and any(re.search(r"[^\W\d_]{2}", w[0]) for w in line)
            ):
                for w in line:
                    cells[-1][int(w[1] >= right_x)].append(w)
            else:
                break
        if len(cells) < 2 or matches < max(2, len(cells) - 1):
            continue

        def phrase(group):
            return " ".join(w[0] for w in group).strip()

        header = rows[:first]
        title = "\n".join(phrase(line) for line in header)
        if not title:
            continue
        output = [title]
        for i, (left, right) in enumerate(cells):
            output.append(f"({chr(97 + i)}) {phrase(left)}\t{i + 1}. {phrase(right)}")
        return "\n".join(output)
    return None
