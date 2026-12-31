"""The CV designs. Each one is data; pdf.py and docx.py know how to draw the parts it names."""

from dataclasses import dataclass, field, replace
from typing import Literal


@dataclass(frozen=True)
class Template:
    """One design. The content is always the same, only the look changes."""

    name: str
    about: str
    font: Literal["serif", "sans", "book", "humanist"] = "sans"
    accent: str = "#1f4e79"
    layout: Literal["single", "timeline", "sidebar-left", "sidebar-right"] = "single"
    header: Literal["left", "center", "split", "banner", "boxed"] = "left"
    heading: Literal["plain", "rule", "double", "band", "solid", "bar", "lines"] = "rule"
    caps: bool = False  # section headings in capitals
    dates: Literal["stack", "right"] = "stack"  # beside the employer, or at the right edge
    skills: Literal["inline", "columns"] = "inline"
    panel: str = ""  # background of a sidebar, or of a banner when it is not the accent color
    size: float = 10.5
    titles: dict[str, str] = field(default_factory=dict)  # section names that replace the usual ones
    order: tuple[str, ...] = ()  # a fixed section order; empty keeps the order chosen for this job
    label: str = ""  # printed above the name

    @property
    def ats_safe(self) -> bool:
        """One column read from top to bottom is what applicant tracking software handles best."""
        return self.layout == "single"

    @property
    def group(self) -> str:
        """The filter this design appears under."""
        return "Europass" if self.label else "ATS-safe" if self.ats_safe else "Designer"


def _parts(color: str) -> list[float]:
    """Split "#rrggbb" into three numbers from 0 to 1."""
    return [int(color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]


def _hex(parts: list[float]) -> str:
    """Join three numbers from 0 to 1 into "#rrggbb"."""
    return "#" + "".join(f"{round(part * 255):02x}" for part in parts)


def brightness(color: str) -> float:
    """How light a color looks, from 0 to 1 (the WCAG formula)."""
    linear = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4 for p in _parts(color)]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def recolor(look: "Template", accent: str) -> "Template":
    """Use the user's own color. It is darkened until text in it is easy to read on white paper."""
    parts = _parts(accent)
    while 1.05 / (brightness(_hex(parts)) + 0.05) < 4.5:
        parts = [part * 0.92 for part in parts]
    color, panel = _hex(parts), look.panel
    if panel:  # a dark panel takes the color itself, a light one takes a soft tint of it
        panel = color if brightness(panel) < 0.4 else _hex([1 - 0.1 * (1 - part) for part in parts])
    return replace(look, accent=color, panel=panel)


_SIDE = {"heading": "rule", "caps": True, "size": 10}

TEMPLATES: dict[str, Template] = {
    # ---- one column: the safest choice for online applications
    "classic": Template("Classic", "Centered and traditional. Suits any job.", "serif", "#000000", header="center"),
    "modern": Template("Modern", "Clean, with navy headings.", heading="plain"),
    "executive": Template("Executive", "Double rules for senior roles.", "book", "#1b2a41", header="center", heading="double", caps=True, dates="right", size=11),
    "minimal": Template("Minimal", "Quiet and spacious.", "humanist", "#333333", caps=True, dates="right", size=11),
    "corporate": Template("Corporate", "Name on the left, contacts on the right.", accent="#0b5394", header="split", heading="band", dates="right"),
    "elegant": Template("Elegant", "Bronze headings between fine lines.", "serif", "#7a5230", header="center", heading="lines"),
    "finance": Template("Finance", "The compact style used in banking.", "book", "#000000", header="center", caps=True, dates="right", size=10.5),
    "consultant": Template("Consultant", "Crisp, with dates on the right.", "humanist", "#0f4c5c", dates="right", size=11),
    "academic": Template("Academic", "Formal, for research and teaching.", "book", "#5b2333", dates="right", size=11),
    "engineer": Template("Engineer", "Skills in columns, easy to scan.", accent="#006d77", header="split", heading="bar", dates="right", skills="columns"),
    "compact": Template("Compact", "Fits a long career in less space.", "humanist", "#2f4858", caps=True, dates="right", size=10),
    "healthcare": Template("Healthcare", "Calm green bands.", "humanist", "#1b6f6a", heading="band", size=11),
    "legal": Template("Legal", "Framed name, strict layout.", "book", "#2b2b2b", header="boxed", heading="double", caps=True, dates="right", size=11),
    "graduate": Template("Graduate", "Light and friendly, for a first job.", accent="#3d5a98", header="banner", panel="#e6ecf7", heading="plain", skills="columns"),
    "horizon": Template("Horizon", "A bold navy header.", accent="#16324f", header="banner", heading="bar", dates="right"),
    "emerald": Template("Emerald", "A deep green header.", "humanist", "#14532d", header="banner", caps=True, dates="right", size=11),
    "slate": Template("Slate", "Dark gray with solid headings.", accent="#37474f", header="banner", heading="solid", dates="right", skills="columns"),
    "burgundy": Template("Burgundy", "Wine red with serif text.", "serif", "#6d1a36", header="banner", heading="lines", size=10),
    # ---- two columns: for sending to a person
    "timeline": Template("Timeline", "Your career along a line.", accent="#1d5b8f", layout="timeline", heading="plain"),
    "chronicle": Template("Chronicle", "Dates in the margin, serif text.", "book", "#44392d", layout="timeline", header="center", heading="rule", caps=True, size=11),
    "atlas": Template("Atlas", "Navy sidebar with contacts and skills.", accent="#1c3553", layout="sidebar-left", panel="#1c3553", **_SIDE),
    "nordic": Template("Nordic", "Pale sidebar, plenty of air.", "humanist", "#2f5d73", layout="sidebar-left", panel="#eaf0f3", **{**_SIDE, "size": 10.5}),
    "metro": Template("Metro", "Teal sidebar on the right.", accent="#0f5f66", layout="sidebar-right", panel="#0f5f66", **_SIDE),
    "studio": Template("Studio", "Charcoal and terracotta, for creative work.", accent="#a4452c", layout="sidebar-left", panel="#2d2a2a", **_SIDE),
    "berlin": Template("Berlin", "Warm light sidebar on the right.", "humanist", "#8a4b16", layout="sidebar-right", panel="#f6efe6", **{**_SIDE, "size": 10.5}),
    "prestige": Template("Prestige", "Forest green sidebar with serif text.", "serif", "#1f4a38", layout="sidebar-left", panel="#1f4a38", **{**_SIDE, "size": 9.5}),
    # ---- Europass: the section names and order of the European format, without the EU's logo
    "europass": Template(
        "Europass",
        "The European layout, for jobs and study in the EU.",
        accent="#004494",
        layout="timeline",
        label="Curriculum vitae",
        caps=True,
        size=10,
        titles={"summary": "About me", "education": "Education and training", "skills": "Personal skills", "languages": "Language skills"},
        order=("summary", "experience", "education", "languages", "skills", "soft_skills", "projects", "certifications", "courses", "awards", "publications", "conferences", "memberships", "volunteering", "interests", "references"),
    ),
}
