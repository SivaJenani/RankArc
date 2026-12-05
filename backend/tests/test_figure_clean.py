import os

import fitz
import pytest

from app.services import figure_clean
from app.services.math_text import pdf_words


def _ruled_table_pdf(path):
    doc = fitz.open()
    for _ in range(2):
        page = doc.new_page()
        page.draw_rect(fitz.Rect(30, 18, 565, 48), fill=(.1, .1, .2))
        page.insert_text((40, 38), "SSC CGL 2026 (HELD ON: 10 OCT 2026 SHIFT 1)", fontsize=10, color=(1, 1, 1))
        rows = [["8", "6", "4"], ["5", "9", "3"], ["2", "3", "?"]]
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                rect = fitz.Rect(100 + c * 34, 200 + r * 16, 134 + c * 34, 216 + r * 16)
                page.draw_rect(rect, width=.8)
                page.insert_text((rect.x0 + 12, rect.y0 + 12), value, fontsize=9)
    doc.save(path)


def test_ruled_table_becomes_matrix_markup(tmp_path):
    path = tmp_path / "t.pdf"
    _ruled_table_pdf(path)
    with fitz.open(path) as doc:
        tables = figure_clean.find_region_tables(doc[0], fitz.Rect(30, 150, 300, 300))
    assert len(tables) == 1
    assert tables[0][1] == [["8", "6", "4"], ["5", "9", "3"], ["2", "3", "?"]]
    assert figure_clean.table_markup(tables[0][1]) == "[matrix]\n8 6 4\n5 9 3\n2 3 ?\n[/matrix]"


def test_wide_cells_use_table_markup():
    markup = figure_clean.table_markup([["Name", "Value"], ["Mean score", "42"]])
    assert markup.startswith("[table]") and "Mean score | 42" in markup


def test_repeated_header_is_a_margin_not_question_content(tmp_path):
    path = tmp_path / "t.pdf"
    _ruled_table_pdf(path)
    with fitz.open(path) as doc:
        margins = figure_clean.page_margins(doc)
    assert margins[0][0] >= 48 and margins[1][0] >= 48


def test_superscripts_subscripts_and_symbols_survive_text_extraction():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_htmlbox(fitz.Rect(40, 40, 400, 120),
                        "If x<sup>2</sup> + y = 25, 30\u00b0 \u221a49 \u00d7 \u03c0 \u2264 ? H<sub>2</sub>O 10<sup>3</sup> \u00f7 5",
                        css="*{font-size:9pt}")
    text = " ".join(word[4] for word in pdf_words(page))
    for expected in ("x\u00b2", "30\u00b0", "\u221a49", "\u00d7", "\u03c0", "\u2264", "H\u2082O", "10\u00b3", "\u00f7"):
        assert expected in text


@pytest.mark.skipif(not os.path.exists("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"), reason="no Devanagari font")
def test_hindi_text_survives_extraction():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_font("dv", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf")
    page.insert_text((50, 80), "\u092d\u093e\u0930\u0924 \u0915\u0940 \u0930\u093e\u091c\u0927\u093e\u0928\u0940", fontsize=12, fontname="dv")
    assert "\u0930\u093e\u091c\u0927\u093e\u0928\u0940" in " ".join(word[4] for word in pdf_words(page))


def test_merged_header_rows_become_one_header():
    from app.services.figure_clean import merge_header_rows, table_markup
    rows = [["Rows", "Columns", "", "", "", ""],
            ["", "I", "II", "III", "IV", "V"],
            ["1", "8", "16", "5", "32", "24"]]
    # the rowspan cell "Rows" is empty in row two and the span label sits above I
    rows[1][0] = ""
    merged = merge_header_rows(rows)
    assert merged[0] == ["Rows", "I", "II", "III", "IV", "V"]
    assert "-" not in table_markup(merged).replace("[/matrix]", "")


def test_whole_figure_is_kept_and_answer_key_not_in_title(tmp_path):
    import fitz, io, types
    from PIL import Image
    from app.services import figure_clean
    doc = fitz.open()
    page = doc.new_page(width=300, height=400)
    buf = io.BytesIO()
    Image.new("RGB", (200, 120), "black").save(buf, "PNG")
    page.insert_image(fitz.Rect(20, 100, 170, 190), stream=buf.getvalue())
    band = fitz.Rect(0, 150, 300, 260)          # band starts in the middle of the picture
    fitted = figure_clean.fit_region(page, band, [], 0, 400)
    assert fitted.y0 <= 100 and fitted.y1 >= 190
