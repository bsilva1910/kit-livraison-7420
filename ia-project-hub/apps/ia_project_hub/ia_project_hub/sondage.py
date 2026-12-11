"""The survey of the month (Bruno, 03/12/2026: « une fois par mois, sur les 5 premiers jours du mois, à chaque connexion,
un petit sondage très rapide, 2-3 questions avec des étoiles, et un champ libre », « un petit compte-rendu des avis
mensuels »).

During the first five days of each month (in December 2026, from the 8th to the 12th: the 8th door of the advent
calendar opens it) it opens by itself, at most once a day, for a person signed in who has not answered, on
the home page of the hub and on the CTO Office Portal. « Répondre plus tard » offers it again the next day, closing it
puts it away until the next month (Bruno, 03/12/2026). It asks three questions in stars and a word if one likes. One answer per
person and per month, kept as given. Outside those days a tech admin tries it (?sondage=1): a trial, never counted.

    opened     whether the survey is open that day
    answered   whether that person has answered this month
    waited     whether it is to be offered: open, not answered, neither closed nor put off to the next day
    put_off    keep what the person chose instead of answering: LATER or CLOSED
    answer     keep an answer
    months     the report: for each month, how many answered and the average of each question, in one query
    answers    the answers of a month, the newest first
    asked      the survey passed on by another application (bnp_shared.survey), for the person signed in there
    by_source  the report of a month by application
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Mapping, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ia_project_hub import avent, langue
from ia_project_hub.access import AdminError, User, person
from ia_project_hub.models import SurveyAnswer, SurveyChoice

START = date(avent.YEAR, avent.MONTH, 8)
DAYS = 5
WORD_MAX = 500
STARS = 5
OFFERED = 24 * 3600  # seconds: the cookie holds the day it was offered, once a day and not at every page
LATER, CLOSED = "later", "closed"
COOKIE = "ia_project_hub_sondage"

# The questions, in French (English in langue.EN_TEXTES): their column, the question, its short name in the report
QUESTIONS: Tuple[Tuple[str, str, str], ...] = (
    ("overall", "Êtes-vous content de nos applications ?", "Satisfaction"),
    ("easy", "Sont-elles faciles à utiliser ?", "Facilité"),
    ("useful", "Vous font-elles gagner du temps ?", "Gain de temps"),
)


def window(today: date) -> Tuple[date, date]:
    """The first and last days of the survey of that month."""
    first = START if (today.year, today.month) == (START.year, START.month) else today.replace(day=1)
    return first, first.replace(day=first.day + DAYS - 1)


def opened(today: date) -> bool:
    first, last = window(today)
    return today >= START and first <= today <= last


def month_of(today: date) -> str:
    return "%04d-%02d" % (today.year, today.month)


def answered(db: Session, login: str, today: date) -> bool:
    query = select(SurveyAnswer.id).where(SurveyAnswer.login == login, SurveyAnswer.month == month_of(today), SurveyAnswer.trial.is_(False))
    return db.scalars(query).first() is not None


def _choice(db: Session, login: str, today: date) -> Optional[SurveyChoice]:
    return db.scalars(select(SurveyChoice).where(SurveyChoice.month == month_of(today), SurveyChoice.login == login)).first()


def waited(db: Session, login: str, today: date) -> bool:
    if not opened(today) or answered(db, login, today):
        return False
    found = _choice(db, login, today)
    return found is None or (found.choice == LATER and found.chosen_on < today)


def put_off(db: Session, login: str, choice: str, today: date) -> None:
    if choice not in (LATER, CLOSED) or not login or not opened(today):
        raise AdminError("Le sondage est fermé.")
    found = _choice(db, login, today)
    if found is None:
        found = SurveyChoice(month=month_of(today), login=login)
        db.add(found)
    found.choice, found.chosen_on = choice, today
    db.flush()


def answer(db: Session, user: User, stars: Mapping[str, object], word: str, today: date, now: datetime, source: str = "") -> SurveyAnswer:
    """What the form said is checked here; the word is kept as typed (escaped when shown), its spaces folded."""
    if not user.login:
        raise AdminError("Connectez-vous pour répondre au sondage.")
    trial = not opened(today)
    if not trial and answered(db, user.login, today):
        raise AdminError("Vous avez déjà répondu au sondage de ce mois.")
    given: Dict[str, int] = {}
    for key, _question, _short in QUESTIONS:
        text = str(stars.get(key, ""))
        if text not in [str(n) for n in range(1, STARS + 1)]:
            raise AdminError("Donnez une note à chaque question.")
        given[key] = int(text)
    word = " ".join(word.split())
    if len(word) > WORD_MAX:
        raise AdminError("Votre message tient en %d caractères au plus.", WORD_MAX)
    month = month_of(today)
    found = None
    if trial:  # a trial replaces the one before
        query = select(SurveyAnswer).where(SurveyAnswer.login == user.login, SurveyAnswer.month == month, SurveyAnswer.trial.is_(True))
        found = db.scalars(query).first()
    if found is None:
        found = SurveyAnswer(month=month, login=user.login, trial=trial)
        db.add(found)
    found.name, found.word, found.answered_at, found.source = user.name or user.login, word, now, source
    found.overall, found.easy, found.useful = given["overall"], given["easy"], given["useful"]
    db.flush()
    return found


def months(db: Session) -> List[Dict[str, object]]:
    """The newest month first: {"mois", "reponses", "moyennes" {question: average}, "ecarts" {question: with the month
    before in the list, None without one}}."""
    columns = [getattr(SurveyAnswer, key) for key, _question, _short in QUESTIONS]
    query = (
        select(SurveyAnswer.month, func.count(SurveyAnswer.id), *[func.avg(column) for column in columns])
        .where(SurveyAnswer.trial.is_(False))
        .group_by(SurveyAnswer.month)
        .order_by(SurveyAnswer.month)
    )
    out: List[Dict[str, object]] = []
    before: Dict[str, float] = {}
    for row in db.execute(query):
        averages = {question[0]: round(float(value), 1) for question, value in zip(QUESTIONS, row[2:], strict=True)}
        gaps = {key: round(value - before[key], 1) if before else None for key, value in averages.items()}
        out.insert(0, {"mois": row[0], "reponses": row[1], "moyennes": averages, "ecarts": gaps})
        before = averages
    return out


def answers(db: Session, month: str) -> List[SurveyAnswer]:
    query = select(SurveyAnswer).where(SurveyAnswer.month == month, SurveyAnswer.trial.is_(False))
    return list(db.scalars(query.order_by(SurveyAnswer.answered_at.desc(), SurveyAnswer.id.desc())))


APP_MAX = 60
FIELD_MAX = 200


def asked(db: Session, body: object, today: date, now: datetime) -> Tuple[Dict[str, object], bool]:
    """What an application passes on for a person signed in there (bnp_shared.survey, at the monitoring token): "status",
    the survey for them or {"open": False}; "answer", their answer, kept with the application;
    "later" or "closed", what they chose instead. The second value says
    whether an answer was kept. Never a trial. In English, like the screens of the applications."""
    if not isinstance(body, dict):
        raise AdminError("Le sondage est fermé.")
    action, login, name, app = (body.get(k, "") for k in ("action", "login", "name", "app"))
    texts = (action, login, name, app)
    if not all(isinstance(x, str) and len(x) <= FIELD_MAX for x in texts) or not login.strip() or len(app) > APP_MAX:
        raise AdminError("Le sondage est fermé.")
    user = person(login, name)
    if action in (LATER, CLOSED):
        put_off(db, user.login, action, today)
        return {"ok": True}, False
    if action == "status":
        if not waited(db, user.login, today):
            return {"open": False}, False
        questions = [{"key": key, "label": langue.t(langue.EN, question)} for key, question, _short in QUESTIONS]
        return {"open": True, "month": month_of(today), "questions": questions, "stars": STARS, "word_max": WORD_MAX}, False
    if action != "answer" or not opened(today):
        raise AdminError("Le sondage est fermé.")
    stars, word = body.get("stars"), body.get("word", "")
    if not isinstance(stars, dict) or not isinstance(word, str):
        raise AdminError("Donnez une note à chaque question.")
    answer(db, user, stars, word, today, now, app)
    return {"ok": True}, True


def by_source(db: Session, month: str) -> List[Dict[str, object]]:
    """The answers of a month by the application they were given in, the most numerous first: {"source", "reponses",
    "moyennes"}, in one query."""
    columns = [getattr(SurveyAnswer, key) for key, _question, _short in QUESTIONS]
    count = func.count(SurveyAnswer.id)
    query = (
        select(SurveyAnswer.source, count, *[func.avg(column) for column in columns])
        .where(SurveyAnswer.trial.is_(False), SurveyAnswer.month == month)
        .group_by(SurveyAnswer.source)
        .order_by(count.desc(), SurveyAnswer.source)
    )
    return [
        {
            "source": row[0],
            "reponses": row[1],
            "moyennes": {question[0]: round(float(value), 1) for question, value in zip(QUESTIONS, row[2:], strict=True)},
        }
        for row in db.execute(query)
    ]
