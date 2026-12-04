from app.services.column_extractor import (
    _contaminated_choice, _flag_missing_diagram, _page_reading_text, _plain_source_entry,
    _reading_order_entries, _safe_source_choices, _shared_passages,
)


def test_comprehension_passage_is_shared_only_with_its_question_range():
    pages = [
        "SSC CGL 2026 (HELD ON: 10 OCT 2026 SHIFT 1)\n"
        "Comprehension (Q. 96 - 97)\n"
        "Read the following passage carefully and answer the questions that follow.\n"
        "Sue and Johnsy lived together. Johnsy watched a leaf during a storm. "
        "Behrman painted the leaf to give her hope, and she gradually recovered.\n"
        "96. What did Johnsy watch?\n(A) A leaf\nAns: A\n"
        "97. Who painted it?\n(A) Behrman\nAns: A\n"
    ]
    passages = _shared_passages(pages)
    assert passages[(0, 96)].startswith("Sue and Johnsy lived together.")
    assert passages[(0, 96)] == passages[(0, 97)]
    assert "96." not in passages[(0, 96)]
    assert (0, 95) not in passages


def test_literal_missing_diagram_is_not_graded():
    question = {"question_text": "Choose the figure. DIAGRAM_OR_GEOMETRIC",
                "options": [{"is_correct": True}, {"is_correct": False}], "explanation": None}
    _flag_missing_diagram(question)
    assert question["question_text"] == "[missing-stimulus] Choose the figure."
    assert not any(option["is_correct"] for option in question["options"])
    assert "placeholder" in question["explanation"]


def test_reading_order_keeps_continuation_and_printed_answer_together():
    pages = [
        "SSC CGL 2026 (HELD ON: 10 OCT 2026 SHIFT 1)\n"
        "1. Identify the error. He was complete ignored during\n"
        "the discussion.\n(A) during\n(B) ignored\n(C) complete\n(D) discussion\nAns: C\n"
        "2. Arrange the sentences.\n1. First statement.\n2. Second statement.\n"
        "(A) 1-2\n(B) 2-1\n(C) 1\n(D) 2\nAns: A\n"
    ]
    entries = _reading_order_entries(pages)
    assert entries[(0, 1)] == {
        "key": "C",
        "stem": "Identify the error. He was complete ignored during the discussion.",
        "choices": ["during", "ignored", "complete", "discussion"],
    }
    assert entries[(0, 2)]["stem"].endswith("1. First statement. 2. Second statement.")
    assert _plain_source_entry(entries[(0, 1)])


def test_missing_formula_is_not_treated_as_complete_text():
    entries = _reading_order_entries([
        "SSC CGL 2026 (HELD ON: 10 OCT 2026 SHIFT 1)\n"
        "1. If , find the value of .\n(A) 1\n(B) 2\n(C) 3\n(D) 4\nAns: B\n"
    ])
    assert not _plain_source_entry(entries[(0, 1)])


def test_formula_spill_cannot_be_displayed_as_one_answer_choice():
    spill = "4862 " + "√1+m² " * 12
    assert _contaminated_choice(spill, typical_length=4)
    assert not _contaminated_choice("The candidate selected the correct answer after reading the passage.", 20)
    assert not _safe_source_choices(["4913", "4862 y³", "4964", "4896"])


def test_late_math_block_above_current_question_is_not_attached_to_it():
    from types import SimpleNamespace

    page = SimpleNamespace(rect=SimpleNamespace(width=600), get_text=lambda *_args, **_kwargs: [
        (305, 700, 560, 800, "82. Arrange the sentences.\n", 0, 0),
        (340, 160, 490, 185, "√(a + √b)\n", 1, 0),
        (305, 805, 560, 820, "(A) 1-2\n(B) 2-1\n(C) 1\n(D) 2\nAns: A\n", 2, 0),
    ])
    text = _page_reading_text(page)
    assert "√" not in text
    assert "Ans: A" in text


def test_footer_page_number_does_not_split_a_cross_page_sentence():
    from types import SimpleNamespace

    page = SimpleNamespace(rect=SimpleNamespace(width=600, height=840), get_text=lambda *_args, **_kwargs: [
        (305, 720, 560, 800, "Each pairwise percentage includes those attending all\n", 0, 0),
        (296, 820, 300, 828, "8\n", 1, 0),
    ])
    assert _page_reading_text(page) == "Each pairwise percentage includes those attending all\n"
