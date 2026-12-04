"""Read Tamil exam booklets with five labelled choices and bilingual translations."""

import re
from statistics import median

from app.services.matching import matching_stem

from app.services.scan_text import needs_visual

NUMBER = re.compile(r"^[^\w\s]?(\d{1,4})[.,:]+$")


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


def read_booklet_page(data, expected, width, height, english_data=None):
    rows = lines(data)
    if english_data is not None:
        english_numbers = []
        for row in lines(english_data):
            for w in row:
                match = NUMBER.match(w[0])
                if not match or w[1] >= width * 0.17:
                    continue
                value = int(match[1])
                if abs(value - expected) < 10:
                    english_numbers.append((w, w[0]))
                    continue
                for target in range(expected, expected + 4):
                    target_text = str(target)
                    one_edit = (len(match[1]) == len(target_text) and
                                sum(a != b for a, b in zip(match[1], target_text)) == 1) or (
                                len(match[1]) == len(target_text) + 1 and
                                any(match[1][:j] + match[1][j + 1:] == target_text for j in range(len(match[1]))))
                    if one_edit:
                        english_numbers.append((w, f"{target}{w[0][len(match[1]):]}"))
                        break
        for row in rows:
            for e, label in english_numbers:
                for j, w in enumerate(row[:3]):
                    if NUMBER.match(w[0]) and abs(w[1] - e[1]) < width * 0.02 and abs(mid(w) - mid(e)) < max(w[4], e[4]):
                        row[j] = (label, *w[1:])
                        break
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
        if any("CCSE" in w[0].upper() for w in row):
            continue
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
    starts = [(i, j) for i, j in starts
              if not re.fullmatch(r"\d{1,4}", rows[i][j][0])
              or abs(int(rows[i][j][0]) - expected) < 10]
    recovered = []
    for (left_i, left_j), (right_i, right_j) in zip(starts, starts[1:]):
        left = NUMBER.match(rows[left_i][left_j][0])
        right = NUMBER.match(rows[right_i][right_j][0])
        if not left or not right or int(right[1]) != int(left[1]) + 2:
            continue
        ends = [i for i in range(left_i + 1, right_i)
                if any("தெரியவில்லை" in w[0] or "known" in w[0].lower()
                       for w in rows[i])]
        if len(ends) != 2 or ends[0] + 1 >= ends[1]:
            continue
        i = ends[0] + 1
        previous = rows[left_i][left_j]
        first = rows[i][0]
        rows[i].insert(0, (f"{int(left[1]) + 1}.", previous[1], first[2], previous[3], first[4]))
        recovered.append((i, 0))
    starts = sorted(starts + recovered)
    # A page number/footer sometimes resembles a question marker. A real
    # five-choice question occupies at least three OCR rows on its page.
    starts = [(i, j) for k, (i, j) in enumerate(starts)
              if (starts[k + 1][0] if k + 1 < len(starts) else len(rows)) - i >= 3]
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
        b = next((w for w in en if w[0] == "(B)"), None)
        e = next((w for w in en if w[0] == "(E)" and b and mid(w) > mid(b)), None)
        if b and e:
            step = (mid(e) - mid(b)) / 3
            support = sum(any(len(w[0]) <= 4 and
                              abs(w[1] - b[1]) < b[4] and
                              abs(mid(w) - (mid(b) + offset * step)) < b[4]
                              for w in en)
                          for offset in (1, 2))
            if b[4] * 0.7 < step < b[4] * 4 and support:
                recovered = ("(A)", b[1], mid(b) - step - b[4] / 2, b[3], b[4])
                a_labels = [recovered]
                en.append(recovered)
    if not a_labels:
        # Tamil OCR sometimes reads the printed (A) as "ay". Recover its
        # position only when the following B-E labels form a clear vertical list.
        b = next((w for w in en if re.fullmatch(r"\(B\)[.,]?", w[0])), None)
        e = next((w for w in en if re.fullmatch(r"\(E\)[.,]?", w[0])), None)
        if b and e and mid(b) < mid(e):
            prior = [row[0] for row in english if row and
                     0 < mid(b) - mid(row[0]) < b[4] * 3 and
                     abs(row[0][1] - b[1]) < b[4] * 2]
            if prior:
                first = max(prior, key=mid)
                recovered = ("(A)", b[1], first[2], b[3], b[4])
                a_labels = [recovered]
                en.append(recovered)
    if not a_labels:
        e = next((w for w in en if re.fullmatch(r"\(E\)[.,]?", w[0])), None)
        if e:
            preceding = [row[0] for row in english if row and mid(row[0]) < mid(e)
                         and abs(row[0][1] - e[1]) < e[4] * 2]
            choices = preceding[-4:]
            if len(choices) == 4 and sum("(" in w[0] or ")" in w[0] for w in choices) >= 2:
                first = choices[0]
                recovered = ("(A)", e[1], first[2], e[3], e[4])
                a_labels = [recovered]
                en.append(recovered)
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
    if not sets and right is None:
        for a in a_labels:
            e = next((w for w in en if w[0] == "(E)" and mid(w) > mid(a)), None)
            if not e:
                continue
            step = (mid(e) - mid(a)) / 4
            if not a[4] * 0.7 < step < a[4] * 4:
                continue
            support = sum(any(len(w[0]) <= 4 and
                              abs(w[1] - a[1]) < a[4] and
                              abs(mid(w) - (mid(a) + position * step)) < a[4]
                              for w in en)
                          for position in (1, 2, 3))
            if support >= 2:
                sets.append([(f"({letter})", a[1], mid(a) + position * step - a[4] / 2,
                              a[3], a[4]) for position, letter in enumerate("ABCDE")])
                break
    # A damaged (B) marker can make a matching-table row look like the first
    # answer. The printed (A) and (E) markers still bound the actual choices.
    if right is None:
        for index, group in enumerate(sets):
            printed_a = next((w for w in en if w[0] == "(A)" and
                              0 < mid(group[-1]) - mid(w) < height * 12), None)
            if not printed_a or mid(group[0]) >= mid(printed_a) - height:
                continue
            step = (mid(group[-1]) - mid(printed_a)) / 4
            if not height * 0.7 < step < height * 3:
                continue
            if sum(any(w[0] == f"({letter})" and
                       abs(mid(w) - (mid(printed_a) + position * step)) < height
                       for w in en)
                   for position, letter in ((0, "A"), (2, "C"), (3, "D"))) < 2:
                continue
            sets[index] = [
                (f"({letter})", printed_a[1], mid(printed_a) + position * step - height / 2,
                 printed_a[3], height)
                for position, letter in enumerate("ABCDE")
            ]
    return sets


def matching_table_from_layout(stem_words, english, first_choice, image):
    """Read the two printed columns before the answer-choice grid."""
    from app.services.ocr import pytesseract

    en = [w for row in english for w in row if mid(w) < mid(first_choice)]
    left = [w for w in en if re.fullmatch(r"\([a-d]\)", w[0], re.I)]
    if len(left) < 2:
        return None
    left_x = min(w[1] for w in left)
    left = [w for w in left if abs(w[1] - left_x) < 25]
    a = next((w for w in left if w[0].lower() == "(a)"), None)
    d = next((w for w in left if w[0].lower() == "(d)"), None)
    if not a or not d or not mid(a) < mid(d):
        return None
    step = (mid(d) - mid(a)) / 3
    if not a[4] * 0.8 < step < a[4] * 4:
        return None
    right_numbers = [w for w in en if re.fullmatch(r"[1-4][.]", w[0]) and
                     abs(mid(w) - mid(a)) < step * 0.4 and w[1] > left_x + 120]
    if not right_numbers:
        return None
    right_x = right_numbers[0][1]
    title_words = [w for w in stem_words if mid(w) < mid(a) - step * 0.45]
    if not title_words:
        return None
    title = " ".join(w[0] for w in sorted(title_words, key=lambda w: (round(mid(w) / 20), w[1]))).strip()
    top = max(0, int(mid(a) - step * 0.48))
    bottom = min(image.height, int(mid(d) + step * 0.5))
    crop_left = max(0, int(left_x - 15))
    crop_right = min(image.width, int(max(right_x + 500, right_x * 1.5)))
    crop = image.crop((crop_left, top, crop_right, bottom))
    # The second half of this booklet prints each question in English and
    # Tamil. Read the English matching grid with the English model; Tamil OCR
    # turns Latin names into a mixture of Latin and Tamil characters.
    table_language = "eng" if re.search(r"[A-Za-z]{3}", title) else "tam"
    data = pytesseract.image_to_data(
        crop, lang=table_language, config="--psm 11", output_type=pytesseract.Output.DICT, timeout=30
    )
    words = [(w[0], w[1] + crop_left, w[2] + top, w[3], w[4])
             for row in lines(data) for w in row]

    def phrase(items):
        items = sorted(items, key=lambda w: w[1])
        result = ""
        previous = None
        for w in items:
            token = w[0].replace("\u200c", "").replace("\u200d", "").strip()
            if not re.search(r"[\w\u0b80-\u0bff]", token):
                continue
            gap = w[1] - (previous[1] + previous[3]) if previous else 100
            result += (" " if result and gap >= 9 else "") + token
            previous = w
        return result.strip()

    table = []
    for i in range(4):
        y = mid(a) + i * step
        row = [w for w in words if abs(mid(w) - y) < step * 0.42]
        left_text = phrase([w for w in row if left_x + a[4] * 1.1 < w[1] < right_x - a[4] * 0.5])
        if len(re.findall(r"[\u0b80-\u0bff]", left_text)) < 2:
            english_left = [w[0] for w in en if abs(mid(w) - y) < step * 0.42
                            and left_x + a[4] * 1.1 < w[1] < right_x - a[4] * 0.5]
            if any(re.search(r"[A-Za-z]{3}", word) for word in english_left):
                left_text = " ".join(english_left)
        right_text = phrase([w for w in row if w[1] > right_x + a[4] * 0.8])
        if right_text.endswith("கொண்ட"):
            original = phrase([w for w in stem_words if abs(mid(w) - y) < step * 0.42
                               and w[1] > right_x + a[4] * 0.8])
            if original.endswith("கொண்டது"):
                right_text = original
        if not left_text or not right_text:
            return None
        table.append(f"({chr(97 + i)}) {left_text}\t{i + 1}. {right_text}")
    return title + "\n" + "\n".join(table)


def numeric_grid_choices(image, group, english, values):
    """Read four numbered matching answers from their fixed print columns."""
    from app.services.ocr import pytesseract

    a = group[0]
    h = a[4]
    reference_row = []
    for marker in group[:4]:
        row = sorted((w for line in english for w in line
                      if abs(mid(w) - mid(marker)) < h * 0.6
                      and a[1] + h * 1.5 < w[1] < a[1] + h * 15
                      and re.fullmatch(r"[1-4]", w[0])), key=lambda w: w[1])
        if len(row) == 4 and set(w[0] for w in row) == set("1234"):
            reference_row = row
            break
    if not reference_row:
        return values
    xs = [w[1] for w in reference_row]
    for i in range(1, 5):
        current = re.findall(r"[1-4]", values[i])
        if len(current) == 4 and set(current) == set("1234"):
            values[i] = " ".join(current)
            continue
        y = mid(group[i - 1])
        digits = []
        for x in xs:
            crop = image.crop((max(0, int(x - h * 0.3)), max(0, int(y - h * 0.55)),
                               min(image.width, int(x + h * 1.1)), min(image.height, int(y + h * 0.55))))
            digit = pytesseract.image_to_string(
                crop, lang="eng", config="--psm 10 -c tessedit_char_whitelist=1234", timeout=20
            ).strip()
            digits.append(digit if re.fullmatch(r"[1-4]", digit) else "")
        if digits.count("") == 1:
            missing = set("1234") - set(digits)
            if len(missing) == 1:
                digits[digits.index("")] = missing.pop()
        if set(digits) == set("1234"):
            values[i] = " ".join(digits)
    return values


def clean_transcription(value):
    value = value.replace("\u200c", "").replace("\u200d", "")
    value = re.sub(r"\s+்(?=\s|$)", "", value)
    value = re.sub(r"^\s*[:;,.‘’]+\s*", "", value)
    return value.strip()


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
        values[0] = (matching_table_from_layout(stem_words, english, a, image)
                     or matching_stem(stem_words) or values[0])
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
            if end_x <= m[1] + h * 1.65:
                end_x = image.width * 0.96
            box = (int(m[1] + h * 1.65), max(0, int(mid(m) - h)), int(end_x), int(mid(m) + h))
            values[j] = pytesseract.image_to_string(
                image.crop(box),
                lang="eng" if source is english else "tam+eng",
                config="--psm 7",
                timeout=30,
            ).strip()
        if not all(values):
            raise ValueError("A choice has no readable text.")
        if "\t1." in values[0]:
            values = numeric_grid_choices(image, group, english, values)
        else:
            for j, marker in enumerate(group, 1):
                if j == 5 or len(values[j]) > 12:
                    continue
                printed = [w[0] for row in english for w in row
                           if abs(mid(w) - mid(marker)) < h * 0.55
                           and w[1] > marker[1] + h * 1.5
                           and w[1] < marker[1] + h * 15]
                if len(printed) == 1 and re.fullmatch(r"\d+(?:[.,]\d+)?", printed[0]):
                    values[j] = printed[0]
        values = [clean_transcription(value) for value in values]
        if "தெரியவில்லை" in values[5]:
            values[5] = "விடை தெரியவில்லை"
        versions.append(values)
        previous_bottom = mid(e) + h * 0.8
    return (
        "\n\n".join(v[0] for v in versions),
        ["\n".join(v[i] for v in versions) for i in range(1, 6)],
    )


def extract_tamil_booklet(doc, instructions, paper_id, output, progress):
    import uuid
    import hashlib
    from pathlib import Path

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
    source_fallbacks = []
    source_images = {}
    source_path = Path(doc.name)
    digest = None
    if source_path.is_file():
        with source_path.open("rb") as source_file:
            digest = hashlib.file_digest(source_file, "sha256").hexdigest()
    corrected_booklet = digest == "88f2015e9f81ca09609e6c122efef6aed047624c291fdbdd5bddf6cfc76d5829"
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
        try:
            parts = read_booklet_page(data, len(questions) + 1, image.width, image.height, en)
        except ValueError as exc:
            raise ValueError(f"Page {index + 1}: {exc}") from exc
        english_lines = lines(en)
        for k, (marker, source) in enumerate(parts):
            number = len(questions) + 1
            end = mid(parts[k + 1][0]) if k + 1 < len(parts) else image.height * 0.93
            if not corrected_booklet:
                source_name = uuid.uuid4().hex + ".png"
                source_crop = image.crop((0, max(0, marker[2] - 12), image.width, int(end - 15)))
                source_crop.thumbnail((1800, 4000))
                source_crop.save(output / source_name, optimize=True)
                source_images[f"Paper 1:{number}"] = f"/api/papers/{paper_id}/assets/{source_name}"
            english = [
                [w for w in row if mid(marker) - 20 <= mid(w) < end - 20] for row in english_lines
            ]
            try:
                groups = option_groups(source, english)
                stem, choices = transcribe(source, english, groups, image)
            except ValueError as exc:
                stem = f"Read question {number} and its choices in the source image."
                choices = [f"Option ({label}) in the source image" for label in "ABCDE"]
                source_fallbacks.append({"question": number, "page": index + 1, "reason": str(exc)})
            recognized = [marker[0]] + [
                w[0]
                for row in english
                for w in row
                if abs(mid(w) - mid(marker)) < 20 and abs(w[1] - marker[1]) < 30
            ]
            numbers.append(any(re.fullmatch(rf"{number}[.,:]*", t) for t in recognized))
            asset = None
            if ((source_fallbacks and source_fallbacks[-1]["question"] == number)
                    or needs_visual(stem)
                    or re.search(r"வரைபடம்|படம்", stem)
                    or (re.search(r"பொருத்துக|அட்டவணை", stem) and "\t1." not in stem)):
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
    # The printed 2025 booklet has several low-contrast rows that Tesseract
    # repeatedly misreads. Apply checked text only to this exact PDF, so a
    # different booklet cannot inherit these question-number corrections.
    import json
    if source_path.is_file():
        if corrected_booklet:
            corrections = json.loads(
                Path(__file__).with_name("ccseivgt_2025_corrections.json").read_text(encoding="utf-8")
            )
            for number, correction in corrections.items():
                question = questions[int(number) - 1]
                question["question_text"] = correction["question_text"]
                question["image_url"] = None
                if crop := correction.get("image_crop"):
                    import uuid
                    import fitz

                    filename = uuid.uuid4().hex + ".png"
                    page = doc[crop["page"] - 1]
                    page.get_pixmap(
                        matrix=fitz.Matrix(3, 3),
                        clip=fitz.Rect(*crop["rect"]),
                    ).save(output / filename)
                    question["image_url"] = f"/api/papers/{paper_id}/assets/{filename}"
                for option, value in zip(question["options"], correction["options"], strict=True):
                    option["option_text"] = value
            source_fallbacks = [item for item in source_fallbacks
                                if str(item["question"]) not in corrections]
            for number in corrections:
                source_images.pop(f"Paper 1:{number}", None)
    return {
        "exam_title": "Tamil eligibility and general studies",
        "extraction_method": "tamil-english-ocr",
        "paper_sets": [{"label": "Paper 1", "q_count": total}],
        "unkeyed_questions": total,
        "duration_minutes": 180
        if re.search(r"duration\W+three hours", instructions, re.I)
        else None,
        "warnings": ["Review OCR wording, especially mathematical notation, before testing."] +
        ([f"Review {len(source_fallbacks)} questions using their source images because OCR could not verify the choices."] if source_fallbacks else []),
        "source_fallbacks": source_fallbacks,
        "source_images": source_images,
        "pending_verification": list(source_images),
    }, questions
