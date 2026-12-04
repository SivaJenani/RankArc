from types import SimpleNamespace

import fitz

from app.services.llm_extractor import _read_document


def test_searchable_numbered_paper_with_graphics_and_shared_choices(tmp_path):
    pdf = tmp_path / "booklet.pdf"
    with fitz.open() as doc:
        page = doc.new_page()
        page.draw_rect(fitz.Rect(500, 20, 510, 30))
        page.insert_text((35, 45), "Directions (1-2): Choose the conclusion.", fontsize=10)
        page.insert_text((35, 70), "Q 1. Conclusion I is true?", fontsize=10)
        for n, choice in enumerate(("Only I", "Only II", "Both", "Neither", "Either"), 1):
            page.insert_text((35, 70 + 17 * n), f"{n}. {choice}", fontsize=10)
        page.insert_text((35, 175), "Answer: 2", fontsize=10)
        page.insert_text((35, 200), "Q 2. Conclusion II is true?", fontsize=10)
        page.insert_text((35, 220), "Answer: 1", fontsize=10)
        page.insert_text((35, 245), "Q 3. Conclusion III is true?", fontsize=10)
        page.insert_text((35, 265), "Answer: 3", fontsize=10)
        doc.new_page().insert_text((35, 45), "Advertisement", fontsize=10)
        doc.save(pdf)

    meta, questions = _read_document(str(pdf), 42, SimpleNamespace(upload_dir=str(tmp_path)))

    assert meta["extraction_method"] == "native-numbered-pdf"
    assert len(questions) == 3
    assert len(meta["pending_verification"]) == 3
    assert questions[0]["options"][1]["option_text"] == "Only II"
    assert questions[2]["options"][2]["option_text"] == "Both"
    assert questions[2]["options"][2]["is_correct"]
    assert all(meta["source_images"][f"Paper 1:{n}"] for n in (1, 2, 3))
