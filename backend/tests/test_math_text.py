import fitz
from docx import Document

from app.services.math_text import pdf_words, source_formatter
from app.services.parser import extract_text_from_docx
from app.services.local_extractor import extract_questions
from app.services.scan_text import clean_words


def test_pdf_superscript_and_legacy_restore(tmp_path):
    path = tmp_path / "math.pdf"
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((50, 70), "x", fontsize=12)
        page.insert_text((56, 65), "2", fontsize=8)
        page.insert_text((50, 110), "CO2 and x2", fontsize=12)
        words = pdf_words(page)
        assert any("²" in word[4] for word in words)
        assert any(word[4] == "CO2" for word in words)
        document.save(path)
    # The source uses x2 both raised and flat. Do not guess for legacy text.
    assert source_formatter(str(path))("x2 and CO2") == "x2 and CO2"


def test_docx_preserves_superscript_in_paragraphs_and_tables(tmp_path):
    path = tmp_path / "math.docx"
    document = Document()
    paragraph = document.add_paragraph("Find x")
    paragraph.add_run("2").font.superscript = True
    paragraph.add_run(" + CO2")
    cell = document.add_table(rows=1, cols=1).cell(0, 0)
    cell.paragraphs[0].add_run("cm")
    cell.paragraphs[0].add_run("3").font.superscript = True
    document.save(path)
    assert extract_text_from_docx(str(path)) == "Find x² + CO2\ncm³"


def test_docx_subscript_and_special_symbols(tmp_path):
    path = tmp_path / "symbols.docx"
    document = Document()
    paragraph = document.add_paragraph("H")
    paragraph.add_run("2").font.subscript = True
    paragraph.add_run("O − × ÷ ± ≠ ≤ ≥ √ ∞ π θ α β ₹ ° ∈ ∪ ∩")
    document.save(path)
    assert extract_text_from_docx(str(path)) == "H₂O − × ÷ ± ≠ ≤ ≥ √ ∞ π θ α β ₹ ° ∈ ∪ ∩"


def test_pdf_subscript_preserves_baseline_numbers():
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((50, 70), "H", fontsize=12)
        page.insert_text((59, 73), "2", fontsize=8)
        page.insert_text((64, 70), "O", fontsize=12)
        page.insert_text((50, 110), "2026", fontsize=12)
        words = pdf_words(page)
        assert any("₂" in word[4] for word in words)
        assert any(word[4] == "2026" for word in words)


def test_question_parsing_preserves_unicode_symbols():
    _, questions = extract_questions("1. If α ≤ β, evaluate √(x²) − π.\n(A) ±2\n(B) ∞\n(C) ½\n(D) H₂O\nAnswer: A")
    assert questions[0]["question_text"] == "If α ≤ β, evaluate √(x²) − π."
    assert [option["option_text"] for option in questions[0]["options"]] == ["±2", "∞", "½", "H₂O"]


def test_scan_cleanup_keeps_small_math_symbols():
    words = [("Evaluate", 0, 0, 70, 20, 99), ("expression", 80, 0, 80, 20, 99)]
    symbols = [(symbol, 0, 0, 2, 3, 90) for symbol in ["−", "+", "²", "₂", "π", "√", ".", "≤"]]
    assert clean_words(words + symbols) == words + symbols
