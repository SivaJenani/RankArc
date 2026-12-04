from types import SimpleNamespace

import fitz

from app.services.fractions import fraction_words
from app.services.radicals import radical_words


def root_page(with_hook=True):
    point = fitz.Point
    curve = ('c', point(10, 26), point(12, 30), point(14, 26), point(17, 20))
    drawing = {'type': 'f', 'level': 1, 'rect': fitz.Rect(10, 20, 4000, 30),
               'items': ([curve] * 4 if with_hook else []) +
                        [('l', point(17, 20), point(4000, 20))]}
    return SimpleNamespace(get_drawings=lambda **kwargs: [
        {'type': 'clip', 'level': 0, 'scissor': fitz.Rect(10, 20, 23, 31)}, drawing])


def test_clipped_vector_root_preserves_coefficient_and_units():
    words = [(0, 20, 9, 32, '661.5', 1, 0, 0),
             (17, 20, 23, 32, '\u200b3', 1, 0, 1),
             (26, 20, 40, 32, 'cm²', 1, 0, 2)]
    restored, strokes = radical_words(root_page(), words)
    assert len(strokes) == 1
    assert [word[4] for word in restored] == ['661.5', 'cm²', r'\sqrt{3}']
    unchanged, strokes = radical_words(root_page(False), words)
    assert unchanged == words and not strokes


def test_root_without_readable_operand_is_not_guessed():
    words = [(17, 20, 23, 32, '?', 1, 0, 0)]
    assert radical_words(root_page(), words) == (words, [])


def test_fraction_with_root_in_separate_block():
    bar = fitz.Rect(10, 30, 30, 30.75)
    page = SimpleNamespace(get_drawings=lambda: [{'rect': bar}])
    words = [(17, 18, 23, 28, '1', 1, 0, 0),
             (10, 32, 30, 42, r'\sqrt{14}', 2, 0, 0)]
    restored, bars = fraction_words(page, words)
    assert len(bars) == 1
    assert [word[4] for word in restored] == [r'\frac{1}{\sqrt{14}}']


def test_empty_page():
    page = SimpleNamespace(get_drawings=lambda: [])
    assert fraction_words(page, []) == ([], [])
