"""AI at the bank: a page of the CTO Office Portal, a door of the advent calendar (18 December 2026).

The AI tools people may use, the golden rules, and our applications that already use AI. The page starts empty: no tool
and no rule of the bank is ever written here nor seeded; the tech admin types them on their screen (/admin/ia), in
French and in English, orders them and removes them (the row stays, shown to nobody).

    shown         whether the page shows that day
    tools, rules  what is on the page, in order; tools of a need only, when one is picked
    applications  the applications of the portal that use AI: those whose monitoring says their model is on, and those
                  the tech admin wrote a line about (that line instead of their sentence)
    save_tool, save_rule, save_app, remove, move   the screen of the tech admin
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, List, Mapping, Optional, Sequence, Type, Union

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import avent, langue
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AiNote, AiTool

DAY = 18  # its door: Friday 18 December 2026
PATH = "/portal/ia"
# What people look for (French; the English in langue.EN_TEXTES)
NEEDS = {
    "ecrire": "Écrire",
    "resumer": "Résumer",
    "traduire": "Traduire",
    "chercher": "Chercher",
    "coder": "Coder",
    "analyser": "Analyser des données",
}
# The fields said in both languages, with their name on the screen; purpose is the only one required
FIELDS = {
    "purpose": "À quoi il sert",
    "audience": "Pour qui",
    "example": "Un exemple",
    "access": "Comment l'obtenir",
    "allowed": "Ce qu'on peut y mettre",
    "forbidden": "Ce qu'on n'y met jamais",
}
NAME_MAX, LINK_MAX, TEXT_MAX = 120, 500, 1000
RULE, APP = "regle", "appli"
Row = Union[AiTool, AiNote]


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def text(row: Row, field: str, lang: str) -> str:
    return str(getattr(row, field + "_en") if lang == langue.EN else getattr(row, field))


def needs_of(row: AiTool) -> List[str]:
    return [code for code in row.needs.split(",") if code in NEEDS]


def tools(db: Session, need: str = "") -> List[AiTool]:
    found = db.scalars(select(AiTool).where(AiTool.removed_at.is_(None)).order_by(AiTool.position, AiTool.id))
    return [x for x in found if not need or need in needs_of(x)]


def _notes(db: Session, kind: str) -> List[AiNote]:
    query = select(AiNote).where(AiNote.kind == kind, AiNote.removed_at.is_(None))
    return list(db.scalars(query.order_by(AiNote.position, AiNote.id)))


def rules(db: Session) -> List[AiNote]:
    return _notes(db, RULE)


def app_notes(db: Session) -> Dict[str, AiNote]:
    return {x.project: x for x in _notes(db, APP)}


@dataclass(frozen=True)
class Using:
    app: Mapping[str, object]  # of vitrine.shown
    said: str


def applications(db: Session, apps: Sequence[Mapping[str, object]], models_on: Mapping[str, bool], lang: str) -> List[Using]:
    notes = app_notes(db)
    out = []
    for app in apps:
        note = notes.get(str(app["cle"]))
        if note is not None:
            out.append(Using(app, text(note, "text", lang)))
        elif models_on.get(str(app["cle"])):
            out.append(Using(app, str(app.get("phrase") or "")))
    return out


# The screen of the tech admin ----------------------------------------------------------------------------------------


def _lines(value: str, limit: int) -> str:
    cleaned = "\n".join(line for line in (" ".join(x.split()) for x in value.splitlines()) if line)
    if len(cleaned) > limit:
        raise AdminError("Un texte tient en %d caractères au plus.", limit)
    return cleaned


def _both(form: Mapping[str, str], field: str, required: bool) -> Dict[str, str]:
    french, english = _lines(form.get(field, ""), TEXT_MAX), _lines(form.get(field + "_en", ""), TEXT_MAX)
    if bool(french) != bool(english) or (required and not french):
        raise AdminError("Donnez le français et l'anglais de chaque texte.")
    return {field: french, field + "_en": english}


def _link(value: str) -> str:
    link = value.strip()
    if link and (not link.startswith(("http://", "https://")) or len(link) > LINK_MAX or any(c.isspace() for c in link)):
        raise AdminError("Une adresse commence par http:// ou https://.")
    return link


def _row(db: Session, model: Type[Any], number: Optional[int]) -> Any:
    found = db.get(model, number) if number is not None else None
    if found is None or found.removed_at is not None:
        raise AdminError("Cette ligne n'existe plus.")
    return found


def _last(rows: Sequence[Row]) -> int:
    return max((x.position for x in rows), default=0) + 1


def save_tool(db: Session, form: Mapping[str, str], needs: Sequence[str], number: Optional[int], by: User, now: datetime) -> AiTool:
    """A tool added (number None) or changed. Refused: no name, no purpose, one language only, an address that is none."""
    name = " ".join(form.get("name", "").split())
    if not name or len(name) > NAME_MAX:
        raise AdminError("Donnez le nom de l'outil (%d caractères au plus).", NAME_MAX)
    values: Dict[str, str] = {"name": name, "link": _link(form.get("link", "")), "needs": ",".join(n for n in NEEDS if n in needs)}
    for field in FIELDS:
        values.update(_both(form, field, field == "purpose"))
    found = _row(db, AiTool, number) if number is not None else AiTool(position=_last(tools(db)))
    return _kept(db, found, values, by, now)


def save_rule(db: Session, form: Mapping[str, str], number: Optional[int], by: User, now: datetime) -> AiNote:
    values = {**_both(form, "text", True), "link": _link(form.get("link", ""))}
    found = _row(db, AiNote, number) if number is not None else AiNote(kind=RULE, project="", position=_last(rules(db)))
    if found.kind != RULE:
        raise AdminError("Cette ligne n'existe plus.")
    return _kept(db, found, values, by, now)


def save_app(db: Session, form: Mapping[str, str], known: Sequence[str], by: User, now: datetime) -> AiNote:
    """The line of an application: one per application, written again replaces it."""
    project = form.get("project", "")
    if project not in known:
        raise AdminError("Application inconnue : %s", project[:60])
    values = {**_both(form, "text", True), "link": ""}
    notes = app_notes(db)
    return _kept(db, notes.get(project) or AiNote(kind=APP, project=project, position=_last(list(notes.values()))), values, by, now)


def _kept(db: Session, row: Any, values: Mapping[str, str], by: User, now: datetime) -> Any:
    for column, value in values.items():
        setattr(row, column, value)
    row.changed_by, row.changed_at = by.name or by.login, now
    db.add(row)
    db.flush()
    return row


def remove(db: Session, tool: bool, number: int, by: User, now: datetime) -> None:
    found = _row(db, AiTool if tool else AiNote, number)
    found.removed_at, found.changed_by, found.changed_at = now, by.name or by.login, now


def move(db: Session, tool: bool, number: int, up: bool) -> None:
    """One place up or down among the tools, or among the rules; nothing at the end of the list."""
    found = _row(db, AiTool if tool else AiNote, number)
    rows: List[Any] = list(tools(db)) if tool else _notes(db, found.kind)
    at = rows.index(found)
    to = at - 1 if up else at + 1
    if 0 <= to < len(rows):
        rows[at], rows[to] = rows[to], rows[at]
    for position, row in enumerate(rows, 1):
        row.position = position
