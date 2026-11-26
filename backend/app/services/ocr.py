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
