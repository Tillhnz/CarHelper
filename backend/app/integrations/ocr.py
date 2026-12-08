"""Texterkennung für Fotos (Fahrzeugschein) mit Tesseract, falls im Container installiert."""
from __future__ import annotations

import shutil
import subprocess
import tempfile


def available() -> bool:
    return shutil.which("tesseract") is not None


def image_to_text(data: bytes, suffix: str = ".jpg") -> str:
    if not available():
        raise RuntimeError("Tesseract ist nicht installiert")
    with tempfile.NamedTemporaryFile(suffix=suffix) as f:
        f.write(data)
        f.flush()
        res = subprocess.run(["tesseract", f.name, "stdout", "-l", "deu+eng", "--psm", "3"],
                             capture_output=True, timeout=60, check=False)
    if res.returncode != 0:
        raise RuntimeError("Texterkennung fehlgeschlagen")
    return res.stdout.decode("utf-8", "replace")
