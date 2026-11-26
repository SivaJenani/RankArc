"""Verify the selected exam against document headings before extracting questions."""
import re
import unicodedata


ALIASES = {
    "TNPSC": ("tnpsc", "tamil nadu public service commission", "tamilnadu public service commission", "தமிழ்நாடு அரசுப் பணியாளர் தேர்வாணையம்"),
    "SSC": ("ssc", "staff selection commission"),
    "UPSC": ("upsc", "union public service commission"),
}

SSC_SECTIONS = {"general intelligence reasoning", "general intelligence and reasoning",
                "general awareness", "quantitative aptitude", "english comprehension"}


class ExamValidationError(ValueError):
    def __init__(self, message, selected, detected=None, probable=False):
        super().__init__(message)
        self.details = {"selected_exam": selected, "detected_exam": detected, "probable": probable}


def normalize(value: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", unicodedata.normalize("NFKC", value).casefold()).split())


def validate_exam_text(text: str, selected: str) -> str:
    normalized = f" {normalize(text)} "
    selected_normalized = normalize(selected)
    expected = next((key for key, aliases in ALIASES.items()
                     if selected_normalized in [normalize(alias) for alias in aliases]), selected)
    detected = [key for key, aliases in ALIASES.items()
                if any(f" {normalize(alias)} " in normalized for alias in aliases)]
    headings = {normalize(line) for line in text.splitlines()}
    probable = not detected and {"general awareness", "quantitative aptitude", "english comprehension"} <= headings and bool({"general intelligence reasoning", "general intelligence and reasoning"} & headings)
    if probable:
        detected = ["SSC"]
    if len(detected) > 1:
        raise ExamValidationError("This paper mentions multiple exams. Please upload a paper for one exam.", selected)
    if detected and detected[0] != expected:
        description = "appears to be for" if probable else "is for"
        raise ExamValidationError(f"The uploaded paper {description} {detected[0]}, but you selected {selected}. Please select {detected[0]} or upload a {selected} paper.", selected, detected[0], probable)
    if detected:
        return detected[0]
    if expected not in ALIASES and f" {selected_normalized} " in normalized:
        return selected
    raise ExamValidationError(f"You selected {selected}, but we could not identify the exam in this paper. Please upload a copy with the exam name included.", selected)


def validate_document_exam(file_path: str, selected: str) -> str:
    if file_path.lower().endswith(".pdf"):
        import fitz
        from PIL import Image
        from app.services.ocr import pytesseract
        headings = []
        with fitz.open(file_path) as document:
            if document.needs_pass:
                raise ValueError("This PDF is locked. Upload an unlocked copy.")
            if len(document) > 300:
                raise ValueError("Split this document into files of at most 300 pages.")
            for index, page in enumerate(document):
                text = page.get_text()
                if len(text.strip()) < 40 and index < 3:
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    try:
                        text = pytesseract.image_to_string(image, config="--psm 3", timeout=90)
                    except Exception as exc:
                        raise ValueError("Unable to read the exam heading. Upload a searchable PDF or a clearer copy.") from exc
                headings.append(_heading(text))
                headings.extend(line for line in text.splitlines() if normalize(line) in SSC_SECTIONS)
        text = "\n".join(headings)
    else:
        from app.services.parser import extract_text
        raw = extract_text(file_path)
        text = _heading(raw) + "\n" + "\n".join(line for line in raw.splitlines() if normalize(line) in SSC_SECTIONS)
    return validate_exam_text(text, selected)


def _heading(text: str) -> str:
    lines = []
    for line in text.splitlines()[:30]:
        if re.match(r"^\s*(?:Q(?:uestion)?\s*)?\d+\s*[.):]", line, re.I):
            break
        lines.append(line)
    return "\n".join(lines)
