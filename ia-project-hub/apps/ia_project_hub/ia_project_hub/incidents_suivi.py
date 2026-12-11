"""The follow-up of the incidents (07/12/2026). Bruno: « il faut avoir une gestion pour la création d'incidents pour avoir
un suivi propre. In fine ils devront aller dans ServiceNow », « on doit aussi pouvoir dire finalement ce n'était pas un
incident », « les PO doivent les voir mais c'est les tech admins de la plateforme qui gèrent ».

What the tech admin does with an incident (open one, validate or dismiss a proposal, reclassify, assign, move, resolve,
call it « pas un incident », write a work note) and what closes by itself. Every change leaves an IncidentNote; nothing is
ever deleted. The states, categories and codes are in incidents.py, which keeps the watchdog. Design:
docs/superpowers/specs/2026-12-07-gestion-incidents-design.md.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Dict, List, Mapping, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import incidents, vitrine
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Incident, IncidentNote, WeatherSample

CLOSE_AFTER = timedelta(days=7)  # resolved for that long: closed, as ServiceNow does
NOTE_MAX = 4000
SEEN_BY = ("veilleur", "passerelle")  # the end of what they saw is theirs: they keep it up to date (final review)
TITLE_MAX = 200
BY_HUB = "IA Hub"
# The moves of the tech admin (resolve and « pas un incident » are gestures of their own)
MOVES = {
    ("nouveau", "en_cours"),
    ("en_cours", "en_attente"),
    ("en_attente", "en_cours"),
    ("resolu", "en_cours"),  # reopened
}


def _by(user: User) -> str:
    return user.name or user.login


def _note(db: Session, row: Incident, kind: str, text: str, by: str, now: datetime) -> IncidentNote:
    note = IncidentNote(incident_id=row.id, at=now, by=by, kind=kind, text=text)
    db.add(note)
    return note


def _one(db: Session, number: int) -> Incident:
    row = db.get(Incident, number)
    if row is None:
        raise AdminError("Incident inconnu.")
    return row


def _living(db: Session, number: int) -> Incident:
    row = _one(db, number)
    if row.state == "clos":
        raise AdminError("Cet incident est clos : il ne change plus.")
    return row


def _level(value: int) -> int:
    if value not in (1, 2, 3):
        raise AdminError("Impact et urgence vont de 1 (haut) à 3 (bas).")
    return value


def _category(value: str) -> str:
    if value not in incidents.CATEGORIES:
        raise AdminError("Catégorie inconnue.")
    return value


def open_incident(
    db: Session,
    *,
    key: str,
    project: str,
    env: str,
    category: str,
    impact: int,
    urgency: int,
    title: str,
    detail: str,
    starts: str,
    user: User,
    now: datetime,
) -> Incident:
    """Opened by the tech admin, assigned to them; starts: when the trouble began (« 2026-12-07T09:30 »), now when empty."""
    title = " ".join(title.split())[:TITLE_MAX]
    if not title or not key:
        raise AdminError("Donnez un titre et l'application.")
    began = now
    if starts.strip():
        try:
            began = datetime.strptime(starts.strip(), "%Y-%m-%dT%H:%M")
        except ValueError:
            raise AdminError("Date du début illisible.") from None
        if began > now:
            raise AdminError("Le début ne peut pas être dans le futur.")
    impact, urgency = _level(impact), _level(urgency)
    row = Incident(
        key=key[:120],
        name=title,
        env=env[:10],
        kind="hub" if key == "hub" else "appli",
        cause="",
        detail=detail.strip()[: incidents.MAX_TEXT],
        started_at=began,
        seen_at=now,
        actions="[]",
        told="[]",
        closed_by="",
        note="",
        origin="tech_admin",
        category=_category(category),
        state="nouveau",
        impact=impact,
        urgency=urgency,
        priority=incidents.priority(impact, urgency),
        project=project,
        opened_by=user.login,
        opened_by_name=_by(user),
        assigned_to=user.login,
        assigned_name=_by(user),
        title=title,
    )
    db.add(row)
    db.flush()
    _note(db, row, "etat", "Ouvert", _by(user), now)
    return row


def validate(db: Session, number: int, category: str, user: User, now: datetime) -> Incident:
    """A proposal becomes an incident (Nouveau), in the category the tech admin chose."""
    row = _one(db, number)
    if row.state != "propose":
        raise AdminError("Ce n'est plus une proposition.")
    if row.category != _category(category):
        _note(db, row, "categorie", "%s -> %s" % (row.category, category), _by(user), now)
        row.category = category
    row.state, row.validated_at, row.validated_by = "nouveau", now, _by(user)
    _note(db, row, "etat", "propose -> nouveau", _by(user), now)
    return row


def reclassify(db: Session, number: int, category: str, user: User, now: datetime) -> Incident:
    row = _living(db, number)
    if row.category != _category(category):
        _note(db, row, "categorie", "%s -> %s" % (row.category, category), _by(user), now)
        row.category = category
    return row


def set_fields(
    db: Session, number: int, *, impact: int, urgency: int, assigned_to: str, user: User, now: datetime, tech_admins: Mapping[str, str]
) -> Incident:
    """Impact, urgency (the priority follows) and who deals with it: a tech admin of TECH_ADMINS, or nobody."""
    row = _living(db, number)
    impact, urgency = _level(impact), _level(urgency)
    if assigned_to and assigned_to not in tech_admins:
        raise AdminError("Seul un tech admin peut prendre un incident.")
    found = incidents.priority(impact, urgency)
    if found != row.priority:
        _note(db, row, "priorite", "P%d -> P%d" % (row.priority, found), _by(user), now)
    row.impact, row.urgency, row.priority = impact, urgency, found
    if assigned_to != row.assigned_to:
        row.assigned_to, row.assigned_name = assigned_to, tech_admins.get(assigned_to, "")
        _note(db, row, "assigne", row.assigned_name or "-", _by(user), now)
    return row


def move(db: Session, number: int, state: str, user: User, now: datetime) -> Incident:
    row = _living(db, number)
    if (row.state, state) not in MOVES:
        raise AdminError("Passage impossible de %s à %s.", row.state, state)
    if row.state == "resolu":  # reopened: its resolution is undone; the end of an outage seen by the watchdog stays
        row.resolution_code, row.resolution_note, row.resolved_at, row.resolved_by = "", "", None, ""
        if row.origin not in SEEN_BY:
            row.ended_at = None
    _note(db, row, "etat", "%s -> %s" % (row.state, state), _by(user), now)
    row.state = state
    return row


def resolve(db: Session, number: int, code: str, note: str, user: User, now: datetime) -> Incident:
    row = _living(db, number)
    if code not in incidents.RESOLVED_CODES or row.state not in incidents.OPEN:  # a proposal: validated or dismissed
        raise AdminError("Résolution impossible.")
    _note(db, row, "etat", "%s -> resolu" % row.state, _by(user), now)
    row.state, row.resolution_code, row.resolution_note = "resolu", code, note.strip()[:NOTE_MAX]
    row.resolved_at, row.resolved_by = now, _by(user)
    _ended_by_hand(row, now)
    return row


def not_an_incident(db: Session, number: int, code: str, note: str, user: User, now: datetime) -> Incident:
    """« Finalement ce n'était pas un incident »: it leaves the figures and the weather, with its reason; it stays."""
    row = _living(db, number)
    if code not in incidents.NOT_INCIDENT_CODES or row.state == "pas_un_incident":
        raise AdminError("Requalification impossible.")
    if not note.strip():
        raise AdminError("Dites pourquoi ce n'était pas un incident.")
    _note(db, row, "etat", "%s -> pas_un_incident" % row.state, _by(user), now)
    row.state, row.resolution_code, row.resolution_note = "pas_un_incident", code, note.strip()[:NOTE_MAX]
    row.resolved_at, row.resolved_by = now, _by(user)
    _ended_by_hand(row, now)
    return row


def _ended_by_hand(row: Incident, now: datetime) -> None:
    """The end of the impact, at a gesture of the tech admin: now, unless the watchdog or the gateway saw the outage and
    still watch it (their end is the real one; their next reading then keeps this incident instead of opening another)."""
    if row.origin not in SEEN_BY:
        row.ended_at = row.ended_at or now


def add_note(db: Session, number: int, text: str, user: User, now: datetime) -> IncidentNote:
    row = _one(db, number)
    if not text.strip():
        raise AdminError("Écrivez la note.")
    return _note(db, row, "note", text.strip()[:NOTE_MAX], _by(user), now)


def close_old(db: Session, now: datetime) -> int:
    """Resolved CLOSE_AFTER ago or more: closed, by the hub."""
    found = list(db.scalars(select(Incident).where(Incident.state == "resolu", Incident.resolved_at <= now - CLOSE_AFTER)))
    for row in found:
        _note(db, row, "etat", "resolu -> clos", BY_HUB, now)
        row.state = "clos"
    return len(found)


def notes_of(db: Session, number: int) -> List[IncidentNote]:
    """Its notes and changes, the newest first."""
    query = select(IncidentNote).where(IncidentNote.incident_id == number)
    return list(db.scalars(query.order_by(IncidentNote.at.desc(), IncidentNote.id.desc())))


def of_project(db: Session, project: str, shown: int = 5) -> Tuple[List[Incident], List[Incident]]:
    """What the PO of a project sees on its Summary (07/12/2026, Bruno: « le PO doit les voir mais c'est les tech admins de
    la plateforme qui gèrent »): its incidents under way, the most urgent first, and its last resolved ones; one query."""
    rows = list(db.scalars(select(Incident).where(Incident.project == project, Incident.state.in_(incidents.OPEN + ("resolu", "clos")))))
    under_way = sorted((x for x in rows if x.state in incidents.OPEN), key=lambda x: (x.priority, x.started_at))
    past = [x for x in rows if x.state in ("resolu", "clos")]
    past.sort(key=lambda x: x.resolved_at or x.ended_at or x.started_at, reverse=True)
    return under_way, past[:shown]


# The proposals of the hub (07/12/2026, Bruno: « de la proposition de création d'incident et de la catégorisation »). An
# access refused in production is never one (same day, Bruno: « un accès refusé en prod n'est pas un incident ») : a request
# to check, followed with the access rights; the refusals stay in hub_access_refusals (refus.py, dashboard).

ACCESS_DISMISSED = "Accès refusé : suivi dans les droits d'accès"
RECENT = timedelta(minutes=30)  # the weather samples read
SLOW_ROUNDS = 3
DONE = ("resolu", "clos", "pas_un_incident")


def _latest(db: Session, keys: Sequence[str]) -> Dict[str, Incident]:
    """The last incident of each of these keys, one query."""
    found: Dict[str, Incident] = {}
    if keys:
        for row in db.scalars(select(Incident).where(Incident.key.in_(list(keys))).order_by(Incident.id)):
            found[row.key] = row
    return found


def _proposal(key: str, project: str, name: str, category: str, title: str, detail: str, start: datetime, seen: datetime) -> Incident:
    return Incident(
        key=key[:120],
        name=name[:200],
        env="prod",
        kind="appli",
        cause="",
        detail=detail[: incidents.MAX_TEXT],
        started_at=start,
        seen_at=seen,
        actions="[]",
        told="[]",
        closed_by="",
        note="",
        origin="hub",
        category=category,
        state="propose",
        impact=2,
        urgency=2,
        priority=incidents.priority(2, 2),
        project=project,
        opened_by="hub",
        opened_by_name=BY_HUB,
        title=title[:TITLE_MAX],
    )


def _alone(db: Session, row: Incident, now: datetime) -> None:
    """A proposal never validated whose signal is gone: it was never an incident, it counts nowhere (final review)."""
    _note(db, row, "etat", "propose -> pas_un_incident", BY_HUB, now)
    row.state, row.resolution_code, row.resolved_at, row.resolved_by = "pas_un_incident", "revenu_seul", now, BY_HUB
    row.ended_at = row.ended_at or now


def _moment(when: datetime) -> str:
    return when.strftime("%d/%m/%Y %H:%M")


def _carries(sample: WeatherSample, category: str) -> bool:
    if category == "erreur":
        return (sample.errors or 0) >= vitrine.MANY_ERRORS
    return (sample.ms or 0) > vitrine.SLOW_MS


def _signals(db: Session, now: datetime, samples: Dict[str, List[WeatherSample]]) -> Dict[str, Tuple[str, str, str]]:
    """key -> (project, category, what was seen) of the errors and slowness of production, from the weather samples (kept
    in samples, by project)."""
    for row in db.scalars(select(WeatherSample).where(WeatherSample.taken_at >= now - RECENT).order_by(WeatherSample.taken_at)):
        samples.setdefault(row.project, []).append(row)
    found: Dict[str, Tuple[str, str, str]] = {}
    for project, rows in samples.items():
        last = rows[-1]
        if _carries(last, "erreur"):
            found["erreurs:%s:prod" % project] = (
                project,
                "erreur",
                "%d erreur(s) en 24 h au relevé du %s." % (last.errors or 0, _moment(last.taken_at)),
            )
        slow = rows[-SLOW_ROUNDS:]
        if len(slow) == SLOW_ROUNDS and all(_carries(x, "performance") for x in slow):
            found["lent:%s:prod" % project] = (
                project,
                "performance",
                "%d relevés de suite au-delà de %d ms (dernier : %d ms)." % (SLOW_ROUNDS, vitrine.SLOW_MS, last.ms or 0),
            )
    return found


def _stopped(rows: Sequence[WeatherSample], since: datetime, category: str, now: datetime) -> bool:
    """The signal stopped after since: a sample without it, or none read for longer than the samples kept (RECENT)."""
    return since < now - RECENT or any(not _carries(x, category) for x in rows if x.taken_at > since)


def _health(db: Session, now: datetime, names: Mapping[str, str]) -> int:
    samples: Dict[str, List[WeatherSample]] = {}
    found = _signals(db, now, samples)
    opened = db.scalars(
        select(Incident).where(Incident.state == "propose", Incident.origin == "hub", Incident.category.in_(["erreur", "performance"]))
    )
    for row in opened:
        if row.key not in found:
            _alone(db, row, now)
    latest = _latest(db, list(found))
    made = 0
    for key, (project, category, seen) in found.items():
        before = latest.get(key)
        # under way, or dismissed while every sample since still carried the signal (whatever a round lasts): nothing new
        if before is not None and (before.state not in DONE or not _stopped(samples.get(project, []), before.seen_at, category, now)):
            before.seen_at = now
            continue
        name = names.get(project, project)
        title = ("Erreurs en prod : %s" if category == "erreur" else "Lenteur en prod : %s") % name
        db.add(_proposal(key, project, name, category, title, seen, now, now))
        made += 1
    return made


def propose(db: Session, now: datetime, names: Mapping[str, str]) -> int:
    """The proposals of the hub, at each round of watching: the errors and the slowness of production (the weather samples,
    meteo_heures.py). One per key while it is not over; one dismissed or resolved comes back only once its signal stopped
    and came back. Those never validated close by themselves when their signal is gone. Returns how many were made."""
    made = _health(db, now, names)
    db.flush()
    return made


def dismiss_access(db: Session, now: datetime) -> List[int]:
    """The access proposals made before 07/12/2026 (key « acces:<project>:<uid> », never validated) made « pas un incident »
    with ACCESS_DISMISSED, at every init-db (none left once done: the hub no longer makes them). Nothing is deleted; one
    which a tech admin validated is left as it is. Returns their numbers."""
    rows = db.scalars(
        select(Incident).where(Incident.state == "propose", Incident.origin == "hub", Incident.key.like("acces:%")).order_by(Incident.id)
    )
    done: List[int] = []
    for row in rows:
        _note(db, row, "etat", "propose -> pas_un_incident", BY_HUB, now)
        row.state, row.resolution_code, row.resolution_note = "pas_un_incident", "demande_acces", ACCESS_DISMISSED
        row.resolved_at, row.resolved_by = now, BY_HUB
        row.ended_at = row.ended_at or now
        done.append(row.id)
    db.flush()
    return done
