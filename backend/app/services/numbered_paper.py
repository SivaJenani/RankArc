"""Read searchable papers with Q-prefixed questions and numbered answer choices.

These papers often contain diagrams and advertisement pages. Their native PDF
text is more reliable than treating every graphic as a scanned question.
"""

import re
import uuid
from pathlib import Path

from app.services.sections import categories_from_questions


QUESTION = re.compile(r"(?m)^\s*Q\s*(\d{1,4})\s*[.)]\s*")
ANSWER = re.compile(r"(?m)^\s*Answer\s*:\s*([1-5])\b", re.I)
NUMBERED_CHOICE = re.compile(r"(?m)^\s*([1-5])[.)]\s*")
ROMAN_CHOICE = re.compile(r"(?m)^\s*(I|II|III|IV|V)\.\s+", re.I)
DIRECTIONS = re.compile(r"(?im)^\s*Directions\s*\(\s*(\d+)\s*[-–]\s*(\d+)\s*\)\s*:")


def _choices(text, pattern, labels):
    markers = list(pattern.finditer(text))
    for start in range(len(markers) - len(labels) + 1):
        group = markers[start:start + len(labels)]
        if [m[1].upper() for m in group] != labels:
            continue
        values = [" ".join(text[marker.end():group[i + 1].start() if i + 1 < len(group) else None].split())
                  for i, marker in enumerate(group)]
        if all(values):
            return text[:group[0].start()].strip(), values
    return text.strip(), None


def _page_index(offset, starts):
    return max(i for i, start in enumerate(starts) if start <= offset)


def extract_numbered_paper(pdf_path, paper_id, upload_dir, progress=None):
    import fitz

    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    with fitz.open(pdf_path) as doc:
        if doc.needs_pass:
            raise ValueError("Upload an unlocked PDF.")
        pages = [page.get_text() for page in doc]
        starts = []
        document = ""
        for page_text in pages:
            starts.append(len(document))
            document += page_text + "\n\f\n"
        markers = list(QUESTION.finditer(document))
        if not markers:
            raise ValueError("No Q-numbered questions found in this PDF.")
        numbers = [int(marker[1]) for marker in markers]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError("Question numbers are incomplete or out of order. Review the original PDF.")

        directions = []
        for marker in DIRECTIONS.finditer(document):
            next_question = next((q for q in markers if q.start() > marker.end()), None)
            if next_question and int(next_question[1]) == int(marker[1]):
                directions.append((int(marker[1]), int(marker[2]),
                                   document[marker.start():next_question.start()].strip(),
                                   _page_index(marker.start(), starts)))

        questions = []
        pending = []
        source_images = {}
        page_assets = {}
        prior_choices = None
        for i, marker in enumerate(markers):
            number = int(marker[1])
            if progress:
                progress(15 + int(65 * i / len(markers)), f"Reading question {number}/{len(markers)}")
            end = markers[i + 1].start() if i + 1 < len(markers) else len(document)
            block = document[marker.end():end]
            answer = ANSWER.search(block)
            if not answer:
                raise ValueError(f"Could not locate the printed answer for question {number}.")
            body = block[:answer.start()].strip()
            stem, choices = _choices(body, NUMBERED_CHOICE, [str(j) for j in range(1, 6)])
            active_direction = next(((text, page) for first, last, text, page in directions
                                     if first <= number <= last), None)
            if choices:
                prior_choices = choices
            elif active_direction:
                direction_text, _ = active_direction
                _, choices = _choices(direction_text, ROMAN_CHOICE, ["I", "II", "III", "IV", "V"])
                if not choices and prior_choices:
                    choices = prior_choices
            elif prior_choices and number > 1:
                # A booklet can continue a shared-choice set beyond the
                # printed directions range without repeating its choices.
                previous_stem = questions[-1]["question_text"]
                if "Conclusion" in previous_stem and "Conclusion" in stem:
                    choices = prior_choices
            if not choices:
                choices = [f"Transcribe option {j} from the PDF" for j in range(1, 6)]
            if active_direction:
                direction_text, _ = active_direction
                direction_stem, shared = _choices(direction_text, ROMAN_CHOICE,
                                                  ["I", "II", "III", "IV", "V"])
                stem = direction_stem + "\n\n" + stem

            page_no = _page_index(marker.start(), starts)
            source_page = active_direction[1] if active_direction else page_no
            # Reuse a rendered page for every question printed on it. A second
            # page is included when shared directions start on an earlier page.
            for index in {source_page, page_no}:
                if index not in page_assets:
                    filename = uuid.uuid4().hex + ".png"
                    doc[index].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).save(output / filename)
                    page_assets[index] = filename
            if source_page != page_no:
                from PIL import Image
                first = Image.open(output / page_assets[source_page])
                second = Image.open(output / page_assets[page_no])
                combined = Image.new("RGB", (max(first.width, second.width), first.height + second.height), "white")
                combined.paste(first, (0, 0))
                combined.paste(second, (0, first.height))
                filename = uuid.uuid4().hex + ".png"
                combined.save(output / filename, optimize=True)
            else:
                filename = page_assets[page_no]
            key = f"Paper 1:{number}"
            pending.append(key)
            source_images[key] = f"/api/papers/{paper_id}/assets/{filename}"
            questions.append({
                "question_number": number,
                "question_text": stem,
                "question_type": "mcq",
                "paper_set": "Paper 1",
                "image_url": None,
                "options": [{"label": chr(65 + j), "option_text": value,
                             "is_correct": j + 1 == int(answer[1])}
                            for j, value in enumerate(choices)],
            })

    return {
        "exam_title": "Uploaded paper",
        "paper_sets": [{"label": "Paper 1", "q_count": len(questions)}],
        "categories": categories_from_questions(questions),
        "extraction_method": "native-numbered-pdf",
        "pending_verification": pending,
        "source_images": source_images,
        "unkeyed_questions": 0,
        "warnings": ["Compare every question and option against the original PDF before testing."],
    }, questions
