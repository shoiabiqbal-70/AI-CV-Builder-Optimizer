"""Fonts for the PDF. Names such as "José" or "Łukasz" need a font with those letters."""

from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# (regular, bold) files, tried in order. The Dockerfile installs the Linux ones; Windows has the others.
_LINUX = Path("/usr/share/fonts/truetype")
_FOLDERS = [_LINUX / "dejavu", _LINUX / "crosextra", _LINUX / "liberation", Path("C:/Windows/Fonts"), Path("/System/Library/Fonts/Supplemental")]
_FILES = {
    "serif": [("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf"), ("georgia.ttf", "georgiab.ttf"), ("Georgia.ttf", "Georgia Bold.ttf")],
    "sans": [("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), ("arial.ttf", "arialbd.ttf"), ("Arial.ttf", "Arial Bold.ttf")],
    "book": [("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf"), ("times.ttf", "timesbd.ttf"), ("Times New Roman.ttf", "Times New Roman Bold.ttf")],
    "humanist": [("Carlito-Regular.ttf", "Carlito-Bold.ttf"), ("calibri.ttf", "calibrib.ttf"), ("Trebuchet MS.ttf", "Trebuchet MS Bold.ttf")],
}
_NEXT_BEST = {"book": "serif", "humanist": "sans"}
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
    if family in _NEXT_BEST:
        return register_fonts(_NEXT_BEST[family])
    return _BUILT_IN[family]  # these cover Western European letters only
