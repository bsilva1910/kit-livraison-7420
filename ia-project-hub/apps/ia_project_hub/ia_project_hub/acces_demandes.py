"""The access to an application asked from the CTO Office Portal, a door of the advent calendar (19 December 2026).

A person without access asks from the card of the application, with a short reason; its PO, co-POs or the tech admin
accept or refuse in the hub, with a word. The hub opens nothing: the PO opens the access in the application itself, then
says so here. The author follows the state on the portal. Nothing is mailed, never online. Before the 19th the tech
admin alone tries it: a trial is shown to nobody else, before the 19th or after it.

    ask       the request of a person, one waiting at most per application
    mine      the latest request of a person on each application, in one query
    received  what the PO reads: to do (waiting, or accepted and not opened yet), then done
    waiting   how many are to do, in one query
    decide    accept, refuse (with a word), or say that the access is opened
    opened_by_rights  rights given from the hub: the request is opened
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Sequence, Tuple

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import AccessRequest

DAY = 19  # its door: Saturday 19 December 2026
REASON_MAX = 300
WORD_MAX = 300
HISTORY = 50
WAITING, ACCEPTED, REFUSED, OPENED = "attente", "acceptee", "refusee", "ouverte"
STATES = {
    WAITING: "En attente du PO",
    ACCEPTED: "Acceptée, accès à ouvrir par le PO",
    REFUSED: "Refusée",
    OPENED: "Accès ouvert par le PO",
}
TONES = {WAITING: "neutral", ACCEPTED: "info", REFUSED: "danger", OPENED: "success"}
# The screen of each application where its access is opened; elsewhere, the link leads to the application itself.
SCREENS = {
    "tprm": "/admin/people",
    "govco": "/admin/people",
    "hc": "/admin/people",
    "data": "/admin/people",
    "snow": "/admin/technical/people",
}


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 19th, a request is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def ask(db: Session, user: User, project: str, reason: str, now: datetime, trial: bool = False) -> AccessRequest:
    if not user.login:
        raise AdminError("Connectez-vous pour demander un accès.")
    said = _one_line(reason)
    if not said:
        raise AdminError("Dites en un mot pourquoi vous en avez besoin.")
    if len(said) > REASON_MAX:
        raise AdminError("Le motif tient en %d caractères au plus.", REASON_MAX)
    before = mine(db, user.login, trial).get(project)
    if before is not None and before.state in (WAITING, ACCEPTED):
        raise AdminError("Votre demande est déjà en cours.")
    email = user.email or (user.identity.email if user.identity is not None else "")
    found = AccessRequest(project=project, login=user.login, name=user.name or user.login, email=(email or "")[:200], reason=said)
    found.trial, found.asked_at, found.state = trial, now, WAITING
    found.word = found.decided_by = found.opened_by = ""
    db.add(found)
    db.flush()
    return found


def mine(db: Session, login: str, trial: bool = False) -> Dict[str, AccessRequest]:
    if not login:
        return {}
    query = select(AccessRequest).where(AccessRequest.login == login, AccessRequest.trial.is_(trial))
    return {found.project: found for found in db.scalars(query.order_by(AccessRequest.id))}


TO_DO = (WAITING, ACCEPTED)


def received(db: Session, projects: Sequence[str], trial: bool = False) -> Tuple[List[AccessRequest], List[AccessRequest]]:
    concerned = select(AccessRequest).where(AccessRequest.project.in_(projects), AccessRequest.trial.is_(trial))
    held = db.scalars(concerned.where(AccessRequest.state.in_(TO_DO)).order_by(AccessRequest.asked_at, AccessRequest.id))
    done = db.scalars(concerned.where(AccessRequest.state.not_in(TO_DO)).order_by(AccessRequest.decided_at.desc()).limit(HISTORY))
    return list(held), list(done)


def to_count(projects: Sequence[str], trial: bool = False) -> Select[int]:
    return select(func.count()).where(AccessRequest.project.in_(projects), AccessRequest.trial.is_(trial), AccessRequest.state.in_(TO_DO))


def waiting(db: Session, projects: Sequence[str], trial: bool = False) -> int:
    return int(db.scalar(to_count(projects, trial)) or 0)


def decide(db: Session, user: User, request: AccessRequest, decision: str, word: str, now: datetime) -> None:
    if not user.may_edit(request.project):
        raise AdminError("Seul le PO de l'application répond à cette demande.")
    who, said = user.name or user.login, _one_line(word)
    if len(said) > WORD_MAX:
        raise AdminError("Votre mot tient en %d caractères au plus.", WORD_MAX)
    if decision == OPENED and request.state == ACCEPTED:
        request.state, request.opened_by, request.opened_at = OPENED, who, now
        return
    if decision not in (ACCEPTED, REFUSED) or request.state != WAITING:
        raise AdminError("Cette demande a déjà sa réponse.")
    if decision == REFUSED and not said:
        raise AdminError("Un refus s'explique en un mot.")
    request.state, request.word, request.decided_by, request.decided_at = decision, said, who, now


def opened_by_rights(db: Session, project: str, uid: str, by: str, now: datetime) -> int:
    """Rights given from the hub (droits partagés, 07/12/2026): the requests of the portal of that person on that
    application still to do are « ouverte », the PO has nothing left to do in the application. Returns how many."""
    query = select(AccessRequest).where(
        AccessRequest.project == project,
        func.upper(AccessRequest.login) == uid.strip().upper(),
        AccessRequest.trial.is_(False),
        AccessRequest.state.in_(TO_DO),
    )
    count = 0
    for request in db.scalars(query):
        if request.state == WAITING:
            request.decided_by, request.decided_at = by[:200], now
        request.state, request.opened_by, request.opened_at = OPENED, by[:200], now
        count += 1
    return count


def screen_of(project: str, url: str) -> str:
    """Where the PO opens the access: the screen of the application, "" without its Prod link."""
    return url.rstrip("/") + SCREENS.get(project, "/") if url else ""
