"""Recover vector square roots only when their hook, roof and operand agree."""
import re

from app.services.math_text import join_math_words


def radical_words(page, words):
    import fitz

    clips = {}
    recognized = []
    result = list(words)
    for drawing in page.get_drawings(extended=True):
        level = drawing.get("level", 0)
        clips = {key: value for key, value in clips.items() if key < level}
        if drawing.get("type") == "clip":
            if "scissor" in drawing:
                clips[level] = drawing["scissor"]
            continue
        # Group/mask entries from extended drawings carry no path items.
        if "rect" not in drawing or not drawing.get("items"):
            continue
        rect = fitz.Rect(drawing["rect"])
        for clip in clips.values():
            rect &= clip
        if not 4 < rect.height < 30 or not 6 < rect.width < 120:
            continue
        items = drawing["items"]
        curves = [item for item in items if item[0] == "c"]
        roofs = [item for item in items if item[0] == "l"
                 and abs(item[1].y - rect.y0) < 1
                 and abs(item[2].y - rect.y0) < 1
                 and abs(item[2].x - item[1].x) > rect.height * .4]
        if len(curves) < 4 or not roofs:
            continue
        roof_x = min(min(item[1].x, item[2].x) for item in roofs)
        # A radical's ascending hook reaches the roof after a low valley.
        points = [point for item in curves for point in item[1:]]
        if not rect.x0 + rect.height * .4 < roof_x < rect.x0 + rect.height * 1.3:
            continue
        if not any(point.y > rect.y1 - 1 and point.x < roof_x for point in points):
            continue
        operands = [(i, word) for i, word in enumerate(result)
                    if roof_x - 1 <= word[0] and word[2] <= rect.x1 + 1.5
                    and rect.y0 <= (word[1] + word[3]) / 2 <= rect.y1 + 3
                    and word[4].strip("\u200b")]
        if not operands or len({word[5] for _, word in operands}) != 1:
            continue
        operands.sort(key=lambda pair: pair[1][0])
        value = join_math_words(word[4].replace("\u200b", "") for _, word in operands)
        if not re.fullmatch(r"[\w\s.+\-−²³⁴⁵⁶⁷⁸⁹()]+", value, re.ASCII) and not re.fullmatch(r"[0-9.]+", value):
            continue
        first = operands[0][1]
        token = (rect.x0, first[1], rect.x1, max(word[3] for _, word in operands),
                 "\\sqrt{" + value + "}", *first[5:])
        consumed = {index for index, _ in operands}
        result = [word for index, word in enumerate(result) if index not in consumed]
        result.append(token)
        recognized.append(tuple(drawing["rect"]))
    return result, recognized
