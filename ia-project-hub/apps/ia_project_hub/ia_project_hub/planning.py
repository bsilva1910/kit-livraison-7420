"""The Planning of the tech admin (Tech admin > Planning, Bruno 26/10/2026: « une vue planning des projets avec les
dates, l'état, les dernières livraisons sur GitHub pour transfert côté BNP et éventuellement des statuts que je pourrais
mettre à jour. J'ai beaucoup de sujets en parallèle et il devient difficile de ne pas en oublier »).

Two sources, side by side:

    surveyed    site/planning.json, written by tools/build.py in the language of its folder and never served: for each
                project its start, its workshops (with or without a transcript) and, for each repository, its
                deliveries (number, day, kind, title) and the commits not pushed to GitHub yet
    by hand     the database (migration 0013): the follow-up of each project (state, next step, due date, next
                workshop), the deliveries handed over to the bank (the public GitHub repository the workstation of the
                bank downloads from, caravelio/tools/depot-public.py) and the journal: the notes of the tech admin and
                every change, who and when. Nothing is ever deleted.

A repository whose handover was never noted counts nothing to hand over: every delivery of the past would be.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import site as site_files
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import BankTransfer, ProjectFollow, ProjectNote

FILE = "planning.json"
# The states the tech admin sets, in French (the English is in langue.EN_TEXTES), and the tone of their badge
STATES = {
    "en-cours": "En cours",
    "attente-metier": "En attente du métier",
    "attente-banque": "En attente de la banque",
    "bloque": "Bloqué",
    "pause": "En pause",
    "termine": "Terminé",
}
TONES = {
    "": "neutral",
    "en-cours": "info",
    "attente-metier": "warning",
    "attente-banque": "warning",
    "bloque": "danger",
    "pause": "neutral",
    "termine": "success",
}
WAITING = ("attente-metier", "attente-banque", "bloque")
NOT_SET = "Non renseigné"
SOON_DAYS = 14  # a due date closer than this is shown in the tiles
MAX_STEP = 500
MAX_NOTE = 2000
FIELDS = ("state", "next_step", "due_on", "next_workshop")
T = Callable[[str], str]
DAY = Callable[[Optional[date]], str]


@dataclass(frozen=True)
class Delivery:
    number: int
    day: Optional[date]
    kind: str  # metier | technique
    title: str


@dataclass
class Repository:
    depot: str
    name: str
    role: str
    deliveries: List[Delivery]
    unpushed: int = 0
    handed: Optional[BankTransfer] = None  # the latest delivery noted as handed over to the bank

    @property
    def last(self) -> Optional[Delivery]:
        return self.deliveries[-1] if self.deliveries else None

    @property
    def pending(self) -> List[Delivery]:
        """The deliveries after the last one handed over; none while no handover was noted."""
        if self.handed is None:
            return []
        return [d for d in self.deliveries if d.number > self.handed.delivery]


@dataclass(frozen=True)
class Workshop:
    day: Optional[date]
    number: str
    title: str
    transcript: bool


@dataclass
class Row:
    key: str
    name: str
    status: str  # statuts.STATUTS, as this server knows it
    start: Optional[date]
    workshops: List[Workshop]
    repositories: List[Repository]
    follow: Optional[ProjectFollow] = None
    last_note: Optional[ProjectNote] = None

    @property
    def state(self) -> str:
        return self.follow.state if self.follow is not None else ""

    @property
    def last_workshop(self) -> Optional[Workshop]:
        dated = [w for w in self.workshops if w.day is not None]
        return max(dated, key=lambda w: w.day) if dated else None  # type: ignore[arg-type,return-value]

    @property
    def last_delivery(self) -> Optional[Delivery]:
        dated = [r.last for r in self.repositories if r.last is not None and r.last.day is not None]
        return max(dated, key=lambda d: d.day) if dated else None  # type: ignore[arg-type,return-value]

    @property
    def pending(self) -> int:
        return sum(len(r.pending) for r in self.repositories)

    def due_in(self, today: date) -> Optional[int]:
        if self.follow is None or self.follow.due_on is None:
            return None
        return (self.follow.due_on - today).days


def iso(value: object) -> Optional[date]:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def surveyed(folder: Path) -> Dict[str, object]:
    return dict(site_files.decoded(folder / FILE, {"releve_le": "", "projets": {}}))


def handed(db: Session) -> Dict[str, BankTransfer]:
    """The latest delivery of each repository handed over to the bank (the highest number noted)."""
    found: Dict[str, BankTransfer] = {}
    for x in db.scalars(select(BankTransfer).order_by(BankTransfer.delivery, BankTransfer.id)):
        found[x.depot] = x
    return found


def rows(db: Session, survey: Mapping[str, object], names: Mapping[str, str], statuses: Mapping[str, str]) -> List[Row]:
    """A row per project, in the order of the portal."""
    projects = dict(survey.get("projets", {}))  # type: ignore[call-overload]
    follows = {f.project: f for f in db.scalars(select(ProjectFollow))}
    notes: Dict[str, ProjectNote] = {}
    for n in db.scalars(select(ProjectNote).where(ProjectNote.kind == "note").order_by(ProjectNote.at, ProjectNote.id)):
        notes[n.project] = n
    transfers = handed(db)
    out = []
    for key, name in names.items():
        found = projects.get(key) or {}
        repositories = [
            Repository(
                str(r["depot"]),
                str(r["nom"]),
                str(r["role"]),
                [Delivery(int(n), iso(d), str(k), str(title)) for n, d, k, title in r.get("livraisons", [])],
                int(r.get("a_pousser") or 0),
                transfers.get(str(r["depot"])),
            )
            for r in found.get("depots", [])
            if r.get("livraisons")
        ]
        out.append(
            Row(
                key,
                name,
                statuses.get(key, str(found.get("statut", ""))),
                iso(found.get("debut")) or iso(found.get("creation")),
                [
                    Workshop(iso(w.get("date")), str(w.get("numero") or ""), str(w.get("titre") or ""), bool(w.get("transcript")))
                    for w in found.get("ateliers", [])
                ],
                repositories,
                follows.get(key),
                notes.get(key),
            )
        )
    return out


def tiles(found: Sequence[Row], today: date) -> Dict[str, int]:
    due = [r for r in found if r.state != "termine" and (r.due_in(today) is not None) and r.due_in(today) <= SOON_DAYS]  # type: ignore[operator]
    return {
        "projects": len(found),
        "pending": sum(r.pending for r in found),
        "pending_depots": sum(1 for r in found for x in r.repositories if x.pending),
        "due": len(due),
        "waiting": sum(1 for r in found if r.state in WAITING),
    }


# The chart: a line per project on a common time axis, from the first start to a month after today (or the furthest
# date set by hand). Every position is a percentage of the width.
@dataclass
class Mark:
    left: float
    title: str
    kind: str = ""
    count: int = 1


@dataclass
class Line:
    key: str
    name: str
    state: str
    bar: Optional[Tuple[float, float]] = None  # left, width
    workshops: List[Mark] = field(default_factory=list)
    deliveries: List[Mark] = field(default_factory=list)
    due: Optional[Mark] = None
    next_workshop: Optional[Mark] = None


@dataclass
class Chart:
    months: List[Mark]
    today: float
    lines: List[Line]


def chart(
    found: Sequence[Row], today: date, day: DAY, t: T, tn: Callable[[str, int], str], month_name: Callable[[date, bool], str]
) -> Chart:
    """month_name(first day of a month, first of the axis): its label."""
    dates = [
        d
        for r in found
        for d in [r.start] + [w.day for w in r.workshops] + [x.day for repo in r.repositories for x in repo.deliveries]
        if d is not None
    ]
    hand = [d for r in found if r.follow is not None for d in (r.follow.due_on, r.follow.next_workshop) if d is not None]
    first = min(dates + [today]).replace(day=1)
    last = max(hand + [today + timedelta(days=30)])
    end = (last.replace(day=1) + timedelta(days=32)).replace(day=1)
    span = float((end - first).days)

    def at(d: date) -> float:
        return round(100.0 * (d - first).days / span, 2)

    months: List[Mark] = []
    cursor = first
    while cursor < end:
        months.append(Mark(at(cursor), month_name(cursor, not months)))
        cursor = (cursor + timedelta(days=32)).replace(day=1)
    lines = []
    for r in found:
        line = Line(r.key, r.name, r.state)
        if r.start is not None:
            stop = today
            if r.state == "termine":
                ends = [
                    d
                    for d in [r.last_delivery.day if r.last_delivery else None, r.last_workshop.day if r.last_workshop else None]
                    if d is not None
                ]
                stop = max(ends + [r.start])
            line.bar = (at(r.start), max(0.4, at(stop) - at(r.start)))
        for w in r.workshops:
            if w.day is not None:
                label = (t("Atelier %s") % w.number) if w.number else t("Atelier")
                line.workshops.append(Mark(at(w.day), "%s, %s%s" % (label, day(w.day), (" : " + w.title) if w.title else "")))
        by_day: Dict[date, List[Tuple[Repository, Delivery]]] = {}
        for repo in r.repositories:
            for x in repo.deliveries:
                if x.day is not None:
                    by_day.setdefault(x.day, []).append((repo, x))
        for d, found_here in sorted(by_day.items()):
            kinds = {x.kind for _, x in found_here}
            line.deliveries.append(
                Mark(
                    at(d),
                    "%s : %s" % (day(d), tn("%d livraison(s)", len(found_here)))
                    + " (%s)" % (", ".join(sorted({repo.name for repo, _ in found_here}))),
                    "metier" if "metier" in kinds else "technique",
                    len(found_here),
                )
            )
        if r.follow is not None and r.follow.due_on is not None:
            line.due = Mark(at(r.follow.due_on), t("Échéance : %s") % day(r.follow.due_on))
        if r.follow is not None and r.follow.next_workshop is not None:
            line.next_workshop = Mark(at(r.follow.next_workshop), t("Prochain atelier : %s") % day(r.follow.next_workshop))
        lines.append(line)
    return Chart(months, at(today), lines)


def parse_day(value: str, refused: str) -> Optional[date]:
    """An ISO day as an input type="date" sends it, "" for none; refused: the message, % the value."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise AdminError(refused, value[:20]) from None


def known(project: str, names: Mapping[str, str]) -> None:
    if project not in names:
        raise AdminError("Projet inconnu : %s", project[:40])


def save(
    db: Session,
    project: str,
    names: Mapping[str, str],
    state: str,
    next_step: str,
    due_on: str,
    next_workshop: str,
    by: User,
    now: datetime,
) -> bool:
    """The follow-up of a project as typed; what changed goes to its journal. False when nothing changed."""
    known(project, names)
    if state and state not in STATES:
        raise AdminError("État inconnu : %s", state[:20])
    next_step = " ".join((next_step or "").split())
    if len(next_step) > MAX_STEP:
        raise AdminError("La prochaine étape tient en %d caractères au plus.", MAX_STEP)
    after = {
        "state": state,
        "next_step": next_step,
        "due_on": parse_day(due_on, "Échéance illisible : %s"),
        "next_workshop": parse_day(next_workshop, "Date du prochain atelier illisible : %s"),
    }
    row = db.get(ProjectFollow, project)
    before = {f: getattr(row, f) if row is not None else ("" if f in ("state", "next_step") else None) for f in FIELDS}
    changed = {f: [_plain(before[f]), _plain(after[f])] for f in FIELDS if before[f] != after[f]}
    if not changed:
        return False
    if row is None:
        row = ProjectFollow(project=project)
        db.add(row)
    for f in FIELDS:
        setattr(row, f, after[f])
    row.changed_by, row.changed_at = by.name, now
    db.add(ProjectNote(project=project, kind="suivi", text=json.dumps(changed, ensure_ascii=False), by=by.name, at=now))
    return True


def _plain(value: object) -> str:
    return value.isoformat() if isinstance(value, date) else str(value or "")


def note(db: Session, project: str, names: Mapping[str, str], text: str, by: User, now: datetime) -> None:
    known(project, names)
    text = (text or "").strip()
    if not text:
        raise AdminError("La note est vide.")
    if len(text) > MAX_NOTE:
        raise AdminError("Une note tient en %d caractères au plus.", MAX_NOTE)
    db.add(ProjectNote(project=project, kind="note", text=text, by=by.name, at=now))


def hand_over(
    db: Session,
    project: str,
    names: Mapping[str, str],
    survey: Mapping[str, object],
    depot: str,
    delivery: str,
    day: str,
    by: User,
    now: datetime,
) -> BankTransfer:
    """A delivery of a repository of the project noted as handed over to the bank."""
    known(project, names)
    found = next(
        (
            r
            for r in dict(dict(survey.get("projets", {})).get(project) or {}).get("depots", [])  # type: ignore[call-overload]
            if r.get("depot") == depot
        ),
        None,
    )
    if found is None:
        raise AdminError("Ce dépôt n'est pas un dépôt du projet : %s", depot[:60])
    numbers = {int(x[0]) for x in found.get("livraisons", [])}
    if not delivery.strip().isdigit() or int(delivery) not in numbers:
        raise AdminError("Livraison inconnue pour %s : %s", str(found.get("nom", depot)), delivery[:10])
    when = parse_day(day, "Date du transfert illisible : %s") or now.date()
    if when > now.date():
        raise AdminError("Un transfert ne se note pas dans le futur.")
    done = BankTransfer(project=project, depot=depot, delivery=int(delivery), day=when, by=by.name, at=now)
    db.add(done)
    db.add(
        ProjectNote(
            project=project,
            kind="transfert",
            by=by.name,
            at=now,
            text=json.dumps(
                {"depot": depot, "nom": str(found.get("nom", depot)), "livraison": int(delivery), "jour": when.isoformat()},
                ensure_ascii=False,
            ),
        )
    )
    return done


def journal(db: Session, project: str, limit: int = 100) -> List[ProjectNote]:
    return list(
        db.scalars(
            select(ProjectNote).where(ProjectNote.project == project).order_by(ProjectNote.at.desc(), ProjectNote.id.desc()).limit(limit)
        )
    )


def transfers(db: Session, project: str) -> List[BankTransfer]:
    return list(
        db.scalars(select(BankTransfer).where(BankTransfer.project == project).order_by(BankTransfer.at.desc(), BankTransfer.id.desc()))
    )


LABELS = {"state": "État", "next_step": "Prochaine étape", "due_on": "Échéance", "next_workshop": "Prochain atelier"}


def said(entry: ProjectNote, t: T, day: DAY) -> str:
    """What a line of the journal says, in the language of the page: a note as typed, a change field by field."""
    if entry.kind == "note":
        return entry.text
    data = json.loads(entry.text or "{}")
    if entry.kind == "transfert":
        return t("Livraison %d de %s transférée à la banque le %s") % (int(data["livraison"]), data["nom"], day(iso(data["jour"])))

    def shown(f: str, value: str) -> str:
        if not value:
            return t("vide")
        if f == "state":
            return t(STATES.get(value, value))
        if f in ("due_on", "next_workshop"):
            return day(iso(value))
        return value

    return t(" ; ").join(t("%s : %s → %s") % (t(LABELS[f]), shown(f, old), shown(f, new)) for f, (old, new) in data.items() if f in LABELS)
