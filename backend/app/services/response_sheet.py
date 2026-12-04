"""Extract searchable response sheets whose correct choices are marked in green."""

import re
import uuid
from pathlib import Path

from app.services.sections import categories_from_questions


QUESTION = re.compile(r"(?m)^Q\.(\d{1,4})(?=\s|$)")
ANSWER_HEADING = re.compile(r"(?m)^Ans\s*$")
CHOICE = re.compile(r"(?m)^([A-E])\.\s*")


def is_response_sheet(doc):
    """Recognize the source format before graphics trigger scan OCR."""
    sample = "\n".join(doc[index].get_text() for index in range(min(len(doc), 4)))
    return (len(QUESTION.findall(sample)) >= 3
            and len(ANSWER_HEADING.findall(sample)) >= 3
            and len(re.findall(r"(?m)^[A-D]\.\s*", sample)) >= 12)


def _green(color):
    red, green, blue = color >> 16 & 255, color >> 8 & 255, color & 255
    return green >= 110 and green > red * 1.2 and green > blue * 1.15


def _source_asset(page, output):
    filename = uuid.uuid4().hex + ".png"
    page.get_pixmap(matrix=__import__("fitz").Matrix(2, 2), alpha=False).save(output / filename)
    return filename


def _visual_question_asset(page, top, bottom, answer_top, output):
    import fitz
    from PIL import Image, ImageDraw

    clip = fitz.Rect(64, max(0, top - 2), page.rect.width - 35, min(page.rect.height, bottom))
    pix = page.get_pixmap(matrix=fitz.Matrix(3, 3), clip=clip, alpha=False)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    # Response marks reveal the answer. Keep the printed question and figures,
    # turn every answer colour black, and remove the tick/cross gutter.
    image = image.convert("L").point(lambda value: 0 if value < 205 else 255).convert("RGB")
    gutter_right = max(0, round((91 - clip.x0) * 3))
    answer_y = max(0, round((answer_top - clip.y0) * 3))
    ImageDraw.Draw(image).rectangle((0, answer_y, gutter_right, image.height), fill="white")
    filename = uuid.uuid4().hex + ".png"
    image.save(output / filename, optimize=True)
    return filename


def extract_response_sheet(pdf_path, paper_id, upload_dir, progress=None):
    import fitz

    output = Path(upload_dir) / "questions"
    output.mkdir(parents=True, exist_ok=True)
    questions = []
    pending = []
    source_images = {}
    with fitz.open(pdf_path) as doc:
        for page_index, page in enumerate(doc):
            text = page.get_text()
            markers = list(QUESTION.finditer(text))
            if not markers:
                continue
            if progress:
                progress(15 + int(65 * page_index / len(doc)),
                         f"Reading response sheet page {page_index + 1}/{len(doc)}")
            lines = [line for block in page.get_text("dict")["blocks"] if "lines" in block
                     for line in block["lines"]]
            question_lines = [line for line in lines if QUESTION.match(
                "".join(span["text"] for span in line["spans"]).strip())]
            option_spans = [span for line in lines for span in line["spans"]
                            if re.match(r"^[A-E]\.\s*", span["text"])]
            if len(question_lines) != len(markers):
                raise ValueError(f"Question layout on page {page_index + 1} needs manual review.")
            source_name = _source_asset(page, output)
            option_cursor = 0
            for index, marker in enumerate(markers):
                number = int(marker[1])
                if number != len(questions) + 1:
                    raise ValueError(f"Question numbers are incomplete near question {number}.")
                end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
                body = text[marker.end():end]
                heading = ANSWER_HEADING.search(body)
                if not heading:
                    raise ValueError(f"Answer choices are absent for question {number}.")
                stem = body[:heading.start()].strip()
                answer_body = body[heading.end():]
                choices = list(CHOICE.finditer(answer_body))
                labels = [choice[1] for choice in choices]
                if labels != ["A", "B", "C", "D"]:
                    raise ValueError(f"Answer choice layout needs review for question {number}.")
                values = []
                for position, choice in enumerate(choices):
                    last = choices[position + 1].start() if position + 1 < len(choices) else len(answer_body)
                    value = answer_body[choice.end():last]
                    value = re.split(r"(?m)^Blackbook\s*$", value)[0]
                    values.append(" ".join(value.split()))
                spans = option_spans[option_cursor:option_cursor + 4]
                option_cursor += 4
                if len(spans) != 4 or [span["text"][0] for span in spans] != labels:
                    raise ValueError(f"Answer colours need review for question {number}.")
                correct = [position for position, span in enumerate(spans) if _green(span["color"])]
                visual = not stem or not all(values)
                image_url = None
                if visual:
                    top = question_lines[index]["bbox"][1]
                    bottom = (question_lines[index + 1]["bbox"][1] if index + 1 < len(question_lines)
                              else page.rect.height - 38)
                    answer_lines = [line for line in lines if top <= line["bbox"][1] < bottom
                                    and "".join(span["text"] for span in line["spans"]).strip() == "Ans"]
                    answer_top = answer_lines[0]["bbox"][1] if answer_lines else top
                    visual_name = _visual_question_asset(page, top, bottom, answer_top, output)
                    image_url = f"/api/papers/{paper_id}/assets/{visual_name}"
                    stem = "Read the question and answer figures in the image."
                    values = [f"Figure {label}" for label in labels]
                key = f"Paper 1:{number}"
                pending.append(key)
                source_images[key] = f"/api/papers/{paper_id}/assets/{source_name}"
                questions.append({
                    "question_number": number, "question_text": stem,
                    "question_type": "mcq", "paper_set": "Paper 1",
                    "image_url": image_url,
                    "options": [{"label": label, "option_text": value,
                                 "is_correct": position in correct if len(correct) == 1 else False}
                                for position, (label, value) in enumerate(zip(labels, values))],
                })
            if option_cursor != len(option_spans):
                raise ValueError(f"Unassigned answer choices on page {page_index + 1}.")
    if not questions:
        raise ValueError("No questions found in this response sheet.")
    return {
        "exam_title": "Uploaded response sheet",
        "paper_sets": [{"label": "Paper 1", "q_count": len(questions)}],
        "categories": categories_from_questions(questions),
        "extraction_method": "native-colour-response-sheet",
        "pending_verification": pending,
        "source_images": source_images,
        "unkeyed_questions": sum(not any(option["is_correct"] for option in question["options"])
                                 for question in questions),
        "warnings": ["Compare every question, figure and answer against the original PDF before testing."],
    }, questions
