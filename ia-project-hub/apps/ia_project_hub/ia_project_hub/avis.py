"""The feedback on the applications of the CTO Office Portal, a door of the advent calendar (8 December 2026):
thumbs up or down on the card of an application, and a word if one likes.

One per person signed in (SSO or View as) and per application: giving it again replaces it, taking it back keeps the row,
marked removed, and shows it to nobody. Read by the PO of the application and the tech admin only, with the name and
the date, on the Summary of its project; never online. Before the 8th the tech admin alone tries it: that feedback is a
trial, shown to nobody else, before the 8th or after it.

    shown      whether the thumbs are on the cards that day
    mine       the feedback of a person, by application, in one query
    give       give one's feedback or change it; word None keeps the word already there
    take_back  take one's own feedback back
    counts     the thumbs up and down of each application, in one query (the report of the tech admin)
    received   the feedback on an application, the newest first, in one query
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Feedback

DAY = 8  # its door: Tuesday 8 December 2026
WORD_MAX = 300
UP, DOWN = "haut", "bas"


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 8th, a feedback is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def mine(db: Session, login: str, trial: bool) -> Dict[str, Feedback]:
    if not login:
        return {}
    query = select(Feedback).where(Feedback.login == login, Feedback.trial.is_(trial), Feedback.removed_at.is_(None))
    return {found.project: found for found in db.scalars(query)}


def _row(db: Session, login: str, project: str, trial: bool) -> Optional[Feedback]:
    query = select(Feedback).where(Feedback.login == login, Feedback.project == project, Feedback.trial.is_(trial))
    return db.scalars(query).first()


def give(db: Session, user: User, project: str, thumb: str, word: Optional[str], now: datetime, trial: bool) -> Feedback:
    """The word is kept as typed (escaped when shown), its spaces folded; what the form said is checked here."""
    if not user.login:
        raise AdminError("Connectez-vous pour donner votre avis.")
    if thumb not in (UP, DOWN):
        raise AdminError("Choisissez le pouce levé ou le pouce baissé.")
    text = None if word is None else " ".join(word.split())
    if text is not None and len(text) > WORD_MAX:
        raise AdminError("Votre mot tient en %d caractères au plus.", WORD_MAX)
    found = _row(db, user.login, project, trial)
    if found is None:
        found = Feedback(project=project, login=user.login, trial=trial, word="", given_at=now)
        db.add(found)
    elif found.removed_at is not None:  # given again after it was taken back: a new feedback, the old word is gone
        found.removed_at, found.given_at, found.word = None, now, ""
    found.name, found.up, found.changed_at = user.name or user.login, thumb == UP, now
    if text is not None:
        found.word = text
    db.flush()
    return found


def take_back(db: Session, user: User, project: str, now: datetime, trial: bool) -> None:
    found = _row(db, user.login, project, trial) if user.login else None
    if found is None or found.removed_at is not None:
        raise AdminError("Votre avis est déjà retiré.")
    found.removed_at = now


def received(db: Session, project: str, trial: bool) -> List[Feedback]:
    query = select(Feedback).where(Feedback.project == project, Feedback.trial.is_(trial), Feedback.removed_at.is_(None))
    return list(db.scalars(query.order_by(Feedback.changed_at.desc(), Feedback.id.desc())))


def counts(db: Session) -> Dict[str, Tuple[int, int]]:
    """project -> thumbs up, thumbs down; the trials and the feedback taken back are not counted."""
    ups, downs = func.sum(case((Feedback.up.is_(True), 1), else_=0)), func.sum(case((Feedback.up.is_(True), 0), else_=1))
    query = select(Feedback.project, ups, downs).where(Feedback.trial.is_(False), Feedback.removed_at.is_(None))
    return {project: (int(up), int(down)) for project, up, down in db.execute(query.group_by(Feedback.project))}
