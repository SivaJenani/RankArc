"""Extract numbered MCQs from multi-set, two-column, searchable PDFs."""
import re
import uuid
from collections import Counter
from pathlib import Path

from app.services.math_text import pdf_words
from app.services.scan_text import phrase, hide_printed_answers, needs_visual
from app.services.sections import categories_from_questions

NUMBER = re.compile(r"0*(\d{1,3})[.)]")
LABEL = re.compile(r"\(([A-D])\)")
ANSWER = re.compile(r"\bAns:\s*([A-D])\b", re.I)
HEADING = re.compile(r"SSC CGL[^\n]*HELD ON:[^\n]*", re.I)
SECTIONS = ("General Intelligence", "General Awareness", "Quantitative Aptitude", "English Language")


def _page_reading_text(page):
    """Ignore late PDF drawing blocks that point back up the same column."""
    output = []
    last_y = [-1.0, -1.0]
    for block in page.get_text("blocks", sort=False):
        if block[6] != 0:
            continue
        # Page numbers in the footer can split a question across pages. They
        # must not become part of the stem (for example "all 8 three").
        if re.fullmatch(r"\s*\d{1,3}\s*", block[4]) and block[1] > page.rect.height * .95:
            continue
        column = int((block[0] + block[2]) / 2 >= page.rect.width / 2)
        if block[1] < last_y[column] - 20:
            continue
        output.append(block[4])
        last_y[column] = max(last_y[column], block[1])
    return "".join(output)


def _reading_order_entries(page_texts):
    """Pair each printed answer with its question in the PDF's reading order.

    The drawing order of a two-column page can alternate columns halfway
    through a question. Coordinates remain useful for crops, but not for
    pairing an answer or a continuation with a numbered question.
    """
    pages = [re.sub(rf"\n\s*{index + 1}\s*$", "", text.rstrip())
             for index, text in enumerate(page_texts)]
    document_text = "\n\n".join(pages)
    headings = list(HEADING.finditer(document_text))
    result = {}
    for set_index, heading in enumerate(headings):
        section = document_text[heading.end():headings[set_index + 1].start()
                                if set_index + 1 < len(headings) else None]
        cursor = 0
        for number in range(1, 101):
            marker = re.search(rf"(?m)^0*{number}\.\s+", section[cursor:])
            if not marker:
                break
            start = cursor + marker.end()
            answer = ANSWER.search(section[start:])
            if not answer:
                break
            body = section[start:start + answer.start()]
            cursor = start + answer.end()
            labels = [(match.start(), match.end(), match[1])
                      for match in LABEL.finditer(body)]
            sequences = [labels[i:i + 4] for i in range(len(labels) - 3)
                         if [label for _, _, label in labels[i:i + 4]] == list("ABCD")]
            stem = None
            choices = None
            if sequences:
                markers = sequences[-1]
                stem = " ".join(body[:markers[0][0]].split())
                choices = [" ".join(body[end:markers[i + 1][0] if i < 3 else None].split())
                           for i, (_, end, _) in enumerate(markers)]
            result[(set_index, number)] = {"key": answer[1].upper(), "stem": stem,
                                           "choices": choices}
    return result


def _shared_passages(page_texts):
    """Find a printed passage that introduces a numbered question range."""
    document_text = "\n\n".join(page_texts)
    headings = list(HEADING.finditer(document_text))
    passages = {}
    for set_index, heading in enumerate(headings):
        section = document_text[heading.end():headings[set_index + 1].start()
                                if set_index + 1 < len(headings) else None]
        for match in re.finditer(r"(?:Comprehension|Reading Passage)\s*\(\s*Q\.?\s*(\d{1,3})\s*[-–]\s*(\d{1,3})\s*\)",
                                 section, re.I):
            first, last = map(int, match.groups())
            if not (1 <= first <= last <= 100):
                continue
            next_question = re.search(rf"(?m)^\s*0*{first}\.\s+", section[match.end():])
            if not next_question:
                continue
            body = section[match.end():match.end() + next_question.start()]
            body = re.sub(r"^\s*Read the following passage carefully and answer the\s+questions that follow\.\s*",
                          "", body, flags=re.I)
            passage = " ".join(body.split())
            if len(passage) < 80 or len(passage) > 10000:
                continue
            for number in range(first, last + 1):
                passages[(set_index, number)] = passage
    return passages


def _plain_source_entry(source):
    stem, choices = source["stem"], source["choices"]
    if not stem or not _safe_source_choices(choices):
        return False
    combined = stem + " ".join(choices)
    if any(value in combined for value in ("\ufffd", "√", "≈", "testbook", "HELD ON:")):
        return False
    if re.search(r"\b(?:if|when)\s*,|\bvalue\s+of\s*[.?,]|\[Take\s*\]", stem, re.I):
        return False
    return True


def _safe_source_choices(choices):
    if not choices or not all(choices):
        return False
    if sum(bool(re.fullmatch(r"[\d.,]+", value)) for value in choices) >= 3 \
            and not all(re.fullmatch(r"[\d.,]+", value) for value in choices):
        return False
    return all(len(value) < 240 and not re.search(r"[\ufffd√≈∑∫]|\bAns:|\bHELD ON:", value)
               for value in choices)


def _contaminated_choice(value, typical_length):
    return (len(value) > max(60, typical_length * 4)
            and bool(re.search(r"[√≈∑∫]|(?:\b\d+\b\s+){6}", value)))


def _aligned_fraction_choices(entry, doc, cache):
    """Recover four simple stacked choices only when each bar matches a label."""
    from app.services.fractions import fraction_words

    labeled = [(word, region[0]) for word, region in zip(entry["words"], entry["regions"])
               if LABEL.fullmatch(word[4])]
    sequences = [labeled[i:i + 4] for i in range(len(labeled) - 3)
                 if [LABEL.fullmatch(word[4])[1] for word, _ in labeled[i:i + 4]] == list("ABCD")]
    if not sequences:
        return None
    labels = sequences[-1]
    pages = {page_index for _, page_index in labels}
    if len(pages) != 1:
        return None
    page_index = pages.pop()
    if page_index not in cache:
        page = doc[page_index]
        recovered, _ = fraction_words(page, pdf_words(page))
        cache[page_index] = [word for word in recovered
                             if re.fullmatch(r"\\frac\{\d+\}\{\d+\}", word[4])]
    fractions = cache[page_index]
    result = []
    used = set()
    for label, _ in labels:
        matches = [(index, word) for index, word in enumerate(fractions)
                   if index not in used
                   and 0 <= word[0] - label[2] < 80
                   and abs((word[1] + word[3] - label[1] - label[3]) / 2) < 7]
        if len(matches) != 1:
            return None
        index, word = matches[0]
        used.add(index)
        result.append(word[4])
    return result


def is_column_paper(doc):
    if len(doc) < 2:
        return False
    page = doc[0]
    width = page.rect.width
    words = pdf_words(page)
    labels = [w for w in words if NUMBER.fullmatch(w[4]) and w[0] < width * .16]
    right = [w for w in words if NUMBER.fullmatch(w[4]) and width * .49 < w[0] < width * .65]
    return len(labels) >= 2 and len(right) >= 2 and bool(HEADING.search(page.get_text()))


def extract_column_paper(pdf_path, paper_id, upload_dir, progress=None):
    import fitz
    from PIL import Image

    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    entries = {}
    ordered_numbers = []
    ordered_answers = []
    set_name = None
    set_index = -1
    with fitz.open(pdf_path) as doc:
        page_texts = [_page_reading_text(page) for page in doc]
        source_entries = _reading_order_entries(page_texts)
        shared_passages = _shared_passages(page_texts)
        for page_index, page in enumerate(doc):
            if progress:
                progress(15 + int(60 * page_index / len(doc)), f"Reading page {page_index + 1}/{len(doc)}")
            heading = HEADING.search(page.get_text())
            if heading:
                set_index += 1
                set_name = heading.group().strip()
            width = page.rect.width
            for col, (left, right) in enumerate(((0, width / 2), (width / 2, width))):
                words = [w for w in pdf_words(page) if left <= (w[0] + w[2]) / 2 < right]
                # Preserve printed line order within one column.
                words.sort(key=lambda w: (w[5], w[6], w[7]))
                for word_index, word in enumerate(words):
                    marker = NUMBER.fullmatch(word[4])
                    number_x = 35 if col == 0 else width / 2 + 7
                    if marker and abs(word[0] - number_x) < 9 and 1 <= int(marker[1]) <= 100:
                        ordered_numbers.append((set_index, int(marker[1])))
                    if word[4].lower() == 'ans:' and word_index + 1 < len(words):
                        label = words[word_index+1][4].strip('().:').upper()
                        if label in 'ABCD' and len(label) == 1:
                            ordered_answers.append((set_index, label))
                anchors = []
                for index, word in enumerate(words):
                    match = NUMBER.fullmatch(word[4])
                    number_x = 35 if col == 0 else width / 2 + 7
                    if match and abs(word[0] - number_x) < 9:
                        number = int(match[1])
                        if 1 <= number <= 100:
                            anchors.append((index, number))
                for pos, (start, number) in enumerate(anchors):
                    end = anchors[pos+1][0] if pos+1 < len(anchors) else len(words)
                    entry = entries.setdefault((set_index, number),
                        {"number": number, "set": set_name or f"Set {set_index+1}", "words": [], "regions": [],
                         "anchor": (page_index, col, words[start][1], words[start][3]),
                         "end": (page_index, col, words[end][1] if end < len(words) else page.rect.height)})
                    for word in words[start+1:end]:
                        entry["words"].append(word)
                        entry["regions"].append((page_index, col, word[1], word[3]))
                # The top of a column can finish a question that began in the
                # previous column or page. Its number is the one before the
                # first printed anchor here.
                if anchors:
                    previous = entries.get((set_index, anchors[0][1]-1)) if anchors[0][1] > 1 else None
                    if previous:
                        for word in words[:anchors[0][0]]:
                            previous["words"].append(word)
                            previous["regions"].append((page_index, col, word[1], word[3]))
        for entry in entries.values():
            if not entry['regions']:
                entry['regions'].append(entry['anchor'])
        if len(ordered_numbers) != len(ordered_answers):
            raise ValueError("Could not align the printed answers with the numbered questions.")
        printed_keys = {}
        for number, answer in zip(ordered_numbers, ordered_answers):
            if number[0] != answer[0]:
                raise ValueError("An answer crossed into a different paper set.")
            printed_keys[number] = answer[1]
        questions = []
        fraction_cache = {}
        for entry_key in sorted(entries):
            source = source_entries.get(entry_key)
            printed_key = source["key"] if source else printed_keys.get(entry_key)
            question = _finish(entries[entry_key], doc, paper_id, output, Image, printed_key)
            suspect = (any("source image" in option["option_text"] for option in question["options"])
                       or re.search(r"\bENGLISH LANGUAGE\b|[√≈∑∫]|\b(?:if|when)\s*,|\bvalue\s+of\s*[.?,]"
                                    r"|\[Take\s*\]|\bAns:\s*[A-D]\b",
                                    question["question_text"], re.I))
            if source and suspect and _safe_source_choices(source["choices"]):
                if source["stem"]:
                    question["question_text"] = source["stem"]
                for option, value in zip(question["options"], source["choices"]):
                    option["option_text"] = value
                if _plain_source_entry(source) and not needs_visual(source["stem"]):
                    question["image_url"] = None
            if any("source image" in option["option_text"] for option in question["options"]):
                fractions = _aligned_fraction_choices(entries[entry_key], doc, fraction_cache)
                if fractions:
                    for option, value in zip(question["options"], fractions):
                        option["option_text"] = value
                    if not needs_visual(question["question_text"]):
                        question["image_url"] = None
            _flag_missing_diagram(question)
            if passage := shared_passages.get(entry_key):
                question["question_text"] = f"[passage]{passage}[/passage]\n{question['question_text']}"
            questions.append(question)
    counts = Counter(q["paper_set"] for q in questions)
    if not counts or any(count != 100 for count in counts.values()):
        raise ValueError(f"Could not verify all 100 questions in each set: {dict(counts)}")
    image_choices = sum(any("source image" in option["option_text"] for option in question["options"])
                        for question in questions)
    warnings = ["Review extracted symbols, diagrams, answer choices and printed answer keys against the original PDF before starting a test."]
    if image_choices:
        warnings.append(f"{image_choices} question(s) still have answer choices visible only in the original image. Review or transcribe them before testing.")
    meta = {"exam_title": "SSC CGL", "paper_sets": [{"label": name, "q_count": count} for name, count in counts.items()],
            "categories": categories_from_questions(questions), "duration_minutes": None,
            "unkeyed_questions": sum(not any(o["is_correct"] for o in q["options"]) for q in questions),
            "extraction_method": "two-column-text-with-source-images",
            "warnings": warnings}
    return meta, questions


def _flag_missing_diagram(question):
    """A literal source placeholder is not a usable diagram or an answer key."""
    if "DIAGRAM_OR_GEOMETRIC" not in question["question_text"]:
        return
    question["question_text"] = "[missing-stimulus] " + question["question_text"].replace(
        "DIAGRAM_OR_GEOMETRIC", "").strip()
    question["explanation"] = "The uploaded PDF has a diagram placeholder in place of the figure needed to answer this question."
    for option in question["options"]:
        option["is_correct"] = False


_MARGINS = {}


def _margins(doc):
    key = id(doc)
    if key not in _MARGINS:
        _MARGINS.clear()
        try:
            from app.services.figure_clean import page_margins
            _MARGINS[key] = page_margins(doc)
        except Exception:
            _MARGINS[key] = {}
    return _MARGINS[key]


def _region_rects(entry, doc):
    """Clip rectangle of each (page, column) a question occupies, without page headers/footers."""
    import fitz
    margins = _margins(doc)
    regions = []
    for page_index, col, _, _ in entry["regions"]:
        if (page_index, col) not in regions:
            regions.append((page_index, col))
    result = []
    for page_index, col in regions:
        page = doc[page_index]
        y_values = [(top, bottom) for p, c, top, bottom in entry["regions"] if p == page_index and c == col]
        left = col * page.rect.width / 2
        top = min(v[0] for v in y_values)
        bottom = max(v[1] for v in y_values)
        if (page_index, col) == entry['anchor'][:2]:
            top = min(top, entry['anchor'][2])
            bottom = max(bottom, entry['end'][2])
        rect = page.rect & fitz.Rect(left, max(0, top - 8), left + page.rect.width / 2,
                                     min(page.rect.height, bottom + 8))
        if (page_index, col) == entry['anchor'][:2] and entry['end'][2] < page.rect.height:
            rect.y1 = min(rect.y1, entry['end'][2] - 4)
        header, footer = margins.get(page_index, (0, page.rect.height))
        if rect.y0 < header < rect.y1 - 6:
            rect.y0 = header
        if rect.y1 > footer > rect.y0 + 6:
            rect.y1 = footer
        result.append((page_index, col, rect))
    return result


def _render(page, rect, image_type, words_in_rect=()):
    import fitz
    factor = min(5.0, max(2.0, 900 / max(rect.width, 1)))
    pix = page.get_pixmap(matrix=fitz.Matrix(factor, factor), clip=rect, alpha=False)
    crop = image_type.frombytes('RGB', (pix.width, pix.height), pix.samples)
    try:
        from PIL import ImageDraw
        masks = [w for w in page.get_text("words", clip=rect) if w[4] == "DIAGRAM_OR_GEOMETRIC"]
        if masks:
            draw = ImageDraw.Draw(crop)
            for w in masks:
                draw.rectangle((int((w[0] - rect.x0) * factor) - 3, int((w[1] - rect.y0) * factor) - 3,
                                int((w[2] - rect.x0) * factor) + 3, int((w[3] - rect.y0) * factor) + 3), fill="white")
    except Exception:
        pass
    image_words = [(w[4], int((w[0] - rect.x0) * factor), int((w[1] - rect.y0) * factor),
                    int((w[2] - w[0]) * factor), int((w[3] - w[1]) * factor), 100) for w in words_in_rect]
    return hide_printed_answers(crop, image_words) if image_words else crop


def _finish(entry, doc, paper_id, output, image_type, printed_key=None):
    from app.services import figure_clean
    entry = dict(entry)
    rects = _region_rects(entry, doc)
    fitted = []
    for page_index, col, rect in rects:
        try:
            header, footer = _margins(doc).get(page_index, (0, doc[page_index].rect.height))
            boxes = [w for w, r in zip(entry["words"], entry["regions"]) if r[0] == page_index and r[1] == col]
            rect = figure_clean.fit_region(doc[page_index], rect, boxes, header, footer)
        except Exception:
            pass
        fitted.append((page_index, col, rect))
    rects = fitted
    # Real tables become table markup; figures are cropped on their own.
    table_blocks = []
    figure_crops = []
    drop = set()
    for page_index, col, rect in rects:
        page = doc[page_index]
        header, footer = _margins(doc).get(page_index, (0, page.rect.height))
        try:
            tables = figure_clean.find_region_tables(page, rect)
            figure = figure_clean.find_region_figure(page, rect, tables, header, footer)
        except Exception:
            tables, figure = [], None
        hits = [i for i, w in enumerate(entry["words"])
                if entry["regions"][i][0] == page_index and entry["regions"][i][1] == col]
        for bbox, rows in tables:
            inside = [i for i in hits if figure_clean._inside_center(entry["words"][i], bbox)]
            if inside:
                drop.update(inside)
                table_blocks.append((min(entry["words"][i][1] for i in inside), figure_clean.table_markup(rows)))
        if figure is not None:
            drop |= figure_clean.figure_words(entry["words"], figure, [i for i in hits if i not in drop])
            figure_crops.append((page_index, figure))
    if drop:
        keep = [i for i in range(len(entry["words"])) if i not in drop]
        entry["words"] = [entry["words"][i] for i in keep]
        entry["regions"] = [entry["regions"][i] for i in keep]
    words = entry["words"]
    markers = [(i, LABEL.fullmatch(w[4])[1]) for i, w in enumerate(words) if LABEL.fullmatch(w[4])]
    # Direction lists may contain earlier letter labels. The answer labels are
    # the last complete A-D sequence preceding the printed answer key.
    sequences = [markers[i:i+4] for i in range(len(markers)-3)
                 if [label for _, label in markers[i:i+4]] == list("ABCD")]
    markers = sequences[-1] if sequences else []
    answer = ANSWER.search(phrase([(w[4],) for w in words]))
    key = printed_key or (answer[1].upper() if answer else None)
    stem = phrase([(w[4],) for w in words[:markers[0][0] if markers else None]]).strip()
    # The printed answer key and placeholder tokens never belong in the question text.
    stem = re.split(r"\bAns:\s*(?:[A-D]\b)?", stem, maxsplit=1, flags=re.I)[0]
    stem = re.sub(r"(?:\(\s*[A-D]\s*\)\s*)+$", "", stem).strip()
    if re.fullmatch(r"(?:\(\s*[A-D]\s*\)\s*)*", stem) or re.fullmatch(r"[\W\d_]*", stem):
        stem = ""
    if table_blocks and stem:
        stem = stem + "\n\n" + "\n\n".join(markup for _, markup in sorted(table_blocks))
    choices = []
    for index, (start, label) in enumerate(markers):
        end = markers[index+1][0] if index < 3 else len(words)
        value = phrase([(w[4],) for w in words[start+1:end]]).strip()
        value = re.split(r"\bAns:\s*[A-D]\b", value, maxsplit=1, flags=re.I)[0].strip()
        choices.append(value)
    lengths = sorted(len(value) for value in choices if value)
    typical = lengths[len(lengths) // 2] if lengths else 0
    choices = ["" if _contaminated_choice(value, typical) else value for value in choices]
    plain_stem = re.sub(r"\[(matrix|table)\].*?\[/\1\]", "", stem, flags=re.S)
    incomplete = (not markers or not stem or not all(choices)
                  or re.search(r"\b(?:if|when)\s*,|\bvalue\s+of\s*[.?,]|\[Take\s*\]",
                               plain_stem, re.I))
    if not stem:
        stem = "Read the question in the source image."
    choices = [value or f"Option ({label}) in the source image" for label, value in zip("ABCD", choices + [''] * 4)]
    image_url = None
    # The image keeps unknown glyphs and drawings. Tables already shown as
    # tables and figures cropped on their own do not need the whole question band.
    whole = incomplete or '\ufffd' in stem + ''.join(choices)
    keyword = re.search(r'\b(diagram|figure|graph|table)\b|\bmatrix\b', plain_stem, re.I) and not table_blocks
    crops = []
    if whole or (keyword and not figure_crops):
        for page_index, col, rect in rects:
            hit = [w for w, r in zip(entry["words"], entry["regions"]) if r[0] == page_index and r[1] == col]
            crops.append(_render(doc[page_index], rect, image_type, hit))
    elif figure_crops:
        import fitz
        for page_index, figure in figure_crops:
            pad = fitz.Rect(figure.x0 - 4, figure.y0 - 4, figure.x1 + 4, figure.y1 + 4) & doc[page_index].rect
            crops.append(_render(doc[page_index], pad, image_type))
    if crops:
        montage = image_type.new('RGB', (max(im.width for im in crops), sum(im.height for im in crops)), 'white')
        y = 0
        for crop in crops:
            montage.paste(crop, (0, y)); y += crop.height
        filename = uuid.uuid4().hex + '.png'
        montage.save(output / filename, optimize=True)
        image_url = f'/api/papers/{paper_id}/assets/{filename}'
    return {"question_number": entry["number"], "paper_set": entry["set"], "question_text": stem,
            "question_type": "mcq", "image_url": image_url, "section": SECTIONS[(entry["number"]-1)//25],
            "options": [{"label": label, "option_text": value, "is_correct": label == key}
                        for label, value in zip("ABCD", choices)], "explanation": None}
