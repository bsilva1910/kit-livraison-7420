"""The tree of the IA Factory, the 5th door of the advent calendar (Bruno, 30/11/2026: « le sapin c'est canon », then
« c'est finalement une boîte à idées / vœux, j'adore »).

From the 5th of December (a tech admin sees it before with ?apercu=1), a big tree on /adventcalendar. Each person
signed in (SSO or View as) hangs one bauble on it: a colour, their first name and a wish or an idea of 80 characters at
most; hanging another one replaces theirs. A tech admin removes a bauble: the row stays, marked removed, with who and
when. The tree fills up all month.

A tech admin tries it all before the 5th, in the preview of the calendar: the baubles hung then are trials (trial), never
shown to anybody else, before the 5th or after it; they go away all at once (remove_trials).

    shown    whether the tree is in the page on that day
    live     the baubles on the tree, oldest first, in one query
    placed   where each one hangs: always the same place for the same bauble (its number in a low-discrepancy
             sequence), spread evenly over the branches
    hang     hang or replace the bauble of a person
    remove   a tech admin takes a bauble off the tree
"""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Bauble

DAY = 5  # the door of the tree: Saturday 5 December 2026, the first weekend
WISH_MAX = 80
NAME_MAX = 40

# The colours offered, Christmas ones: key, its colour, its label (French; English in langue.EN_TEXTES)
COLOURS: Dict[str, Dict[str, str]] = {
    "houx": {"teinte": "#C8102E", "libelle": "Rouge houx"},
    "or": {"teinte": "#E0B04F", "libelle": "Or"},
    "argent": {"teinte": "#C9D1DA", "libelle": "Argent"},
    "givre": {"teinte": "#5FA8D3", "libelle": "Bleu givre"},
    "framboise": {"teinte": "#C2185B", "libelle": "Framboise"},
}

# The tree as drawn by avent.html (viewBox 0 0 600 700): three tiers of branches, (apex y, base y, half width at the base)
VIEW_W, VIEW_H = 600, 700
TIERS = ((70, 250, 125), (160, 420, 195), (300, 600, 265))
TOP, BOTTOM = 135, 572  # where baubles may hang, under the star and above the lowest branches
FILL = 0.8  # baubles stay inside the branches, never on their tips
PLASTIC = 1.32471795724474602596  # the plastic number: the R2 sequence spreads points evenly, whatever their number


PAGE = "/adventcalendar/sapin"  # its own page since 07/12/2026 (Bruno), in the menu of the calendar


def shown(today: date, preview: bool = False) -> bool:
    """The tree is in the page from the 5th of December, never before (a tech admin previews it)."""
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 5th, a bauble is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def live(db: Session, trials: bool = False) -> List[Bauble]:
    """The baubles on the tree, oldest first (those removed stay in the table, not on the tree); the trials only for
    the preview of a tech admin."""
    query = select(Bauble).where(Bauble.removed_at.is_(None))
    if not trials:
        query = query.where(Bauble.trial.is_(False))
    return list(db.scalars(query.order_by(Bauble.id)))


def half_width(y: float) -> float:
    """The half width of the branches at the height y: the widest tier there."""
    widest = 0.0
    for apex, base, half in TIERS:
        if apex <= y <= base:
            widest = max(widest, half * (y - apex) / (base - apex))
    return widest


def spot(number: int) -> Dict[str, float]:
    """Where the bauble numbered so hangs, in % of the tree: the R2 sequence, uniform over the area of a triangle."""
    u = (0.5 + number / PLASTIC) % 1
    v = (0.5 + number / PLASTIC**2) % 1
    y = TOP + (BOTTOM - TOP) * math.sqrt(u)
    x = VIEW_W / 2 + (2 * v - 1) * half_width(y) * FILL
    return {"gauche": round(100 * x / VIEW_W, 2), "haut": round(100 * y / VIEW_H, 2)}


def placed(baubles: Sequence[Bauble], login: str = "") -> List[Dict[str, object]]:
    """What the page draws of each bauble: its place, its colour, the first name and the wish; mine: the one of the
    person looking."""
    out: List[Dict[str, object]] = []
    for rank, found in enumerate(baubles):
        colour = COLOURS.get(found.colour, COLOURS["or"])
        out.append(
            {
                "id": found.id,
                "prenom": found.first_name,
                "voeu": found.wish,
                "couleur": found.colour if found.colour in COLOURS else "or",
                "teinte": colour["teinte"],
                "ordre": rank,
                "mienne": bool(login) and found.login == login,
                "essai": found.trial,
                **spot(found.id),
            }
        )
    return out


def mine(baubles: Sequence[Bauble], login: str, trial: bool = False) -> Optional[Bauble]:
    """The bauble of the person: a trial one before the 5th, a real one after."""
    return next((found for found in baubles if login and found.login == login and found.trial == trial), None)


def first_name_of(user: User) -> str:
    """What the form proposes: the first name the SSO gave, otherwise the first word of the name declared."""
    first, last = user.first_last
    return (first or last)[:NAME_MAX]


def hang(db: Session, user: User, first_name: str, colour: str, wish: str, now: datetime, trial: bool = False) -> Bauble:
    """Hang the bauble of a person signed in, or replace theirs. The texts are kept as typed (escaped when shown),
    their spaces folded; the lengths are checked here, whatever the form said."""
    if not user.login:
        raise AdminError("Connectez-vous pour accrocher votre boule.")
    first_name = " ".join(first_name.split())
    wish = " ".join(wish.split())
    if colour not in COLOURS:
        raise AdminError("Choisissez une couleur pour votre boule.")
    if not first_name:
        raise AdminError("Écrivez votre prénom.")
    if len(first_name) > NAME_MAX:
        raise AdminError("Votre prénom tient en %d caractères au plus.", NAME_MAX)
    if not wish:
        raise AdminError("Écrivez votre vœu ou votre idée.")
    if len(wish) > WISH_MAX:
        raise AdminError("Votre vœu tient en %d caractères au plus.", WISH_MAX)
    found = db.scalars(select(Bauble).where(Bauble.login == user.login, Bauble.removed_at.is_(None), Bauble.trial.is_(trial))).first()
    if found is None:
        found = Bauble(login=user.login, hung_at=now, removed_by="", trial=trial)
        db.add(found)
    found.first_name, found.colour, found.wish, found.changed_at = first_name, colour, wish, now
    db.flush()
    return found


def remove(db: Session, number: int, by: User, now: datetime) -> Bauble:
    """A tech admin takes a bauble off the tree; the row stays, with who and when."""
    found = db.get(Bauble, number)
    if found is None or found.removed_at is not None:
        raise AdminError("Cette boule n'est plus sur le sapin.")
    found.removed_at, found.removed_by = now, by.name or by.login
    return found


def remove_trials(db: Session, by: User, now: datetime) -> int:
    """A tech admin takes every trial bauble off the tree at once; the rows stay. How many."""
    found = list(db.scalars(select(Bauble).where(Bauble.trial.is_(True), Bauble.removed_at.is_(None))))
    for bauble in found:
        bauble.removed_at, bauble.removed_by = now, by.name or by.login
    return len(found)
