"""The PowerPoint of a showcase carousel, put together at download time with the PowerPoint template of the bank.

Bruno, 18/11/2026: « transformer mes showcase en présentation PowerPoint aux couleurs de la BNP, ici dans le IA hub
mais de manière générale ». The template of the bank never leaves the bank: like its logo, it is dropped by hand in
config/branding/ (any .potx or .pptx there), a folder that no delivery writes. Without it, a neutral template in the
colours of the kit (development machine, the demo online).

What a carousel says comes from ai-driven-delivery (`make diapos`), copied by the survey into
site/presentation/diapos/: <carousel>.json (each slide in French and English: title, key message, points, footnote,
speaker notes) and the pictures of the body of the slides that are not a plain list (tables, diagrams, drawings).
The titles and texts stay text, editable in PowerPoint; only the body of a drawn slide is a picture.

The layouts of the template are never named in this code (only photos of the template were seen here): each one is
recognised by its name when it says what it is, otherwise by its placeholders, and each placeholder by its prompt
text ([Subtitle / Key messages], [Footnote], Date...), otherwise by where it sits. `ia-project-hub check` says which
layouts were chosen. A placeholder left empty is removed from the slide, a missing one is drawn as a text box.
"""

from __future__ import annotations

import copy
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ia_project_hub import branding, portail

TEMPLATE_SUFFIXES = (".potx", ".pptx")
CAROUSEL = re.compile(r"^[a-z0-9-]{1,40}$")
KIT_GREEN = "00915A"  # the green of the kit (tokens.css), the neutral template's titles
WIDE = (12192000, 6858000)  # 16:9, in EMU

FOOTER_TYPES = ("DATE", "FOOTER", "SLIDE_NUMBER")
TITLE_TYPES = ("TITLE", "CENTER_TITLE")

# What a layout is, read in its name (English and French of PowerPoint)
COVER_NAME = re.compile(r"cover|title slide|couverture|page de titre|diapositive de titre", re.I)
AGENDA_NAME = re.compile(r"agenda|sommaire|contents|table des mati", re.I)
CONTENT_NAME = re.compile(r"slide title|title only|titre seul|key message", re.I)
NOT_CONTENT_NAME = re.compile(r"cover|agenda|divider|section|closing|end|fin|blank|vide|couverture|sommaire", re.I)

# What a placeholder is for, read in its prompt text or its name
SUBTITLE_PROMPT = re.compile(r"subtitle|sub-title|key message|sous-titre|message", re.I)
FOOTNOTE_PROMPT = re.compile(r"footnote|source|note de bas", re.I)
DATE_PROMPT = re.compile(r"\bdate\b", re.I)
TEAM_PROMPT = re.compile(r"team|project|équipe|equipe|projet|author|auteur", re.I)

WORDS = {
    "fr": {"agenda": "Sommaire"},
    "en": {"agenda": "Agenda"},
}


def template_file(folder: Optional[Path] = None) -> Optional[Path]:
    """The bank's template dropped in config/branding/: the first .potx, else the first .pptx, by name."""
    base = folder or branding.BRAND_DIR
    if not base.is_dir():
        return None
    for suffix in TEMPLATE_SUFFIXES:
        found = sorted(p for p in base.iterdir() if p.suffix.lower() == suffix and p.is_file() and not p.name.startswith("~$"))
        if found:
            return found[0]
    return None


def plan_of(site: Path, name: str) -> Optional[dict]:
    """The plan of the editable PowerPoint of a carousel (`make strategie-pptx` of ai-driven-delivery: each slide shape
    by shape, in French and English), copied by the survey next to its description, or None. Bruno, 02/12/2026: the
    PowerPoint is put together at download time from it (`from_plan`), never kept as a file in the repository."""
    if not CAROUSEL.match(name):
        return None
    path = site / "presentation" / "diapos" / (name + "-plan.json")
    if not path.is_file():
        return None
    plan = json.loads(path.read_text(encoding="utf-8"))
    return plan if plan.get("version") == PLAN_VERSION else None


def carousel(site: Path, name: str) -> Optional[dict]:
    """The description of a carousel copied in site/presentation/diapos/, or None (unknown, or not described)."""
    if not CAROUSEL.match(name):
        return None
    path = site / "presentation" / "diapos" / (name + ".json")
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------------------------
# The template
# ------------------------------------------------------------------------------------------------------------------
def _as_presentation(data: bytes) -> bytes:
    """A .potx is a .pptx whose main part says « template »: python-pptx opens only the other."""
    source = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename == "[Content_Types].xml":
                content = content.replace(b"presentationml.template.main+xml", b"presentationml.presentation.main+xml")
            target.writestr(item, content)
    return out.getvalue()


def open_template(template: Optional[Path]) -> Any:
    """The template without its own slides (a template often carries examples), or the neutral one."""
    from pptx import Presentation

    if template is None:
        return neutral()
    prs = Presentation(io.BytesIO(_as_presentation(template.read_bytes())))
    ids = prs.slides._sldIdLst
    for slide_id in list(ids):
        prs.part.drop_rel(slide_id.rId)
        ids.remove(slide_id)
    return prs


def neutral() -> Any:
    """The template of python-pptx brought to 16:9, its titles in the green of the kit: no logo, nothing of the bank."""
    from lxml import etree
    from pptx import Presentation
    from pptx.oxml.ns import qn
    from pptx.util import Emu

    prs = Presentation()
    factor = WIDE[0] / prs.slide_width
    prs.slide_width, prs.slide_height = Emu(WIDE[0]), Emu(WIDE[1])
    holders: List[Any] = list(prs.slide_master.placeholders)
    for layout in prs.slide_layouts:
        holders.extend(layout.placeholders)
    for holder in holders:  # only the positions written on a placeholder: the others follow the master's
        if holder._element.spPr.xfrm is not None and holder.left is not None and holder.width is not None:
            holder.left, holder.width = Emu(int(holder.left * factor)), Emu(int(holder.width * factor))
    title_style = prs.slide_master._element.find(qn("p:txStyles")).find(qn("p:titleStyle"))
    level = title_style.find(qn("a:lvl1pPr"))
    level.set("algn", "l")  # a title on the left, at a size that keeps a long one on two lines in its box
    run = level.find(qn("a:defRPr"))
    run.set("b", "1")
    run.set("sz", "3000")
    fill = etree.SubElement(run, qn("a:solidFill"))
    etree.SubElement(fill, qn("a:srgbClr")).set("val", KIT_GREEN)
    run.insert(0, fill)
    return prs


# ------------------------------------------------------------------------------------------------------------------
# Recognising the layouts and their placeholders
# ------------------------------------------------------------------------------------------------------------------
def _kind(holder: Any) -> str:
    return str(holder.placeholder_format.type).split(".")[-1].split(" ")[0]


def _prompt(holder: Any) -> str:
    text = holder.text_frame.text if holder.has_text_frame else ""
    return (text + " " + holder.name).strip()


def _texts(layout: Any) -> List[Any]:
    """The text placeholders of a layout other than its title and its footer (date, footer, number)."""
    return [h for h in layout.placeholders if h.has_text_frame and _kind(h) not in TITLE_TYPES + FOOTER_TYPES + ("PICTURE",)]


def _title(layout: Any) -> Optional[Any]:
    return next((h for h in layout.placeholders if _kind(h) in TITLE_TYPES), None)


def _rows(layout: Any) -> List[Tuple[Any, Any]]:
    """The agenda lines of a layout: two text placeholders side by side (number, section title), top to bottom."""
    texts = sorted(_texts(layout), key=lambda h: (h.top or 0, h.left or 0))
    rows: List[Tuple[Any, Any]] = []
    used: set = set()
    for a in texts:
        if id(a) in used:
            continue
        mate = next((b for b in texts if b is not a and id(b) not in used and abs((b.top or 0) - (a.top or 0)) < (a.height or 1) / 2), None)
        if mate is None:
            continue
        used.update((id(a), id(mate)))
        rows.append(tuple(sorted((a, mate), key=lambda h: h.left or 0)))
    return rows


@dataclass
class Layouts:
    cover: Optional[Any] = None
    agenda: Optional[Any] = None
    content: Any = None
    said: List[str] = field(default_factory=list)


def layouts(prs: Any) -> Layouts:
    """The cover, the agenda and the content layout of the template, by name first, then by their placeholders."""
    found = Layouts()
    every = list(prs.slide_layouts)
    found.cover = next((lay for lay in every if COVER_NAME.search(lay.name)), None) or next(
        (lay for lay in every if any(_kind(h) == "CENTER_TITLE" for h in lay.placeholders)), None
    )
    agendas = [lay for lay in every if lay is not found.cover and len(_rows(lay)) >= 3]
    found.agenda = next((lay for lay in agendas if AGENDA_NAME.search(lay.name)), None) or next(iter(agendas), None)
    taken = {id(found.cover), id(found.agenda)}
    candidates = [lay for lay in every if id(lay) not in taken and _title(lay) is not None]
    named = [lay for lay in candidates if CONTENT_NAME.search(lay.name)]
    plain = [
        lay for lay in candidates if not NOT_CONTENT_NAME.search(lay.name) and not any(_kind(h) == "PICTURE" for h in lay.placeholders)
    ]
    # a title, a key message at most and a footnote: the layout that leaves the most room to the body
    plain.sort(key=lambda lay: (len(_texts(lay)) > 2, -any(_subtitle_of(lay, h) for h in _texts(lay)), len(_texts(lay))))
    found.content = next(iter(named), None) or next(iter(plain), None) or next(iter(candidates), None) or every[-1]
    for role, lay in (("cover", found.cover), ("agenda", found.agenda), ("content", found.content)):
        found.said.append("%s: %s" % (role, lay.name if lay is not None else "none, drawn as a content slide"))
    return found


def _subtitle_of(layout: Any, holder: Any) -> bool:
    if SUBTITLE_PROMPT.search(_prompt(holder)) or _kind(holder) == "SUBTITLE":
        return True
    title = _title(layout)
    return bool(
        title is not None
        and not FOOTNOTE_PROMPT.search(_prompt(holder))
        and (holder.top or 0) < (title.top or 0) + 2.5 * (title.height or 0)
    )


# ------------------------------------------------------------------------------------------------------------------
# Writing the slides
# ------------------------------------------------------------------------------------------------------------------
def _set(holder: Any, text: str) -> None:
    holder.text_frame.text = text


def _drop(shape: Any) -> None:
    element = shape._element
    element.getparent().remove(element)


def _number(slide: Any, layout: Any) -> None:
    """The slide number of the layout, which python-pptx does not bring onto a new slide."""
    holder = next((h for h in layout.placeholders if _kind(h) == "SLIDE_NUMBER"), None)
    if holder is not None:
        slide.shapes._spTree.append(copy.deepcopy(holder._element))


def _box(slide: Any, area: Tuple[int, int, int, int], text: str, size: int, colour: Optional[str] = None) -> Any:
    from pptx.dml.color import RGBColor
    from pptx.util import Pt

    box = slide.shapes.add_textbox(*area)
    frame = box.text_frame
    frame.word_wrap = True
    frame.text = text
    for run in frame.paragraphs[0].runs:
        run.font.size = Pt(size)
        if colour:
            run.font.color.rgb = RGBColor.from_string(colour)
    return box


def _points(slide: Any, area: Tuple[int, int, int, int], points: List[str], numbered: bool) -> None:
    """The points of a list slide, as text with the bullets of the theme (square, its first accent colour)."""
    from lxml import etree
    from pptx.oxml.ns import qn
    from pptx.util import Emu, Pt

    box = slide.shapes.add_textbox(*area)
    frame = box.text_frame
    frame.word_wrap = True
    size = 20 if len(points) <= 4 else 16 if len(points) <= 7 else 14
    for n, point in enumerate(points):
        paragraph = frame.paragraphs[0] if n == 0 else frame.add_paragraph()
        paragraph.text = point
        paragraph.space_after = Pt(size * 0.6)
        for run in paragraph.runs:
            run.font.size = Pt(size)
        props = paragraph._p.get_or_add_pPr()
        props.set("marL", str(Emu(Pt(size * 1.4))))
        props.set("indent", str(-Emu(Pt(size * 1.4))))
        colour = etree.SubElement(props, qn("a:buClr"))
        etree.SubElement(colour, qn("a:schemeClr")).set("val", "accent1")
        if numbered:
            etree.SubElement(props, qn("a:buAutoNum")).set("type", "arabicPeriod")
        else:
            etree.SubElement(props, qn("a:buFont")).set("typeface", "Arial")
            etree.SubElement(props, qn("a:buChar")).set("char", "▪")


def _picture(slide: Any, area: Tuple[int, int, int, int], path: Path, ratio: float) -> None:
    left, top, width, height = area
    w, h = width, int(width / ratio)
    if h > height:
        w, h = int(height * ratio), height
    slide.shapes.add_picture(str(path), left + (width - w) // 2, top, w, h)


def _notes(slide: Any, lines: List[str]) -> None:
    if lines:
        slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def _content(prs: Any, found: Layouts, d: dict, images: Path) -> None:
    layout = found.content
    slide = prs.slides.add_slide(layout)
    width, height = prs.slide_width, prs.slide_height
    title = slide.shapes.title
    title_text = d.get("titre") or d.get("sommaire") or ""
    margin = int(width * 0.04)
    left, right = margin, width - margin
    top = int(height * 0.18)
    if title is not None:
        _set(title, title_text)
        left, right, top = title.left, title.left + title.width, title.top + title.height
    else:
        _box(slide, (left, int(height * 0.05), right - left, int(height * 0.12)), title_text, 28, KIT_GREEN)
    bottom = int(height * 0.86)
    subtitle = footnote = None
    for holder in [h for h in slide.placeholders if h.has_text_frame and _kind(h) not in TITLE_TYPES + FOOTER_TYPES]:
        model = next((h for h in layout.placeholders if h.placeholder_format.idx == holder.placeholder_format.idx), holder)
        if subtitle is None and _subtitle_of(layout, model):
            subtitle = holder
        elif footnote is None and (FOOTNOTE_PROMPT.search(_prompt(model)) or (holder.top or 0) > height * 0.6):
            footnote = holder
        else:
            _drop(holder)
    for holder in [h for h in slide.placeholders if _kind(h) == "PICTURE"]:
        _drop(holder)
    chapo, pied = d.get("chapo") or "", d.get("pied") or ""
    gap = int(height * 0.02)
    if subtitle is not None and chapo:
        _set(subtitle, chapo)
        top = max(top, subtitle.top + subtitle.height)
    elif subtitle is not None:
        _drop(subtitle)
    elif chapo:
        _box(slide, (left, top, right - left, int(height * 0.09)), chapo, 16)
        top += int(height * 0.09)
    if footnote is not None and pied:
        _set(footnote, pied)
        bottom = min(bottom, footnote.top)
    elif footnote is not None:
        bottom = min(bottom, footnote.top)
        _drop(footnote)
    elif pied:
        _box(slide, (left, bottom - int(height * 0.06), right - left, int(height * 0.06)), pied, 11)
        bottom -= int(height * 0.06)
    area = (left, top + gap, right - left, max(bottom - top - 2 * gap, int(height * 0.2)))
    if d.get("points"):
        _points(slide, area, d["points"], bool(d.get("numerote")))
    elif d.get("image") and (images / d["image"]).is_file():
        _picture(slide, area, images / d["image"], float(d.get("ratio") or 2))
    _number(slide, layout)
    _notes(slide, d.get("notes") or [])


def _cover(prs: Any, found: Layouts, d: dict, day: str) -> None:
    """The cover: title, then by their prompt the date, the team or project, a subtitle; the rest (a confidentiality
    level among them: never written by the hub) is removed. What found no place goes to the speaker notes."""
    layout: Any = found.cover
    slide = prs.slides.add_slide(layout)
    if slide.shapes.title is not None:
        _set(slide.shapes.title, d.get("titre") or "")
    left = {"sous": d.get("sous") or "", "sur": d.get("sur") or d.get("pied") or ""}
    for holder in list(slide.placeholders):
        if _kind(holder) in TITLE_TYPES + FOOTER_TYPES:
            continue
        model = next((h for h in layout.placeholders if h.placeholder_format.idx == holder.placeholder_format.idx), holder)
        prompt = _prompt(model)
        if holder.has_text_frame and DATE_PROMPT.search(prompt):
            _set(holder, day)
        elif holder.has_text_frame and TEAM_PROMPT.search(prompt) and left["sur"]:
            _set(holder, left.pop("sur"))
        elif holder.has_text_frame and _kind(model) == "SUBTITLE" and left.get("sous"):
            _set(holder, left.pop("sous"))
        else:
            _drop(holder)
    _notes(slide, [text for text in left.values() if text] + (d.get("notes") or []))


def _agenda(prs: Any, found: Layouts, entries: List[str], lang: str) -> None:
    """The agenda: one line per slide after the cover, on as many agenda slides as its lines require."""
    word = WORDS[lang]["agenda"]
    if found.agenda is None:
        _content(prs, found, {"titre": word, "points": entries, "numerote": True}, Path("."))
        return
    rows = _rows(found.agenda)
    for start in range(0, len(entries), len(rows)):
        slide = prs.slides.add_slide(found.agenda)
        if slide.shapes.title is not None:
            _set(slide.shapes.title, word)
        mine = entries[start : start + len(rows)]
        by_idx = {h.placeholder_format.idx: h for h in slide.placeholders}
        filled = set()
        for n, (number, name) in enumerate(rows):
            if n < len(mine):
                for holder, text in ((number, str(start + n + 1)), (name, mine[n])):
                    target = by_idx.get(holder.placeholder_format.idx)
                    if target is not None:
                        _set(target, text)
                        filled.add(holder.placeholder_format.idx)
        for holder in list(slide.placeholders):
            if _kind(holder) not in TITLE_TYPES + FOOTER_TYPES and holder.placeholder_format.idx not in filled:
                _drop(holder)
        _number(slide, found.agenda)


def build(description: dict, lang: str, images: Path, template: Optional[Path] = None, when: Optional[datetime] = None) -> bytes:
    """The .pptx of a carousel in a language (fr or en), with the template (None: the neutral one)."""
    prs = open_template(template)
    found = layouts(prs)
    slides = description[lang]["diapos"]
    day = portail.day(when or datetime.now(), lang == "en")
    rest = slides
    if slides and slides[0].get("couverture"):
        if found.cover is not None:
            _cover(prs, found, slides[0], day)
        else:
            _content(prs, found, {**slides[0], "chapo": slides[0].get("sous")}, images)
        rest = slides[1:]
    entries = [d.get("sommaire") or d.get("titre") or "" for d in rest]
    if len(entries) > 2:
        _agenda(prs, found, entries, lang)
    for d in rest:
        _content(prs, found, d, images)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def file_name(description: dict, lang: str, name: str) -> str:
    """The name of the downloaded file: the title of the carousel, without what a file name cannot hold."""
    title = re.sub(r'[\\/:*?"<>|]+', " ", description.get(lang, {}).get("titre") or name).strip()
    return (title or name) + ".pptx"


def said(folder: Optional[Path] = None) -> Tuple[bool, str]:
    """For `ia-project-hub check`: the template found and the layouts chosen in it."""
    template = template_file(folder)
    try:
        prs = open_template(template)
    except Exception as exc:  # noqa: BLE001 - any broken template is said, never raised
        return False, "%s cannot be opened: %s" % (template.name if template else "neutral template", type(exc).__name__)
    chosen = "; ".join(layouts(prs).said)
    if template is None:
        return True, "no .potx nor .pptx in config/branding/: neutral template (%s)" % chosen
    return True, "%s (%s)" % (template.name, chosen)


# ------------------------------------------------------------------------------------------------------------------
# The editable PowerPoint drawn from a plan: native shapes, the pictograms in SVG
# ------------------------------------------------------------------------------------------------------------------
PLAN_VERSION = 1
SVG_EXT = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
SVG_NS = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
SHAPES = {
    "rrect": "ROUNDED_RECTANGLE",
    "oval": "OVAL",
    "round2same": "ROUND_2_SAME_RECTANGLE",
    "diamond": "DIAMOND",
    "triangle": "ISOSCELES_TRIANGLE",
}


def _rgb(colour: str) -> Any:
    from pptx.dml.color import RGBColor

    return RGBColor.from_string(colour.lstrip("#").upper())


def _unstyled(shape: Any) -> None:
    """Without the style of the theme (shadow, colours of its own): only the colours of the plan count."""
    from pptx.oxml.ns import qn

    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)


def _write(frame: Any, text: dict) -> None:
    """A text of the plan in a text frame: anchor, margins, paragraphs and their runs, in the fonts of the theme."""
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    margin = Inches(text.get("m", 0.0))
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = margin
    frame.word_wrap = text.get("wrap", True)
    frame.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[text.get("ancre", "t")]
    for i, para in enumerate(text.get("p", [])):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[para.get("al", "l")]
        if para.get("il"):
            p.line_spacing = para["il"]
        for run in para.get("r", []):
            r = p.add_run()
            r.text = run["t"]
            font = r.font
            font.size = Pt(run["s"])
            font.bold = bool(run.get("b"))
            font.italic = bool(run.get("i"))
            font.color.rgb = _rgb(run["c"])
            font.name = "+mj-lt" if run.get("mj") else "+mn-lt"
            if run.get("maj"):
                r._r.get_or_add_rPr().set("spc", "120")


def _line(line: Any, colour: str, width: float, dashed: bool) -> None:
    from pptx.enum.dml import MSO_LINE_DASH_STYLE
    from pptx.util import Pt

    line.color.rgb = _rgb(colour)
    line.width = Pt(width)
    if dashed:
        line.dash_style = MSO_LINE_DASH_STYLE.DASH


def _svg(trace: str, colour: str) -> bytes:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="-24 -24 48 48" fill="none" '
        'stroke="%s" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">%s</svg>' % (colour, trace)
    ).encode("utf-8")


def _fallback() -> bytes:
    """The picture PowerPoint keeps next to an SVG for the readers that cannot draw one: transparent."""
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGBA", (96, 96), (0, 0, 0, 0)).save(out, "PNG")
    return out.getvalue()


def _pictogram(slide: Any, shape: dict, traces: Dict[str, str], parts: Dict[Tuple[str, str], Any], fallback: bytes) -> None:
    """A pictogram of the carousel as an SVG picture (« Convert to Shape » makes it editable too)."""
    from lxml import etree
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.opc.package import Part
    from pptx.oxml.ns import qn
    from pptx.util import Inches

    key = (shape["nom"], shape["c"])
    package = slide.part.package
    if key not in parts:
        partname = package.next_image_partname("svg")
        parts[key] = Part(partname, "image/svg+xml", package, _svg(traces[shape["nom"]], shape["c"]))
    side = Inches(shape["w"])
    picture = slide.shapes.add_picture(io.BytesIO(fallback), Inches(shape["x"]), Inches(shape["y"]), side, side)
    rid = slide.part.relate_to(parts[key], RT.IMAGE)
    blip = picture._element.find(".//" + qn("a:blip"))
    extensions = etree.SubElement(blip, qn("a:extLst"))
    extension = etree.SubElement(extensions, qn("a:ext"))
    extension.set("uri", SVG_EXT)
    svg = etree.SubElement(extension, "{%s}svgBlip" % SVG_NS, nsmap={"asvg": SVG_NS})
    svg.set(qn("r:embed"), rid)


def _draw(slide: Any, shape: dict, traces: Dict[str, str], parts: Dict[Tuple[str, str], Any], fallback: bytes) -> None:
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import MSO_AUTO_SIZE
    from pptx.oxml.ns import qn
    from pptx.util import Inches

    kind = shape["k"]
    if kind == "forme":
        box = (Inches(shape["x"]), Inches(shape["y"]), Inches(shape["w"]), Inches(shape["h"]))
        drawn = slide.shapes.add_shape(getattr(MSO_SHAPE, SHAPES[shape["f"]]), *box)
        _unstyled(drawn)
        for i, value in enumerate(shape.get("adj", [])):
            drawn.adjustments[i] = value
        if shape.get("fond"):
            drawn.fill.solid()
            drawn.fill.fore_color.rgb = _rgb(shape["fond"])
        else:
            drawn.fill.background()
        if shape.get("trait"):
            _line(drawn.line, shape["trait"], shape.get("ep", 1.0), bool(shape.get("tir")))
        else:
            drawn.line.fill.background()
        _write(drawn.text_frame, shape.get("txt", {}))
    elif kind == "texte":
        box = (Inches(shape["x"]), Inches(shape["y"]), Inches(shape["w"]), Inches(shape["h"]))
        frame = slide.shapes.add_textbox(*box).text_frame
        frame.auto_size = MSO_AUTO_SIZE.NONE
        _write(frame, shape.get("txt", {}))
    elif kind == "trait":
        ends = (Inches(shape["x1"]), Inches(shape["y1"]), Inches(shape["x2"]), Inches(shape["y2"]))
        connector = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *ends)
        _unstyled(connector)
        _line(connector.line, shape["c"], shape.get("ep", 2.0), bool(shape.get("tir")))
        if shape.get("pointe"):
            ln = connector.line._get_or_add_ln()
            ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    elif kind == "libre":
        points = shape["pts"]
        builder = slide.shapes.build_freeform(Inches(points[0][0]), Inches(points[0][1]))
        builder.add_line_segments([(Inches(x), Inches(y)) for x, y in points[1:]], close=True)
        drawn = builder.convert_to_shape()
        _unstyled(drawn)
        drawn.fill.background()
        _line(drawn.line, shape["c"], shape.get("ep", 1.0), False)
    elif kind == "picto":
        _pictogram(slide, shape, traces, parts, fallback)


def from_plan(plan: dict, lang: str) -> bytes:
    """The editable PowerPoint of a carousel, drawn from its plan: white slides of the layout « Title Only » with the
    fonts of the theme, so that pasted in the template of the bank with « Use Destination Theme » they take its fonts.
    Nothing of the bank in it."""
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    width, height = plan["taille"]
    prs.slide_width, prs.slide_height = Inches(width), Inches(height)
    parts: Dict[Tuple[str, str], Any] = {}
    fallback = _fallback()
    for page in plan[lang if lang in ("fr", "en") else "en"]:
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        title = slide.shapes.title
        head = page["titre"]
        title.left, title.top, title.width, title.height = (Inches(head[k]) for k in ("x", "y", "w", "h"))
        title.text_frame.clear()
        _write(title.text_frame, head["txt"])
        for shape in page["formes"]:
            _draw(slide, shape, plan["pictos"], parts, fallback)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
