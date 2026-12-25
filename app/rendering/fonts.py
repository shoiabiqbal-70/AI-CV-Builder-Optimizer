"""Fonts for the PDF. Names such as "José" or "Łukasz" need a font with those letters."""

from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# (regular, bold) files, tried in order. The Dockerfile installs DejaVu; Windows has the others.
_FOLDERS = [Path("/usr/share/fonts/truetype/dejavu"), Path("C:/Windows/Fonts"), Path("/System/Library/Fonts/Supplemental")]
_FILES = {
    "serif": [("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf"), ("georgia.ttf", "georgiab.ttf"), ("Georgia.ttf", "Georgia Bold.ttf")],
    "sans": [("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), ("arial.ttf", "arialbd.ttf"), ("Arial.ttf", "Arial Bold.ttf")],
}
_BUILT_IN = {"serif": ("Times-Roman", "Times-Bold"), "sans": ("Helvetica", "Helvetica-Bold")}


@lru_cache
def register_fonts(family: str) -> tuple[str, str]:
    """Register a font family once and return its regular and bold names."""
    for folder in _FOLDERS:
        for regular, bold in _FILES[family]:
            if (folder / regular).exists() and (folder / bold).exists():
                pdfmetrics.registerFont(TTFont(f"cv-{family}", str(folder / regular)))
                pdfmetrics.registerFont(TTFont(f"cv-{family}-bold", str(folder / bold)))
                return f"cv-{family}", f"cv-{family}-bold"
    return _BUILT_IN[family]  # these cover Western European letters only
