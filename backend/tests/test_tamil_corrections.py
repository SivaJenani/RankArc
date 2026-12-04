import json
from pathlib import Path


def test_checked_tamil_transcriptions_remain_unicode_and_complete():
    path = Path(__file__).resolve().parents[1] / "app/services/ccseivgt_2025_corrections.json"
    corrections = json.loads(path.read_text(encoding="utf-8"))
    assert set(map(str, range(1, 201))) == corrections.keys()
    for number, correction in corrections.items():
        question = correction["question_text"]
        choices = correction["options"]
        if int(number) <= 100:
            assert any("\u0b80" <= char <= "\u0bff" for char in question), number
        assert "\ufffd" not in question, number
        assert "Read question" not in question, number
        assert len(choices) == 5, number
        assert all(choice.strip() and "\ufffd" not in choice for choice in choices), number
        assert all("Option (" not in choice for choice in choices), number
    assert corrections["2"]["question_text"].count("\n") == 4
    assert corrections["15"]["question_text"].count("\n") == 4
    assert corrections["151"]["image_crop"]["page"] == 83
    assert corrections["189"]["image_crop"]["page"] == 118
    assert "x³" in corrections["193"]["question_text"]
    assert "⁻³" in corrections["194"]["question_text"]
