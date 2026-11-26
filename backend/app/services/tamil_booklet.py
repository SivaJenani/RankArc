"""Read Tamil exam booklets with five labelled choices and bilingual translations."""

import re
from statistics import median

from app.services.matching import matching_stem

from app.services.scan_text import needs_visual

NUMBER = re.compile(r"^[^\w\s]?(\d{1,3})[.,:]+$")


def lines(data):
    result = {}
    for i, token in enumerate(data["text"]):
        if token.strip():
            key = tuple(data[k][i] for k in ("block_num", "par_num", "line_num"))
            result.setdefault(key, []).append(
                (
                    token.strip(),
                    data["left"][i],
                    data["top"][i],
                    data["width"][i],
                    data["height"][i],
                )
            )
    return list(result.values())


def read_booklet_page(data, expected, width, height):
    rows = lines(data)
    page_text = " ".join(w[0] for row in rows for w in row).replace("\u200c", "")
    if re.search(
        r"important instructions|space for rough work|முக்கிய\s+அறிவுரைகள்|backside of this booklet",
        page_text,
        re.I,
    ):
        return []
    # Question numbers have a dedicated gutter to the left of stems and options.
    anchors = [
        w
        for row in rows
        for w in row
        if NUMBER.match(w[0])
        and w[1] < width * 0.17
        and abs(int(NUMBER.match(w[0])[1]) - expected) < 10
        and w[2] < height * 0.91
    ]
    if not anchors:
        raise ValueError(f"Could not identify the question gutter near question {expected}.")
    gutter = median(w[1] + w[3] for w in anchors)
    starts = []
    for i, row in enumerate(rows):
        for j, w in enumerate(row[:3]):
            if not (
                gutter - width * 0.035 < w[1] + w[3] < gutter + width * 0.025
                and w[1] < gutter
                and w[2] < height * 0.92
                and j + 1 < len(row)
            ):
                continue
            if not re.fullmatch(r"(?=[^\s]*[0-9A-Za-z])[^\s]{1,5}[.,:]|\d{1,3}", w[0]) or w[
                0
            ].startswith("("):
                continue
            if row[j + 1][1] - w[1] < width * 0.025:
                continue
            starts.append((i, j))
            break
    result = []
    for k, (i, j) in enumerate(starts):
        stop = starts[k + 1][0] if k + 1 < len(starts) else len(rows)
        part = [rows[i][j + 1 :], *rows[i + 1 : stop]]
        result.append((rows[i][j], part))
    return result


def mid(w):
    return w[2] + w[4] / 2


def option_groups(rows, english):
    words = [w for row in rows for w in row]
    en = [w for row in english for w in row]
    # Latin OCR reliably locates A-E even when the body is Tamil. Use the
    # bilingual pass for the wording, matching markers by position.
    a_labels = [w for w in en if re.fullmatch(r"\(A\)[.,]?", w[0])]
    if not a_labels:
        a_labels = [w for w in words if w[0] == "(A)"]
    if not a_labels:
        raise ValueError("No option A found.")
    x = median(w[1] for w in a_labels)
    height = median(w[4] for w in a_labels)
    right_labels = [
        w[1] for w in en if re.fullmatch(r"\([BD]\)[.,]?", w[0]) and w[1] > x + height * 7
    ]
    right = median(right_labels) if right_labels else None

    def looks_like_marker(w):
        t = w[0]
        return (
            len(t) <= 6
            and ("(" in t or ")" in t or t in ("©", "@"))
            and not re.fullmatch(r"\([a-h]\)", t)
        )

    markers = []
    for source in (en, words):
        for w in source:
            if not looks_like_marker(w) or (
                abs(w[1] - x) > height * 1.3 and (right is None or abs(w[1] - right) > height * 1.3)
            ):
                continue
            if any(
                abs(v[1] - w[1]) < height and abs(mid(v) - mid(w)) < height * 0.65 for v in markers
            ):
                continue
            markers.append(w)
    markers.sort(key=mid)
    ordered = []
    while markers:
        first = markers[0]
        line = [w for w in markers if mid(w) - mid(first) < height * 0.7]
        ordered.extend(sorted(line, key=lambda w: w[1]))
        markers = markers[len(line) :]
    # Recover a set only when the bounding A and E labels or the printed
    # fifth-choice wording corroborate it. Ignore (a)-(d) inside matching stems.
    sets = []
    ends = [w for w in ordered if re.fullmatch(r"[^\w]*\(?(?:E|BE|FE|EZ)\)[.,:]?", w[0])]
    for pool in (words, en):
        for w in pool:
            if ("தெரியவில்லை" in w[0] or w[0].lower() == "known") and x < w[1] < x + height * 18:
                if not any(abs(mid(e) - mid(w)) < height for e in ends):
                    ends.append(("(E)", x, mid(w) - height / 2, height * 1.35, height))
    bottom = -1
    for e in sorted(ends, key=mid):
        segment = [w for w in ordered if bottom + height < mid(w) < mid(e) - height * 0.7]
        group = segment[-4:] + [e]
        if (
            len(group) != 5
            or mid(group[0]) <= bottom
            or sum(label in t[0] for label, t in zip("ABCDE", group)) < 3
        ):
            # Fit the regular printed grid to surviving B/C/D labels. Require
            # at least two independent matches before restoring a damaged label.
            best = None
            for cols in (1, 2):
                if cols == 2 and right is None:
                    continue
                for j, label in enumerate("ABCD"):
                    for w in segment:
                        if label not in w[0]:
                            continue
                        dy = (mid(e) - mid(w)) / (4 // cols - j // cols)
                        if dy < height * 1.15:
                            continue
                        grid = []
                        hits = 0
                        for k, lbl in enumerate("ABCDE"):
                            col = right if k % cols else x
                            cy = mid(e) - (4 // cols - k // cols) * dy
                            if any(
                                abs(t[1] - col) < height * 1.3
                                and abs(mid(t) - cy) < height * 0.65
                                and lbl in t[0]
                                for t in segment
                            ):
                                hits += 1
                            grid.append((lbl, col, cy - height / 2, height * 1.35, height))
                        if best is None or hits > best[0]:
                            best = (hits, grid)
            if (best is None or best[0] < 2) and sets:
                # In a bilingual question the same choices appear twice. Use
                # the previous layout only if ink at every predicted label
                # position independently confirms the translated grid.
                prior = sets[-1]
                for m in segment:
                    for old in prior[:-1]:
                        if abs(m[1] - old[1]) > height:
                            continue
                        factor = (mid(e) - mid(m)) / (mid(prior[-1]) - mid(old))
                        if not 0.7 < factor < 1.4:
                            continue
                        grid = [
                            (
                                v[0],
                                v[1],
                                mid(e) + (mid(v) - mid(prior[-1])) * factor - height / 2,
                                height * 1.35,
                                height,
                            )
                            for v in prior
                        ]
                        if all(
                            any(
                                abs(w[1] - v[1]) < height and abs(mid(w) - mid(v)) < height * 0.6
                                for w in words + en
                            )
                            for v in grid
                        ):
                            best = (2, grid)
                            break
                    if best and best[0] >= 2:
                        break
            if best is None or best[0] < 2:
                continue
            group = best[1]
        if mid(group[0]) <= bottom:
            continue
        canonical = []
        for t in group:
            col = right if right is not None and abs(t[1] - right) < abs(t[1] - x) else x
            canonical.append((t[0], col, mid(t) - height / 2, height * 1.35, height))
        sets.append(canonical)
        bottom = mid(e)
    return sets


def transcribe(rows, english, groups, image):
    if not groups:
        raise ValueError("Could not verify the five choices.")
    versions = []
    previous_bottom = 0
    for group in groups:
        a, *_, e = group
        h = median(w[4] for w in group)
        source = rows
        en_words = [w for row in english for w in row if abs(mid(w) - mid(e)) < h * 0.7]
        if "answer not known" in " ".join(w[0].lower() for w in en_words):
            source = english
        stem_words = []
        blocks = [[] for _ in range(6)]
        for row in source:
            for w in row:
                y = mid(w)
                if y < previous_bottom or y > mid(e) + h * 0.8 or w[1] < a[1] - h * 1.7:
                    continue
                pos = 0
                for j, m in enumerate(group, 1):
                    if abs(y - mid(m)) < h * 0.8:
                        if m[1] - h * 0.6 <= w[1] + min(w[3], h) * 0.4 < m[1] + h * 1.6:
                            pos = -1
                            break
                        if w[1] > m[1]:
                            pos = j
                    elif y > mid(m):
                        pos = j
                if pos == 0:
                    stem_words.append(w)
                if pos >= 0:
                    blocks[pos].append(w[0])
        values = [" ".join(block).strip() for block in blocks]
        values[0] = matching_stem(stem_words) or values[0]
        for j in range(1, 6):
            if values[j]:
                continue
            # Whole-page OCR occasionally merges a short numerical answer with
            # the printed label. Re-read the body of that option in isolation.
            from app.services.ocr import pytesseract

            m = group[j - 1]
            end_x = next(
                (v[1] - h * 0.3 for v in group[j:] if abs(mid(v) - mid(m)) < h), image.width * 0.96
            )
            box = (int(m[1] + h * 1.65), max(0, int(mid(m) - h)), int(end_x), int(mid(m) + h))
            values[j] = pytesseract.image_to_string(
                image.crop(box),
                lang="eng" if source is english else "tam+eng",
                config="--psm 7",
                timeout=30,
            ).strip()
        if not all(values):
            raise ValueError("A choice has no readable text.")
        versions.append(values)
        previous_bottom = mid(e) + h * 0.8
    return (
        "\n\n".join(v[0] for v in versions),
        ["\n".join(v[i] for v in versions) for i in range(1, 6)],
    )


def extract_tamil_booklet(doc, instructions, paper_id, output, progress):
    import uuid

    import fitz
    from PIL import Image

    from app.services.ocr import pytesseract

    if "tam" not in pytesseract.get_languages():
        raise ValueError(
            "Install Tamil OCR data (tam.traineddata) on the backend to read this booklet."
        )
    total_match = re.search(r"contains\s+(\d+)\s+questions", instructions, re.I)
    if not total_match:
        raise ValueError("Could not verify the question count on the booklet cover.")
    total = int(total_match[1])
    questions = []
    numbers = []
    for index in range(1, len(doc) - 1):
        if progress:
            progress(
                15 + int(65 * index / len(doc)),
                f"Reading Tamil and English on page {index + 1}/{len(doc)}",
            )
        pix = doc[index].get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        en = pytesseract.image_to_data(
            image, lang="eng", config="--psm 6", output_type=pytesseract.Output.DICT, timeout=90
        )
        if re.search(r"space for rough work", " ".join(t for t in en["text"] if t), re.I):
            continue
        data = pytesseract.image_to_data(
            image, lang="tam+eng", config="--psm 6", output_type=pytesseract.Output.DICT, timeout=90
        )
        parts = read_booklet_page(data, len(questions) + 1, image.width, image.height)
        english_lines = lines(en)
        for k, (marker, source) in enumerate(parts):
            number = len(questions) + 1
            end = mid(parts[k + 1][0]) if k + 1 < len(parts) else image.height * 0.93
            english = [
                [w for w in row if mid(marker) - 20 <= mid(w) < end - 20] for row in english_lines
            ]
            try:
                groups = option_groups(source, english)
                stem, choices = transcribe(source, english, groups, image)
            except ValueError as exc:
                raise ValueError(
                    f"Could not read question {number} on page {index + 1}. {exc}"
                ) from exc
            recognized = [marker[0]] + [
                w[0]
                for row in english
                for w in row
                if abs(mid(w) - mid(marker)) < 20 and abs(w[1] - marker[1]) < 30
            ]
            numbers.append(any(re.fullmatch(rf"{number}[.,:]*", t) for t in recognized))
            asset = None
            if needs_visual(stem) or re.search(r"பொருத்துக|அட்டவணை|வரைபடம்", stem):
                filename = uuid.uuid4().hex + ".png"
                image.crop((0, max(0, marker[2] - 12), image.width, int(end - 15))).save(
                    output / filename
                )
                asset = f"/api/papers/{paper_id}/assets/{filename}"
            questions.append(
                {
                    "question_number": number,
                    "question_text": stem,
                    "paper_set": "Paper 1",
                    "question_type": "mcq",
                    "image_url": asset,
                    "options": [
                        {"label": chr(65 + i), "option_text": t, "is_correct": False}
                        for i, t in enumerate(choices)
                    ],
                }
            )
    if (
        len(questions) != total
        or not numbers
        or not numbers[-1]
        or any(not any(numbers[i : i + 3]) for i in range(total - 2))
    ):
        raise ValueError(f"Could not verify all {total} questions against the printed numbering.")
    return {
        "exam_title": "Tamil eligibility and general studies",
        "extraction_method": "tamil-english-ocr",
        "paper_sets": [{"label": "Paper 1", "q_count": total}],
        "unkeyed_questions": total,
        "duration_minutes": 180
        if re.search(r"duration\W+three hours", instructions, re.I)
        else None,
        "warnings": ["Review OCR wording, especially mathematical notation, before testing."],
    }, questions
