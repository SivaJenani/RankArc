import fitz
from docx import Document

from app.services.math_text import pdf_words, source_formatter
from app.services.math_text import _raised_from_neighbor, join_math_words
from app.services.parser import extract_text_from_docx
from app.services.local_extractor import extract_questions
from app.services.scan_text import clean_words
from app.services.fractions import fraction_words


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


def test_numeric_fraction_is_reconstructed_only_with_a_bar():
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((50, 70), "5", fontsize=10)
        page.insert_text((50, 84), "4", fontsize=10)
        words, bars = fraction_words(page, pdf_words(page))
        assert not bars
        assert not any("\\frac" in word[4] for word in words)
        page.draw_line((49, 73), (57, 73))
        words, bars = fraction_words(page, pdf_words(page))
        assert len(bars) == 1
        assert [word[4] for word in words] == [r"\frac{5}{4}"]


def test_separate_unflagged_exponent_uses_source_baseline():
    base = {"size": 10, "origin": (50, 60), "bbox": (50, 50, 60, 63), "chars": [{"c": ")"}]}
    exponent = {"size": 7, "origin": (60, 56), "bbox": (60, 49, 64, 58), "chars": [{"c": "2"}]}
    assert _raised_from_neighbor(exponent, [base, exponent])
    assert not _raised_from_neighbor({**exponent, "origin": (60, 60)}, [base])
    assert not _raised_from_neighbor({**exponent, "size": 10}, [base])
    assert join_math_words(["(x", "+", "2)", "²", "−", "(x", "−", "2)²"]) == "(x + 2)² − (x − 2)²"


def test_raised_digit_inside_one_span_survives_different_block_numbers():
    class Page:
        def get_text(self, kind, sort=False):
            if kind == "words":
                return [(0, -4, 40, 12, "9992", 0, 0, 0)]
            chars = [
                {"c": digit, "origin": (i * 10, 6 if i == 3 else 10),
                 "bbox": (i * 10, -4 if i == 3 else 0, (i + 1) * 10, 8 if i == 3 else 12)}
                for i, digit in enumerate("9992")
            ]
            return {"blocks": [{"number": 5, "lines": [{"dir": (1.0, 0.0),
                    "spans": [{"chars": chars, "size": 10, "flags": 0, "origin": (0, 10)}]}]}]}

    assert pdf_words(Page())[0][4] == "999²"


def test_algebraic_fraction_recovers_separate_runs_without_translation_bleed():
    from types import SimpleNamespace
    bar = fitz.Rect(10, 30, 65, 30.75)
    page = SimpleNamespace(get_drawings=lambda: [{"rect": bar}])
    words = [
        (20, 18, 25, 28, "x", 1, 0, 0),
        (25, 16, 28, 24, "³", 1, 1, 0),
        (35, 18, 45, 28, "−y", 1, 0, 1),
        (45, 16, 48, 24, "³", 1, 2, 0),
        (10, 32, 20, 42, "x²", 1, 3, 0),
        (23, 32, 28, 42, "+", 1, 3, 1),
        (30, 32, 40, 42, "xy", 1, 3, 2),
        (43, 32, 48, 42, "+", 1, 3, 3),
        (50, 32, 60, 42, "y²", 1, 3, 4),
        (20, 39, 30, 47, "x³", 2, 0, 0),
    ]
    restored, bars = fraction_words(page, words)
    assert len(bars) == 1
    assert any(word[4] == r"\frac{x³ −y³}{x² + xy + y²}" for word in restored)
    assert any(word[4] == "x³" and word[5] == 2 for word in restored)


def test_adjacent_fraction_rows_do_not_merge():
    from types import SimpleNamespace

    page = SimpleNamespace(get_drawings=lambda: [
        {"rect": fitz.Rect(10, 10.75, 16, 11.5)},
        {"rect": fitz.Rect(10, 30.75, 16, 31.5)},
    ])
    words = [
        (11, 2, 15, 10, "2", 1, 0, 0),
        (11, 11, 15, 19, "3", 1, 1, 0),
        (11, 22, 15, 30, "5", 1, 2, 0),
        (11, 31, 15, 39, "6", 1, 3, 0),
    ]
    restored, bars = fraction_words(page, words)
    assert len(bars) == 2
    assert [word[4] for word in restored] == [r"\frac{2}{3}", r"\frac{5}{6}"]
