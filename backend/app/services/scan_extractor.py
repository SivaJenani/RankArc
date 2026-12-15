"""Extract selectable question text and retain source illustrations when needed."""
import logging
import os
import re
import uuid
from app.services.scan_text import KEY, needs_visual, center, clean_words, phrase, read_choices, hide_printed_answers
from pathlib import Path
from app.services.sections import page_section_markers, categories_from_questions

logger = logging.getLogger(__name__)
# Tesseract otherwise creates many threads per page on small free hosts.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")


def _gutter(image):
    """Find the x to split a two-column page at, or None for a single-column page.

    Scores every column of pixels in the middle of the page by how much ink crosses it down
    the text block. A printed gutter is the one band where almost nothing crosses. When no
    such band sits near the middle, the page is read whole rather than guessed at.
    """
    grey = image.convert("L")
    width, height = grey.size
    strip = grey.crop((0, int(height * .08), width, int(height * .92)))
    rows, cols = strip.height, strip.width
    pixels = strip.load()
    ink = []
    for x in range(cols):
        dark = 0
        for y in range(0, rows, 3):
            if pixels[x, y] < 120:
                dark += 1
        ink.append(dark)
    window = max(4, cols // 300)
    best_score, best_x = None, None
    for x in range(int(cols * .40), int(cols * .60)):
        score = sum(ink[max(0, x - window):x + window + 1]) / (2 * window + 1)
        if best_score is None or score < best_score:
            best_score, best_x = score, x
    if best_score is None or best_score > 5:
        return None
    return best_x


def _at_column_start(x, width, gutter):
    """True when a word sits at the left edge of the page or of the second column."""
    if x < width * .15:
        return True
    return bool(gutter) and gutter <= x < gutter + width * .15


def _ocr_words(image, pytesseract, language, timeout=90, split=True):
    """OCR a page in reading order, one column at a time when the page has two columns."""
    gutter = _gutter(image) if split else None
    boxes = []
    if gutter is None:
        boxes.append((image, 0))
    else:
        boxes.append((image.crop((0, 0, gutter, image.height)), 0))
        boxes.append((image.crop((gutter, 0, image.width, image.height)), gutter))
    words = []
    for crop, offset in boxes:
        data = pytesseract.image_to_data(crop, lang=language, config="--psm 6",
                                         output_type=pytesseract.Output.DICT, timeout=timeout)
        for i in range(len(data["text"])):
            value = data["text"][i].strip()
            if value:
                words.append((value, data["left"][i] + offset, data["top"][i],
                              data["width"][i], data["height"][i], float(data["conf"][i])))
    return words, gutter


def extract_scanned_paper(pdf_path, paper_id, upload_dir, progress=None, selected_exam=None):
    import fitz
    from app.services.ocr import pytesseract
    from PIL import Image
    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    all_questions = []
    expected = 1
    set_no = 1
    set_sizes = {}
    duration = None
    title = "Scanned paper"
    ocr_pages = []
    ticks = {}
    pending_verification = []
    continuation_pages = []
    source_images = {}
    hindi_scan = {}
    current_section = None
    with fitz.open(pdf_path) as doc:
        if doc.needs_pass:
            raise ValueError("Upload an unlocked PDF.")
        if len(doc) > 300:
            raise ValueError("Please split scanned PDFs into files of at most 300 pages.")
        for pno, page in enumerate(doc):
            if progress:
                progress(15 + int(60 * pno / max(len(doc), 1)), f"Reading scanned page {pno + 1}/{len(doc)} with local OCR")
            pix = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            # Searchable graphics PDFs retain their native text coordinates, avoiding
            # OCR damage. Scanned pages use the same boundary/crop pipeline.
            from app.services.math_text import pdf_words
            native = pdf_words(page)
            from app.services.radicals import radical_words
            try:
                native, radical_strokes = radical_words(page, native)
            except Exception:
                logger.warning("Radical recovery skipped on page %s", pno + 1, exc_info=True)
                radical_strokes = []
            from app.services.fractions import fraction_words
            try:
                native, fraction_bars = fraction_words(page, native)
            except Exception:
                logger.warning("Fraction recovery skipped on page %s", pno + 1, exc_info=True)
                fraction_bars = []
            native_text = " ".join(w[4] for w in native)
            if len(re.sub(r"\s", "", native_text)) >= 40 and "\ufffd" not in native_text:
                page_ocr = False
                gutter_x = None
                scale_x, scale_y = image.width / page.rect.width, image.height / page.rect.height
                words = [(w[4].strip(), int(w[0]*scale_x), int(w[1]*scale_y),
                          int((w[2]-w[0])*scale_x), int((w[3]-w[1])*scale_y), 100.0)
                         for w in native if w[4].strip()]
            else:
                page_ocr = True
                try:
                    available = pytesseract.get_languages()
                    tamil_paper = bool(re.search("[\u0b80-\u0bff]", native_text)) or bool(selected_exam and selected_exam.upper().startswith("TNPSC"))
                    if tamil_paper and "tam" not in available:
                        raise ValueError("Tamil OCR data is unavailable. Install tam.traineddata before uploading this scanned Tamil paper.")
                    ocr_language = "tam+eng" if tamil_paper else "eng"
                    if not tamil_paper:
                        # Bilingual English+Hindi scans: decide once from the first scanned page.
                        if "hindi" not in hindi_scan:
                            from app.services.ocr import devanagari_scan
                            hindi_scan["hindi"] = devanagari_scan(image)
                        if hindi_scan["hindi"]:
                            ocr_language = "hin+eng"
                    words, gutter_x = _ocr_words(image, pytesseract, ocr_language, split=pno > 0)
                except pytesseract.TesseractNotFoundError as exc:
                    raise ValueError("Scanned PDFs require Tesseract OCR. Install Tesseract on the backend and restart it.") from exc
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError(f"Page {pno + 1} could not be read with local OCR. Upload a clearer scan or searchable PDF.") from exc

            text = " ".join(w[0] for w in words)
            section_markers = page_section_markers(words)
            if pno == 0 and re.search(r"\bccse\s*iv\s*gt\b", text, re.I):
                cover = pytesseract.image_to_string(image, lang="tam+eng", config="--psm 3", timeout=90)
                count = re.search(r"(?m)\b(\d{2,3})[ \t]+வினா", cover)
                if not count:
                    raise ValueError("Could not verify the question count on this Tamil booklet cover.")
                from app.services.tamil_booklet import extract_tamil_booklet
                instructions = f"contains {count[1]} questions\nTamil Eligibility\nGeneral Studies"
                if re.search(r"மூன்று\s+மணி", cover):
                    instructions += "\nDuration: three hours"
                return extract_tamil_booklet(doc, instructions, paper_id, output, progress)
            if pno == 0 and re.search(r"instructions.*backside of this booklet", text, re.I):
                last=doc[-1].get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False)
                cover=Image.frombytes("RGB",(last.width,last.height),last.samples)
                instructions=pytesseract.image_to_string(cover,config="--psm 6",timeout=90)
                if re.search(r"Tamil Eligibility",instructions,re.I) and re.search(r"General Studies",instructions,re.I):
                    from app.services.tamil_booklet import extract_tamil_booklet
                    return extract_tamil_booklet(doc,instructions,paper_id,output,progress)
                continue
            if pno == 0:
                if re.search(r"duration\s*:?\s*three\s*hours", text, re.I):
                    duration = 180
                match = re.search(r"(?:duration|time)\s*:?\s*(\d+)\s*(hours?|hrs?|minutes?|mins?)", text, re.I)
                if match:
                    duration = int(match[1]) * (60 if match[2].lower().startswith("h") else 1)
            # Instruction numbering is not question numbering. Blank backs are not questions.
            if re.search(r"important\s+instructions|space\s+for\s+rough\s+work", text, re.I):
                ocr_pages.append({"page": pno + 1, "questions": 0, "skipped": "instructions/rough work"})
                continue
            # Prefer the printed numbering style over bare numeric values in
            # matrices and answer choices. Those values are not question starts.
            numbered_prefix = re.compile(r"[^\w\d]*(\d{1,4})[.,:)]")
            has_numbered_prefix = any(
                (match := numbered_prefix.fullmatch(word))
                and int(match[1]) in ({expected, 1} if expected > 3 else {expected})
                and confidence >= 20 and x < image.width * .15
                for word, x, y, w, h, confidence in words
            )
            # A page always opens with a question start. When its number is ahead of the one we
            # expected, questions were missed on an earlier page: continue from the printed
            # number instead of failing the whole upload.
            page_first = None
            for word, x, y, w, h, confidence in sorted(words, key=lambda word: word[2]):
                if (re.fullmatch(r"[^\w\d]*(\d{1,4})[.,:)]*", word) and not word.startswith(("(", "["))
                        and confidence >= 20 and _at_column_start(x, image.width, gutter_x)
                        and image.height * .05 < y < image.height * .91):
                    page_first = int(re.fullmatch(r"[^\w\d]*(\d{1,4})[.,:)]*", word)[1])
                    break
            if page_first is not None and page_first > expected:
                expected = page_first
                set_no += 1
            candidates = []
            for word, x, y, w, h, confidence in words:
                match = (numbered_prefix.fullmatch(word) if has_numbered_prefix
                         else re.fullmatch(r"[^\w\d]*(\d{1,4})[.,:)]*", word))
                col_lo = gutter_x if (gutter_x and x >= gutter_x) else 0
                inside_line = any(
                    col_lo <= other[1] < x and abs(center(other) - (y + h / 2)) < min(other[4], h) * .5
                    for other in words
                )
                if (match and not inside_line and not word.startswith(("(", "["))
                        and confidence >= 20 and _at_column_start(x, image.width, gutter_x) and y < image.height * .91):
                    number = int(match[1])
                    # Compilations hold several shifts: numbering restarts at 1 near
                    # the top of a page or right under a new shift/paper heading.
                    heading_above = re.search(r"shift|held\s+on|paper|section", phrase(clean_words(
                        [w for w in words if y - 120 < center(w) < y - 2])), re.I) if y > image.height * .2 else True
                    if number == 1 and expected > 3 and heading_above:
                        set_no += 1
                        expected = 1
                    if number == expected:
                        candidates.append((number, y, h, set_no, x))
                        expected += 1
                    elif number > expected and number <= expected + 5:
                        # A number the scan did not read cleanly: keep the questions around it
                        # instead of failing the whole upload, and continue from this number.
                        candidates.append((number, y, h, set_no, x))
                        expected = number + 1
            if not candidates:
                if section_markers:
                    current_section = section_markers[-1][1]
                if all_questions and re.search(r"\([A-E]\)", text):
                    # Usually the options of a question that started on the previous page.
                    # That question is kept with its source image; note the page for review.
                    ocr_pages.append({"page": pno + 1, "questions": 0, "skipped": "continuation of previous page"})
                    continuation_pages.append(pno + 1)
                    continue
                ocr_pages.append({"page": pno + 1, "questions": 0, "skipped": "no numbered questions"})
                continue
            # A shared passage before the page's first question accompanies every crop.
            first_y = candidates[0][1]
            preceding = [w for w in words if center(w) < first_y - 12]
            leading = phrase(clean_words(preceding)) if preceding else ""
            if not re.search(r"read\b.*\b(?:passage|poem|extract|following)", leading, re.I):
                leading = ""
            scale = image.height / page.rect.height
            graphics = [drawing["rect"] for drawing in page.get_drawings()
                        if "rect" in drawing and tuple(drawing["rect"]) not in fraction_bars + radical_strokes]
            graphics.extend(info["bbox"] for info in page.get_image_info())
            for i, (number, y, height, qset, start_x) in enumerate(candidates):
                preceding_sections = [name for position, name in section_markers if position < y]
                if preceding_sections:
                    current_section = preceding_sections[-1]
                # Two printed columns: a question ends where the next question in its own
                # column starts, and it never borrows words from the other column.
                left_col = not gutter_x or start_x < gutter_x
                col_x0, col_x1 = ((0, image.width) if not gutter_x else
                                  ((0, gutter_x) if left_col else (gutter_x, image.width)))
                same_col = [c[1] for c in candidates[i + 1:]
                            if (not gutter_x) or ((c[4] < gutter_x) == left_col)]
                end = min(same_col) - 12 if same_col else image.height
                following_sections = [position for position, _ in section_markers if y + height < position < end]
                if following_sections:
                    end = min(following_sections) - 12
                segment = [w for w in words if y-12 <= center(w) < end
                           and col_x0 <= w[1] < col_x1]
                paper_label = f"Paper {qset}"
                review_key = f"{paper_label}:{number}"
                if page_ocr:
                    source_crop = image.crop((col_x0, max(0, y - 12), col_x1, int(end)))
                    source_crop.thumbnail((1800, 4000))
                    source_name = uuid.uuid4().hex + ".png"
                    source_crop.save(output / source_name, optimize=True)
                    source_images[review_key] = f"/api/papers/{paper_id}/assets/{source_name}"
                    pending_verification.append(review_key)
                source_question = False
                unresolved_choices = False
                try:
                    stem, choices, tick = read_choices(segment, number, image)
                except ValueError as exc:
                    # Formula glyphs can be positioned above/below their labels.
                    # Preserve the complete source when all choices are explicit.
                    labels = [w[0] for w in segment if re.fullmatch(r"\([A-E]\)", w[0])]
                    source_question = True
                    stem = "Read the question and answer choices in the source image."
                    if (str(exc) == f"Could not read all the text for question {number}."
                            and labels in (["(A)", "(B)", "(C)", "(D)"],
                                           ["(A)", "(B)", "(C)", "(D)", "(E)"])):
                        choice_count = len(labels)
                    else:
                        # Preserve this question for source review. Never turn
                        # guessed answer text into a playable mock-test item.
                        unresolved_choices = True
                        visible = [w[0] for w in segment]
                        choice_count = 5 if any(re.fullmatch(r"\(?E\)|E\.|5[.)]", value) for value in visible) else 4
                        if review_key not in source_images:
                            source_crop = image.crop((col_x0, max(0, y - 12), col_x1, int(end)))
                            source_crop.thumbnail((1800, 4000))
                            source_name = uuid.uuid4().hex + ".png"
                            source_crop.save(output / source_name, optimize=True)
                            source_images[review_key] = f"/api/papers/{paper_id}/assets/{source_name}"
                            pending_verification.append(review_key)
                    choices = [f"Option ({chr(65 + index)}) in the source image"
                               for index in range(choice_count)]
                    tick = None
                if tick:
                    ticks[str(number)] = tick
                key_match = KEY.search(phrase(segment))
                key = key_match[1].upper() if key_match else None
                # Exclude full-page scan backgrounds. A local figure in a
                # searchable PDF can be identified directly by its bounds.
                rects = [fitz.Rect(r) for r in graphics]
                figures = [r for r in rects if r.width > 10 and r.height > 10
                           and y-12 <= scale*r.y0 and scale*r.y1 <= end
                           and r.height < page.rect.height * .85]
                image_url = None
                # Fraction bars and radicals may be vector strokes omitted from
                # PDF text. Preserve the complete expression instead of flattened numbers.
                formula_strokes = any(
                    y - 12 <= scale * rect.y0 and scale * rect.y1 <= end
                    and rect.width > 2 and rect.height < 10
                    for rect in rects
                )
                if formula_strokes:
                    source_question = True
                    stem = "Read the question and answer choices in the source image."
                    choices = [f"Option ({chr(65 + index)}) in the source image" for index in range(len(choices))]
                # On a scanned page a whole-question band repeats the text and options in the
                # test view, so the band is not used: the figure pass attaches a
                # figure-only crop where the question actually has one.
                if not unresolved_choices and (source_question or figures or (needs_visual(stem) and not page_ocr)):
                    clean_image = hide_printed_answers(image, segment)
                    if figures and not source_question:
                        rect = fitz.Rect(figures[0])
                        for part in figures[1:]:
                            rect |= part
                        crop = clean_image.crop(tuple(round(v*scale) for v in rect))
                    else:
                        crop = clean_image.crop((0, max(0,y-12), image.width, end))
                    crop.thumbnail((1500, 4000))
                    filename = uuid.uuid4().hex + ".png"
                    crop.save(output / filename, optimize=True)
                    image_url = f"/api/papers/{paper_id}/assets/{filename}"
                all_questions.append({"question_number": number,
                    "section": current_section,
                    "question_text": (leading + "\n\n" + stem) if leading else stem,
                    "question_type": "mcq", "paper_set": paper_label, "image_url": image_url,
                    "options": [{"label": chr(65+j), "option_text": value, "is_correct": chr(65+j) == key}
                                for j,value in enumerate(choices)], "explanation": None})
            ocr_pages.append({"page": pno + 1, "questions": len(candidates)})
            if section_markers:
                current_section = section_markers[-1][1]
        if not all_questions:
            raise ValueError("No safely numbered questions located in this scan. Upload a clearer or searchable PDF.")
    n = len(all_questions)
    meta = {"exam_title": title, "paper_sets": [{"label": f"Paper {k}", "q_count": sum(q["paper_set"] == f"Paper {k}" for q in all_questions)} for k in range(1, set_no + 1) if any(q["paper_set"] == f"Paper {k}" for q in all_questions)],
            "categories": categories_from_questions(all_questions),
            "duration_minutes": duration, "unkeyed_questions": sum(not any(o["is_correct"] for o in q["options"]) for q in all_questions),
            "extraction_method": "local-text-with-figures", "source_pages": ocr_pages, "continuation_pages": continuation_pages, "suggested_ticks": ticks,
            "pending_verification": pending_verification, "source_images": source_images,
            "warnings": ["Review the extracted wording and choices for OCR errors. Tables and diagrams may include a source image.",
                         "Any visible source marks remain in the image and may reveal answers. Use a clean unmarked paper for a realistic test.",
                         *([f"Page(s) {', '.join(map(str, continuation_pages))} continue questions from the previous page. Check those questions' options against the PDF."] if continuation_pages else []),
                         "Only explicit printed Answer/Ans labels are read as keys. Check them in Review. Unkeyed questions are unscored; review any suggested ticks before using them for scoring."]}
    return meta, all_questions
