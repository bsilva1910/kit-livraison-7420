"""The idea box of the CTO Office Portal, the 7th door of the advent calendar (7 December 2026; Bruno, 03/12/2026: « la
boîte à idées, en mode sapin »).

Everybody signed in (SSO or View as) drops an idea: a sentence, a word of explanation if they like, the application of
the portal it is for, all of them, or a new application. Signed, read by everybody signed in; its author changes it or takes it
back, a tech admin takes it back too (the row stays, marked removed). « Me too »: one per person and per idea, not on
one's own. The PO of the application (the tech admin for a new application or a transverse idea) answers: under study, kept or not kept,
with a word. Before the 7th the tech admin alone tries it: those ideas are trials, shown to nobody else, before the 7th
or after it. Never online.

    shown     whether the box is open that day
    live      the ideas of the box, in one query
    supports  how many support each idea, and which ones a person supports, in two queries
    drop, change, remove, support, answer   what people do
    ordered   the ideas asked for (words, application, answer), the most supported or the newest first
    balls     where the ball of each idea hangs on the tree, whatever their number (Bruno, 03/12/2026: « à chaque fois qu'on
              rajoute une idée, ça rajoute une boule »)
    tree      the drawing of the tree
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from random import Random
from typing import Dict, List, Mapping, Optional, Sequence, Set, Tuple

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AccessDenied, AdminError, User
from ia_project_hub.models import Idea, IdeaSupport

DAY = 7  # its door: Monday 7 December 2026
SENTENCE_MAX, WHY_MAX, ANSWER_MAX = 140, 600, 400
TRANSVERSE = "transverse"  # an idea for all the applications; as is in the table, answered by the tech admin
NEW = "nouvelle"  # the choice « a new application » of the forms and of the filter; "" in the table
WAITING = "attente"  # the filter « no answer yet »
STUDIED, KEPT, NOT_KEPT = "etude", "retenue", "non-retenue"
STATES: Dict[str, Tuple[str, str]] = {  # state -> its label (French; English in langue.EN_TEXTES), the tone of its badge
    STUDIED: ("À l'étude", "info"),
    KEPT: ("Retenue", "success"),
    NOT_KEPT: ("Non retenue", "neutral"),
}
BY_SUPPORT, BY_DATE = "soutiens", "date"
PER_PAGE = 24


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 7th, an idea is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def live(db: Session, trial: bool) -> List[Idea]:
    query = select(Idea).where(Idea.trial.is_(trial), Idea.removed_at.is_(None))
    return list(db.scalars(query.order_by(Idea.id)))


def supports(db: Session, login: str) -> Tuple[Dict[int, int], Set[int]]:
    """idea -> how many support it; the ideas that person supports."""
    given = IdeaSupport.removed_at.is_(None)
    counted = select(IdeaSupport.idea_id, func.count()).where(given).group_by(IdeaSupport.idea_id)
    counts = {idea: int(number) for idea, number in db.execute(counted)}
    mine = select(IdeaSupport.idea_id).where(given, IdeaSupport.login == login)
    return counts, set(db.scalars(mine)) if login else set()


def may_answer(user: User, idea: Idea) -> bool:
    """The PO of the application (a tech admin is PO of all); the tech admin alone for a new application or a
    transverse idea."""
    return user.may_edit(idea.project) if idea.project else user.is_tech_admin


def is_mine(user: User, idea: Idea) -> bool:
    return bool(user.login) and idea.login == user.login


def _texts(sentence: str, why: str) -> Tuple[str, str]:
    """Kept as typed (escaped when shown), their spaces folded, the lines of the explanation kept."""
    sentence = " ".join(sentence.split())
    why = "\n".join(line for line in (" ".join(part.split()) for part in why.splitlines()) if line)
    if not sentence:
        raise AdminError("Écrivez votre idée en une phrase.")
    if len(sentence) > SENTENCE_MAX:
        raise AdminError("Votre idée tient en %d caractères au plus.", SENTENCE_MAX)
    if len(why) > WHY_MAX:
        raise AdminError("Votre explication tient en %d caractères au plus.", WHY_MAX)
    return sentence, why


def _project(choice: str, apps: Mapping[str, str]) -> str:
    if choice == NEW:
        return ""
    if choice != TRANSVERSE and choice not in apps:
        raise AdminError("Choisissez l'application concernée.")
    return choice


def _found(db: Session, number: int, trial: bool) -> Idea:
    found = db.get(Idea, number)
    if found is None or found.removed_at is not None or found.trial != trial:
        raise AdminError("Cette idée n'est plus dans la boîte.")
    return found


def _signed(user: User) -> None:
    if not user.login:
        raise AdminError("Connectez-vous pour déposer ou soutenir une idée.")


def drop(db: Session, user: User, choice: str, sentence: str, why: str, apps: Mapping[str, str], now: datetime, trial: bool) -> Idea:
    _signed(user)
    sentence, why = _texts(sentence, why)
    project = _project(choice, apps)
    found = Idea(project=project, login=user.login, name=user.name or user.login, sentence=sentence, why=why, trial=trial, dropped_at=now)
    db.add(found)
    db.flush()
    return found


def change(
    db: Session, user: User, number: int, choice: str, sentence: str, why: str, apps: Mapping[str, str], now: datetime, trial: bool
) -> Idea:
    """Its author changes it; once answered, the application stays (the answer is the one of its PO)."""
    found = _found(db, number, trial)
    if not is_mine(user, found):
        raise AccessDenied("Seul son auteur modifie une idée.")
    sentence, why = _texts(sentence, why)
    # an application that left the portal since stays the one of its idea
    project = found.project if choice == found.project and choice else _project(choice, apps)
    if found.state and project != found.project:
        raise AdminError("Cette idée a reçu sa réponse : son application ne change plus.")
    if (sentence, why, project) != (found.sentence, found.why, found.project):
        found.sentence, found.why, found.project, found.changed_at = sentence, why, project, now
    return found


def remove(db: Session, user: User, number: int, now: datetime, trial: bool) -> Idea:
    found = _found(db, number, trial)
    if not is_mine(user, found) and not user.is_tech_admin:
        raise AccessDenied("Seuls son auteur et un tech admin retirent une idée.")
    found.removed_at, found.removed_by = now, user.name or user.login
    return found


def support(db: Session, user: User, number: int, now: datetime, trial: bool) -> bool:
    """« Me too », or no more; whether the person supports it now."""
    _signed(user)
    found = _found(db, number, trial)
    if is_mine(user, found):
        raise AdminError("C'est votre idée : les autres la soutiennent.")
    query = select(IdeaSupport).where(IdeaSupport.idea_id == number, IdeaSupport.login == user.login)
    given = db.scalars(query).first()
    if given is not None:
        given.removed_at = now if given.removed_at is None else None
        if given.removed_at is None:
            given.given_at = now
        return given.removed_at is None
    try:
        with db.begin_nested():
            db.add(IdeaSupport(idea_id=number, login=user.login, name=user.name or user.login, given_at=now))
    except IntegrityError:
        pass  # a double click: already supported
    return True


def answer(db: Session, user: User, number: int, state: str, word: str, now: datetime, trial: bool) -> Idea:
    found = _found(db, number, trial)
    if not may_answer(user, found):
        raise AccessDenied(
            "Seul le PO de l'application répond à une idée (le tech admin pour une idée transverse ou une nouvelle application)."
        )
    word = " ".join(word.split())
    if state not in STATES:
        raise AdminError("Choisissez une réponse : à l'étude, retenue ou non retenue.")
    if not word:
        raise AdminError("Ajoutez un mot à votre réponse.")
    if len(word) > ANSWER_MAX:
        raise AdminError("Votre réponse tient en %d caractères au plus.", ANSWER_MAX)
    found.state, found.answer, found.answered_by, found.answered_at = state, word, user.name or user.login, now
    return found


@dataclass(frozen=True)
class Asked:
    """What the person asks to see; what is not known is left out."""

    sort: str = BY_SUPPORT
    app: str = ""
    state: str = ""
    words: str = ""
    page: int = 1

    @property
    def filtered(self) -> bool:
        return bool(self.app or self.state or self.words)

    @property
    def query(self) -> Dict[str, str]:
        kept = {"tri": self.sort if self.sort != BY_SUPPORT else "", "appli": self.app, "etat": self.state, "q": self.words}
        return {key: value for key, value in kept.items() if value}


def asked(values: Mapping[str, str]) -> Asked:
    state, page = values.get("etat", ""), values.get("page", "")
    return Asked(
        sort=BY_DATE if values.get("tri") == BY_DATE else BY_SUPPORT,
        app=values.get("appli", "")[:60],
        state=state if state in STATES or state == WAITING else "",
        words=" ".join(values.get("q", "").split())[:100],
        page=int(page) if page.isascii() and page.isdigit() and len(page) < 5 else 1,
    )


def ordered(ideas: Sequence[Idea], counts: Mapping[int, int], wanted: Asked) -> List[Idea]:
    words = wanted.words.casefold().split()

    def kept(idea: Idea) -> bool:
        if wanted.app and (idea.project or NEW) != wanted.app:
            return False
        if wanted.state and (idea.state or WAITING) != wanted.state:
            return False
        text = " ".join((idea.sentence, idea.why, idea.name)).casefold()
        return all(word in text for word in words)

    newest = sorted(filter(kept, ideas), key=lambda i: (i.dropped_at, i.id), reverse=True)
    return newest if wanted.sort == BY_DATE else sorted(newest, key=lambda i: -counts.get(i.id, 0))


def page_of(ideas: Sequence[Idea], wanted: Asked, number: Optional[int] = None) -> Tuple[List[Idea], int, int]:
    """The ideas of the page, its number and how many pages; with the number of an idea, the page it is on."""
    pages = max(1, (len(ideas) + PER_PAGE - 1) // PER_PAGE)
    rank = next((r for r, idea in enumerate(ideas) if idea.id == number), None) if number else None
    page = rank // PER_PAGE + 1 if rank is not None else min(max(1, wanted.page), pages)
    return list(ideas[(page - 1) * PER_PAGE : page * PER_PAGE]), page, pages


# The tree as drawn by portail_idees.html (viewBox 0 0 600 760): its layers, from the top: where each starts, where it
# ends, half its width at the bottom.
MIDDLE = 300.0
LAYERS = ((70.0, 218.0, 82.0), (138.0, 318.0, 128.0), (218.0, 424.0, 176.0), (312.0, 536.0, 224.0), (414.0, 654.0, 268.0))
BIGGEST, SMALLEST = 19.0, 5.0  # the radius of a ball
PLACES = 600


def _half(x_free: float, y: float) -> float:
    """Half the width a ball may hang in at that height, away from the edge of the branches."""
    inside = [half * (y - top) / (low - top) * x_free for top, low, half in LAYERS if top <= y <= low - 14]
    return max(inside, default=0.0)


@lru_cache(maxsize=1)
def places() -> Tuple[Tuple[float, float, float], ...]:
    """Where the balls hang, in their order: each place is the furthest from those before it, so that two balls as well
    as two hundred are spread over the whole tree; with the distance to the nearest one before."""
    step = 10
    free: List[List[float]] = []
    for row in range(51):
        y = 130.0 + row * step
        half = _half(0.82, y)
        x = -half + (row * 7 % step)
        while x <= half:
            free.append([MIDDLE + x, y, 1e9])
            x += step
    out: List[Tuple[float, float, float]] = []
    chosen = min(free, key=lambda p: (p[0] - MIDDLE - 60) ** 2 + (p[1] - 420) ** 2)
    gap = 150.0
    while free and len(out) < PLACES:
        x, y = chosen[0], chosen[1]
        out.append((x, y, gap))
        free.remove(chosen)
        for p in free:
            p[2] = min(p[2], (p[0] - x) ** 2 + (p[1] - y) ** 2)
        if free:
            chosen = max(free, key=lambda p: p[2])
            gap = chosen[2] ** 0.5
    return tuple(out)


def balls(numbers: Sequence[int]) -> Dict[int, Tuple[float, float, float]]:
    """idea -> x, y and radius of its ball. An idea keeps its place whatever is dropped or taken back around it; beyond
    the places of the tree, the newest stay in the list."""
    known = places()
    taken: Dict[int, int] = {}  # place -> idea
    for number in sorted(numbers)[: len(known)]:
        place = (number - 1) % len(known)
        while place in taken:
            place = (place + 1) % len(known)
        taken[place] = number
    if not taken:
        return {}
    radius = round(min(BIGGEST, max(SMALLEST, known[max(taken)][2] * 0.4)), 1)
    return {number: (known[place][0], known[place][1], radius) for place, number in taken.items()}


@dataclass(frozen=True)
class Layer:
    """A layer of branches: its outline, its shadow below, its needles in the light and in the dark, the snow on it."""

    outline: str
    light: str
    dark: str
    snow: str


@dataclass(frozen=True)
class Tree:
    layers: Tuple[Layer, ...]  # the lowest first: each one covers the one below
    garlands: Tuple[str, ...]
    lights: Tuple[Tuple[float, float, int], ...]  # x, y, colour


@lru_cache(maxsize=1)
def tree() -> Tree:
    """The drawing of the tree: branches that hang, needles, garlands of lights; the same at each call."""
    chance = Random(7)  # noqa: S311  a drawing
    layers: List[Layer] = []
    garlands: List[str] = []
    lights: List[Tuple[float, float, int]] = []
    for rank, (top, low, half) in enumerate(LAYERS):
        tips = 7 + rank * 2
        edge = [
            (MIDDLE - half + 2 * half * n / tips, low - 34 * abs(2 * n / tips - 1) ** 2 + chance.uniform(-5, 5)) for n in range(tips + 1)
        ]
        outline = "M%.0f %.0f Q%.0f %.0f %.0f %.0f" % (MIDDLE, top, MIDDLE - half * 0.46, low - (low - top) * 0.44, edge[0][0], edge[0][1])
        snow = []
        for (x0, y0), (x1, y1) in zip(edge, edge[1:], strict=False):
            middle = (x0 + x1) / 2
            outline += " Q%.0f %.0f %.0f %.0f Q%.0f %.0f %.0f %.0f" % (
                (x0 + middle) / 2, (y0 + y1) / 2 + 2, middle, (y0 + y1) / 2 - 15, (x1 + middle) / 2, (y0 + y1) / 2 - 4, x1, y1
            )  # fmt: skip
            snow.append("M%.0f %.0f L%.0f %.0f" % (x0, y0 - 2, (x0 * 2 + middle) / 3, (y0 + y1) / 2 - 4))
            snow.append("M%.0f %.0f L%.0f %.0f" % (x1, y1 - 2, (x1 * 2 + middle) / 3, (y0 + y1) / 2 - 6))
        outline += " Q%.0f %.0f %.0f %.0f Z" % (MIDDLE + half * 0.46, low - (low - top) * 0.44, MIDDLE, top)
        needles: Tuple[List[str], List[str]] = ([], [])
        for _ in range(140 + rank * 90):
            y = chance.uniform(top + 24, low - 16)
            wide = half * ((y - top) / (low - top)) ** 1.25 * 0.92
            side = chance.uniform(-1, 1)
            x = MIDDLE + side * wide
            y -= 22.0 * abs(side) ** 2 * (y - top) / (low - top)
            long = chance.uniform(9, 19)
            needles[0 if side + chance.uniform(-0.6, 0.6) < 0 else 1].append(
                "M%.0f %.0fq%.0f %.0f %.0f %.0f" % (x, y, side * long * 0.4, long * 0.4, side * long * 0.9, long)
            )
        layers.append(Layer(outline, "".join(needles[0]), "".join(needles[1]), "".join(snow)))
        # a garland across the layer, its lights along the curve
        level = low - (low - top) * 0.3
        wide = half * 0.6
        left, under, right = (MIDDLE - wide, level - 16), (MIDDLE, level + 52), (MIDDLE + wide, level - 20)
        garlands.append("M%.0f %.0f Q%.0f %.0f %.0f %.0f" % (*left, *under, *right))
        count = 6 + rank * 3
        for n in range(count + 1):
            t = n / count
            at = [(1 - t) ** 2 * a + 2 * t * (1 - t) * b + t**2 * c for a, b, c in zip(left, under, right, strict=True)]
            lights.append((round(at[0], 1), round(at[1] + 4, 1), (n + rank) % 4))
    return Tree(tuple(reversed(layers)), tuple(garlands), tuple(lights))
