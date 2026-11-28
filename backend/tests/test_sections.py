from app.services.local_extractor import extract_questions
from app.services.sections import categories_from_questions, page_section_markers, question_section, section_heading


def test_detects_printed_sections_and_ignores_question_sentences():
    assert section_heading("Quantitative Aptitude Q 51–75") == "Quantitative Aptitude"
    assert section_heading("Section B: General Science") == "General Science"
    assert section_heading("Part II — Reasoning") == "Reasoning"
    assert section_heading("1. What is logical reasoning?") is None
    assert section_heading("Which subject is General Awareness?") is None


def test_docx_text_sections_have_ranges_and_are_removed_from_options():
    meta, questions = extract_questions("""Practice
General Awareness
1. First question?
(A) yes (B) no
2. Second question?
(A) yes (B) no
Quantitative Aptitude
3. Third question?
(A) one (B) two
""")
    assert [category["name"] for category in meta["categories"]] == ["General Awareness", "Quantitative Aptitude"]
    assert [(category["q_start"], category["q_end"], category["count"]) for category in meta["categories"]] == [(1, 2, 2), (3, 3, 1)]
    assert questions[1]["options"][1]["option_text"] == "no"
    assert question_section(meta["categories"], 3, "Paper 1") == "Quantitative Aptitude"


def test_repeated_numbering_stays_with_its_paper_set():
    categories = categories_from_questions([
        {"question_number": 1, "section": "Reasoning", "paper_set": "Shift 1"},
        {"question_number": 1, "section": "General Awareness", "paper_set": "Shift 2"},
    ])
    assert question_section(categories, 1, "Shift 1") == "Reasoning"
    assert question_section(categories, 1, "Shift 2") == "General Awareness"
    assert question_section(categories, 1) is None


def test_no_heading_does_not_invent_a_section():
    assert categories_from_questions([{"question_number": 1}]) == []


def test_native_and_ocr_word_rows_detect_heading_with_range():
    words = [(text, index * 100, 30, 80, 20, 99) for index, text in enumerate(["General", "Awareness", "Q", "26–50"])]
    assert page_section_markers(words) == [(40, "General Awareness")]
