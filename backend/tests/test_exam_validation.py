import pytest

from app.services.exam_validation import _heading, validate_exam_text


@pytest.mark.parametrize("text, selected, expected", [
    ("Tamil Nadu Public Service Commission\nGroup IV", "TNPSC", "TNPSC"),
    ("STAFF SELECTION COMMISSION", "SSC", "SSC"),
    ("Union Public Service Commission", "UPSC", "UPSC"),
    ("NEET UG 2026", "NEET UG", "NEET UG"),
    ("SSC CGL", "Staff Selection Commission", "SSC"),
])
def test_matching_exam(text, selected, expected):
    assert validate_exam_text(text, selected) == expected


@pytest.mark.parametrize("text, selected, message", [
    ("SSC CGL", "TNPSC", "but you selected"),
    ("UPSC", "NEET", "but you selected"),
    ("General knowledge", "TNPSC", "could not identify"),
    ("TNPSC and SSC", "TNPSC", "multiple exams"),
    ("CLASSICAL", "SSC", "could not identify"),
    ("NEET UG", "JEE", "could not identify"),
])
def test_rejected_exam(text, selected, message):
    with pytest.raises(ValueError, match=message):
        validate_exam_text(text, selected)


def test_question_mentions_are_not_exam_headings():
    heading = _heading("General knowledge\n1. Who chairs the UPSC?")
    with pytest.raises(ValueError, match="could not identify"):
        validate_exam_text(heading, "UPSC")


def test_layout_mismatch_is_labelled_probable():
    from app.services.exam_validation import ExamValidationError
    text = "General Intelligence & Reasoning\nGeneral Awareness\nQuantitative Aptitude\nEnglish Comprehension"
    with pytest.raises(ExamValidationError) as error:
        validate_exam_text(text, "TNPSC")
    assert str(error.value).startswith("The uploaded paper appears to be for SSC, but you selected TNPSC.")
    assert error.value.details == {"selected_exam": "TNPSC", "detected_exam": "SSC", "probable": True}


def test_explicit_mismatch_names_both_exams():
    from app.services.exam_validation import ExamValidationError
    with pytest.raises(ExamValidationError) as error:
        validate_exam_text("Staff Selection Commission", "TNPSC")
    assert str(error.value).startswith("The uploaded paper is for SSC, but you selected TNPSC.")
    assert error.value.details["probable"] is False
