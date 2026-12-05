"""Locate Tesseract when a Windows installer hasn't added it to PATH."""
import os
import shutil
from pathlib import Path

import pytesseract

if os.name == "nt" and not shutil.which("tesseract"):
    for variable, subdir in (("LOCALAPPDATA", "Programs"), ("ProgramFiles", "")):
        root = os.environ.get(variable)
        if root:
            executable = Path(root) / subdir / "Tesseract-OCR" / "tesseract.exe"
            if executable.is_file():
                pytesseract.pytesseract.tesseract_cmd = str(executable)
                break


def has_language(code):
    try:
        return code in pytesseract.get_languages()
    except Exception:
        return False


def devanagari_scan(image):
    """True when a scanned page carries Hindi text (needs the hin OCR data)."""
    if not has_language("hin"):
        return False
    try:
        small = image.convert("L")
        small.thumbnail((1400, 1400))
        text = pytesseract.image_to_string(small, lang="hin", config="--psm 6", timeout=60)
    except Exception:
        return False
    return sum("\u0900" <= c <= "\u097f" for c in text) >= 25
