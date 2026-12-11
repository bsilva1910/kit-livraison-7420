"""The screens of two doors of the advent calendar: the election (11th, election.py) in the calendar itself, and « Vrai ou
faux : l'IA » (23rd, vrai_faux.py) on its own page. What they need of the application is given by app.py (Hub)."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response
from jinja2 import Environment
from markupsafe import Markup
from sqlalchemy.orm import Session

from ia_project_hub import access, avent, election, langue, vrai_faux
from ia_project_hub.access import AdminError, User

LOG = logging.getLogger(__name__)
QUIZ = "/adventcalendar/vrai-ou-faux"


@dataclass(frozen=True)
class Hub:
    """What the routes take from create_app."""

    templates: Environment
    base: str
    site: Path
    online: bool  # the demonstration on caravelio: neither vote nor answer there
    today: Callable[[], date]
    session: Callable[[], Session]
    language: Callable[[Request], str]
    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    csrf: Callable[[User], str]
    said: Callable[[Request, AdminError], str]
    refusal: Callable[..., Response]
    screen: Callable[..., Response]

    def version(self, name: str) -> str:
        path = self.site / "assets" / name
        return hashlib.sha1(path.read_bytes()).hexdigest()[:8] if path.is_file() else "0"  # noqa: S324 - not a secret


def _doors(days: Any, lang: str) -> list:
    """The number and the title of each door, in that order."""
    return [{"jour": day, "numero": avent.label(day), "titre": avent.BY_DAY[day]["en" if lang == langue.EN else "fr"][0]} for day in days]  # type: ignore[index]


def parts(hub: Hub, request: Request, user: User, day: date, preview: bool) -> Dict[str, object]:
    """What the calendar shows of the election: its section, its podium, its files; nothing before its day or online."""
    out: Dict[str, object] = {"election": "", "podium": "", "v_election": ""}
    final = election.podium_shown(day)
    if hub.online or not (election.shown(day, preview) or final):
        return out
    lang = hub.language(request)
    trial = election.trying(day)
    hearts = set()
    with hub.session() as db:
        steps = election.podium(db, day, user.login if preview else "")
        if not final:
            hearts = election.mine(db, user.login, trial)
    for step in steps:
        step["portes"] = _doors(step["portes"], lang)
    common = {"langue": lang, "base": hub.base, "apercu": preview}
    if steps:
        out["podium"] = Markup(  # noqa: S704  a template, escaped
            hub.templates.get_template("avent_podium.html").render(marches=steps, essai=not final, **common)
        )
    if not final:
        out["election"] = Markup(  # noqa: S704  a template, escaped
            hub.templates.get_template("avent_election.html").render(
                portes=_doors(election.competing(day), lang),
                miens=hearts,
                restent=election.HEARTS - len(hearts),
                coeurs=election.HEARTS,
                ouvert=election.opened(day) or trial,
                essai=trial,
                connecte=bool(user.login),
                csrf=hub.csrf(user) if user.login else "",
                se_connecter=hub.base + "/index.html",
                erreur=request.query_params.get("election_erreur", "")[:300],
                **common,
            )
        )
    if out["podium"] or out["election"]:
        out["v_election"] = hub.version("avent-jeux.css")
        out["v_election_js"] = hub.version("avent-jeux.js")
    return out


def mount(app: FastAPI, hub: Hub) -> None:
    def missing(request: Request, user: User) -> Response:
        return hub.refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")

    def back(request: Request, exc: access.AccessDenied) -> Response:
        return hub.refusal(request, hub.who(request), 403, "Action refusée", str(exc))

    @app.post("/adventcalendar/election", include_in_schema=False)
    def election_heart(
        request: Request,
        porte: int = Form(0),
        geste: str = Form(""),
        apercu: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        """Give a heart to a door, or take it back. The door is never written in the log: nobody reads a vote."""
        try:
            user = hub.checked(request, token)
        except access.AccessDenied as exc:
            return back(request, exc)
        day = hub.today()
        if hub.online or not election.shown(day, user.may_switch):
            return missing(request, user)
        told: Dict[str, str] = {"apercu": "1"} if apercu == "1" else {}
        with hub.session() as db:
            try:
                (election.take_back if geste == "reprendre" else election.give)(db, user, porte, day, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                told["election_erreur"] = hub.said(request, exc)
        query = "?" + urlencode(told) if told else ""
        return RedirectResponse("%s/adventcalendar%s#election" % (hub.base, query), status_code=303)

    def quiz_allowed(user: User) -> bool:
        return not hub.online and vrai_faux.shown(hub.today(), user.may_switch)

    @app.get(QUIZ, include_in_schema=False)
    def quiz(request: Request, vu: str = "", erreur: str = "") -> Response:
        """One statement at a time; just answered (vu), its explanation; all answered, the score."""
        user = hub.who(request)
        if not quiz_allowed(user):
            return missing(request, user)
        lang = hub.language(request)
        trial = vrai_faux.trying(hub.today())
        with hub.session() as db:
            given = vrai_faux.answers(db, user.login, trial)
            shares = vrai_faux.wrong(db, user.login) if given else {}
        order = list(vrai_faux.BY_KEY)
        left = [key for key in order if key not in given]
        shown = vu if vu in given else (left[0] if left else "")

        def line(key: str) -> Dict[str, object]:
            statement, why = vrai_faux.said(key, lang)
            out: Dict[str, object] = {"cle": key, "numero": order.index(key) + 1, "texte": statement}
            if key in given:  # nothing of the answer is written before the person gives theirs
                true = bool(vrai_faux.BY_KEY[key]["vrai"])
                out.update(vrai=true, dit=given[key], juste=given[key] == true, pourquoi=why, part=shares.get(key))
            return out

        return hub.screen(
            request,
            user,
            "Vrai ou faux : l'IA",
            "avent_vrai_faux.html",
            affirmation=line(shown) if shown else None,
            lignes=[line(key) for key in order] if not shown else [],
            total=len(order),
            repondues=len(given),
            reste=len(left),
            score=vrai_faux.score(given),
            seuil=vrai_faux.FEW,
            connecte=bool(user.login),
            essai=trial,
            erreur=erreur[:300],
            adresse=hub.base + QUIZ,
            v_avent=hub.version("avent.css"),
            v_jeux=hub.version("avent-jeux.css"),
        )

    @app.post(QUIZ, include_in_schema=False)
    def quiz_answer(
        request: Request, affirmation: str = Form(""), reponse: str = Form(""), token: str = Form("", alias="csrf")
    ) -> Response:
        try:
            user = hub.checked(request, token)
        except access.AccessDenied as exc:
            return back(request, exc)
        if not quiz_allowed(user):
            return missing(request, user)
        told = {"vu": affirmation}
        with hub.session() as db:
            try:
                vrai_faux.answer(db, user, affirmation, reponse, hub.today(), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                told = {"erreur": hub.said(request, exc)}
        return RedirectResponse("%s%s?%s" % (hub.base, QUIZ, urlencode(told)), status_code=303)

    @app.post(QUIZ + "/recommencer", include_in_schema=False)
    def quiz_restart(request: Request, token: str = Form("", alias="csrf")) -> Response:
        """A trial of the tech admin starts again; a real answer stays."""
        try:
            user = hub.checked(request, token)
        except access.AccessDenied as exc:
            return back(request, exc)
        if not quiz_allowed(user) or not vrai_faux.trying(hub.today()):
            return missing(request, user)
        with hub.session() as db:
            vrai_faux.restart(db, user)
            db.commit()
        return RedirectResponse(hub.base + QUIZ, status_code=303)
