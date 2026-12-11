"""The questions to the PO of an application of the CTO Office Portal, a door of the advent calendar (10 December 2026).

A person signed in asks from the card of the application; what was already answered and looks like it is shown first
(plain words in common, no model). The PO, their co-POs and the tech admin answer in the hub; the author reads the answer
on the portal. Nothing is public until the PO publishes the pair in the frequent questions of the application, with the
wording of their choice and never the name of the author. Nothing is mailed, never online. Before the 10th the tech
admin alone tries it: a trial is shown to nobody else, before the 10th or after it.

    ask        a question kept: the one entry point, from the portal or from an application (source)
    similar    the answered questions that look like a text: the published ones, and the person's own
    published  the frequent questions of an application
    mine       the questions of a person on an application
    news       how many answers a person has not read yet, by application, in one query
    read       the answers of a person on an application, marked read
    received   what the PO reads: waiting (the oldest first), then answered (the newest first)
    waiting    how many wait for an answer, in one query
    reply      the answer of the PO, published or not
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Dict, Iterable, List, Sequence, Set, Tuple

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from ia_project_hub import avent
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Question

DAY = 10  # its door: Thursday 10 December 2026
TEXT_MAX = 1000
ANSWER_MAX = 3000
WAITING_MAX = 10  # unanswered questions of a person on an application
SIMILAR = 3  # shown before sending
HISTORY = 50  # answered questions on the screen of the PO
COMPARED = 300  # published questions compared, the newest first


def shown(today: date, preview: bool = False) -> bool:
    return preview or avent.revealed(DAY, today)


def trying(today: date) -> bool:
    """Before the 10th, a question is a trial of the tech admin."""
    return not avent.revealed(DAY, today)


def clean(text: str) -> str:
    """The lines kept, the spaces folded, two empty lines at most."""
    lines = [" ".join(line.split()) for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def ask(
    db: Session, login: str, name: str, project: str, text: str, now: datetime, trial: bool = False, source: str = "portail"
) -> Question:
    """Keeps a question. The caller says who asks (the SSO, or View as) and that the application is one of the portal."""
    if not login:
        raise AdminError("Connectez-vous pour poser une question.")
    asked = clean(text)
    if not asked:
        raise AdminError("Écrivez votre question.")
    if len(asked) > TEXT_MAX:
        raise AdminError("Votre question tient en %d caractères au plus.", TEXT_MAX)
    query = select(Question).where(
        Question.login == login, Question.project == project, Question.trial.is_(trial), Question.answered_at.is_(None)
    )
    held = list(db.scalars(query))
    if any(x.text == asked for x in held):
        raise AdminError("Cette question est déjà posée : elle attend sa réponse.")
    if len(held) >= WAITING_MAX:
        raise AdminError("Vous avez déjà %d questions sans réponse sur cette application.", WAITING_MAX)
    found = Question(project=project, login=login, name=name or login, text=asked, source=source[:60], trial=trial, asked_at=now)
    found.answer = found.answered_by = found.public_text = found.published_by = ""
    db.add(found)
    db.flush()
    return found


# What looks like a text: the words in common, without accents, endings nor the words that say nothing ----------------

EMPTY = frozenset(
    """
    les des une est que qui quoi dans sur pour par avec sans pas plus mon mes ton son ses nos vos leur leurs ce cet cette ces
    comment quand pourquoi quel quelle quels quelles peut peux puis pouvoir faire fait fais avoir ont ete etre suis sont cela moi
    nous vous ils elles mais donc alors aussi tout tous toute toutes bonjour merci svp est-ce the and for you your our are was
    how what when why which who can could does did not with without from into this that these those there have has had been will
    would should please hello thanks
    """.split()  # noqa: SIM905
)
ENDINGS = ("ments", "ment", "ations", "ation", "ings", "ing", "ees", "ee", "er", "ez", "es", "ed", "s", "x", "e")


def words(text: str) -> Set[str]:
    """Nouns and verbs reduced to their stem: « exporter », « exports » and « export » are the same word."""
    flat = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    out = set()
    for word in re.findall(r"[a-z0-9]+", flat):
        if len(word) < 3 or word in EMPTY:
            continue
        for ending in ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 4:
                word = word[: -len(ending)]
                break
        out.add(word)
    return out


def score(wanted: Set[str], question: str, answer: str) -> float:
    """The share of the words asked that the question holds; a word only in the answer counts for a third."""
    if not wanted:
        return 0.0
    asked = wanted & words(question)
    told = (wanted & words(answer)) - asked
    return (len(asked) + len(told) / 3) / len(wanted)


CLOSE = 0.4


def similar(db: Session, project: str, text: str, login: str, trial: bool = False) -> List[Question]:
    wanted = words(text)
    query = select(Question).where(
        Question.project == project,
        Question.trial.is_(trial),
        Question.answered_at.is_not(None),
        or_(Question.published_at.is_not(None), Question.login == login),
    )
    ranked: List[Tuple[float, Question]] = []
    for found in db.scalars(query.order_by(Question.answered_at.desc()).limit(COMPARED)):
        close = score(wanted, shown_text(found, login), found.answer)
        if close >= CLOSE:
            ranked.append((close, found))
    ranked.sort(key=lambda pair: -pair[0])
    return [found for _, found in ranked[:SIMILAR]]


def shown_text(question: Question, login: str = "") -> str:
    """Its own words to its author, what the PO published to everybody else."""
    return question.text if login and question.login == login else question.public_text


def published(db: Session, project: str, trial: bool = False) -> List[Question]:
    query = select(Question).where(Question.project == project, Question.trial.is_(trial), Question.published_at.is_not(None))
    return list(db.scalars(query.order_by(Question.published_at.desc(), Question.id.desc()).limit(COMPARED)))


def mine(db: Session, login: str, project: str, trial: bool = False) -> List[Question]:
    if not login:
        return []
    query = select(Question).where(Question.login == login, Question.project == project, Question.trial.is_(trial))
    return list(db.scalars(query.order_by(Question.asked_at.desc(), Question.id.desc())))


def news(db: Session, login: str, trial: bool = False) -> Dict[str, int]:
    if not login:
        return {}
    unread = or_(Question.seen_at.is_(None), Question.seen_at < Question.answered_at)
    query = select(Question.project, func.count()).where(
        Question.login == login, Question.trial.is_(trial), Question.answered_at.is_not(None), unread
    )
    return {project: int(count) for project, count in db.execute(query.group_by(Question.project))}


def read(questions: Iterable[Question], now: datetime) -> Set[int]:
    """Marks the answers read; returns the ones that were new."""
    new = set()
    for question in questions:
        if question.answered_at is not None and (question.seen_at is None or question.seen_at < question.answered_at):
            question.seen_at = now
            new.add(question.id)
    return new


def received(db: Session, projects: Sequence[str], trial: bool = False) -> Tuple[List[Question], List[Question]]:
    concerned = select(Question).where(Question.project.in_(projects), Question.trial.is_(trial))
    held = db.scalars(concerned.where(Question.answered_at.is_(None)).order_by(Question.asked_at, Question.id))
    done = db.scalars(concerned.where(Question.answered_at.is_not(None)).order_by(Question.answered_at.desc()).limit(HISTORY))
    return list(held), list(done)


def to_count(projects: Sequence[str], trial: bool = False) -> Select[int]:
    return select(func.count()).where(Question.project.in_(projects), Question.trial.is_(trial), Question.answered_at.is_(None))


def waiting(db: Session, projects: Sequence[str], trial: bool = False) -> int:
    return int(db.scalar(to_count(projects, trial)) or 0)


def reply(db: Session, user: User, question: Question, answer: str, publish: bool, public_text: str, now: datetime) -> None:
    """The answer, sent or corrected; published or not in the frequent questions, never with the name of the author."""
    if not user.may_edit(question.project):
        raise AdminError("Seul le PO de l'application répond à cette question.")
    told = clean(answer)
    if not told:
        raise AdminError("Écrivez votre réponse.")
    if len(told) > ANSWER_MAX:
        raise AdminError("La réponse tient en %d caractères au plus.", ANSWER_MAX)
    wording = clean(public_text) or question.public_text or question.text
    if len(wording) > TEXT_MAX:
        raise AdminError("La question publiée tient en %d caractères au plus.", TEXT_MAX)
    who = user.name or user.login
    if told != question.answer or question.answered_at is None:
        question.answer, question.answered_by, question.answered_at = told, who, now
    if publish:
        question.public_text = wording
        if question.published_at is None:
            question.published_at, question.published_by = now, who
    else:
        question.published_at, question.published_by = None, ""
