import fitz
from app.services.radicals import radical_words
from app.services.local_extractor import extract_questions


class FakePage:
    def __init__(self, drawings):
        self._drawings = drawings

    def get_drawings(self, extended=False):
        return self._drawings


def test_radicals_ignore_drawings_without_items():
    page = FakePage([
        {"type": "clip", "level": 0},
        {"type": "group", "level": 1, "rect": fitz.Rect(0, 0, 50, 20)},
        {"type": "fs", "level": 1, "rect": fitz.Rect(0, 0, 50, 20)},
    ])
    words = [(1, 1, 5, 5, "x", 0, 0, 0)]
    assert radical_words(page, words)[0] == words


def test_q_dot_numbering_without_trailing_punctuation():
    text = "Q.1 First?\n(A) a\n(B) b\n(C) c\n(D) d\nQ.2 Second?\n(A) a\n(B) b\n(C) c\n(D) d\n"
    _, questions = extract_questions(text)
    assert [q["question_number"] for q in questions] == [1, 2]


def test_tolerant_mode_keeps_readable_questions():
    text = "1. First?\n(A) a\n(B) b\n(C) c\n(D) d\n2. broken\n(A) a only\n3. Third?\n(A) a\n(B) b\n(C) c\n(D) d\n"
    meta, questions = extract_questions(text, tolerant=True)
    assert [q["question_number"] for q in questions] == [1, 3]
    assert "2" in meta["warnings"][0]


def test_repeated_numbering_under_one_heading_becomes_separate_parts():
    block = "\n".join(f"{n}. Q{n}?\n(A) a\n(B) b\n(C) c\n(D) d" for n in (1, 2, 3))
    text = f"(Held On: 9 Sep 2024 Shift-1)\n{block}\n{block}\n"
    meta, questions = extract_questions(text)
    assert len(questions) == 6
    assert len({q["paper_set"] for q in questions}) == 2
