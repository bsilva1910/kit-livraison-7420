"""The screen of the idea box of the CTO Office Portal (idees.py, the 7th door of the advent calendar): its routes,
added by app.py, which lends what it knows (Hub)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Dict, List, Mapping, Optional, Set
from urllib.parse import parse_qsl, urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from ia_project_hub import access, idees, langue, portail
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Idea

LOG = logging.getLogger("ia_project_hub.idees")
PATH = "/portal/idees"
TINTS = 6  # the colours of the balls, one per application in turn (idees.css, .idee-teinte-<n>); 0 = a new application
TRANSVERSE_TINT = 7


@dataclass(frozen=True)
class Hub:
    """What the application lends to the screen."""

    session: Callable[[], Session]
    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    refusal: Callable[..., Response]
    said: Callable[[Request, AdminError], str]
    language: Callable[[Request], str]
    csrf: Callable[[User], str]
    today: Callable[[], date]
    apps: Callable[[Request], Dict[str, str]]  # the applications of the portal, key -> name
    names: Callable[[Request], Mapping[str, str]]  # every project, for an idea whose application left the portal
    users_view: Callable[[Request, User], bool]  # a tech admin looking at the portal as the users do
    page: Callable[..., Response]  # request, user, title, template, status, values -> a page of the portal
    base: str
    online: bool


def open_to(hub: Hub, request: Request, user: User) -> bool:
    """From the 7th for everybody, before for the tech admin alone (not in the view of the users); never online."""
    preview = user.is_tech_admin and not hub.users_view(request, user)
    return not hub.online and idees.shown(hub.today(), preview)


def add(app: FastAPI, hub: Hub) -> None:
    def shown(
        request: Request, user: User, wanted: idees.Asked, number: int = 0, status: int = 200, form: Optional[Mapping[str, str]] = None
    ) -> Response:
        lang, trial = hub.language(request), idees.trying(hub.today())
        english = lang == langue.EN
        ideas: List[Idea] = []
        counts: Dict[int, int] = {}
        mine: Set[int] = set()
        if user.login:  # read by the people signed in, in three queries whatever their number
            with hub.session() as db:
                ideas = idees.live(db, trial)
                counts, mine = idees.supports(db, user.login)
        apps, names = hub.apps(request), hub.names(request)
        listed = list(apps) + [key for key in dict.fromkeys(i.project for i in ideas) if key not in (*apps, "", idees.TRANSVERSE)]
        tints = {key: rank % TINTS + 1 for rank, key in enumerate(listed)}
        tints[idees.TRANSVERSE] = TRANSVERSE_TINT
        themes = {idees.TRANSVERSE: langue.t(lang, "Toutes les applications"), "": langue.t(lang, "Nouvelle application")}
        found = idees.ordered(ideas, counts, wanted)
        on_page, page, pages = idees.page_of(found, wanted, number)

        def named(project: str) -> str:
            return themes[project] if project in themes else names.get(project, project)

        def card(idea: Idea) -> Dict[str, object]:
            label, tone = idees.STATES.get(idea.state, ("Sans réponse", "warning"))
            return {
                "id": idea.id,
                "phrase": idea.sentence,
                "pourquoi": idea.why,
                "appli": idea.project or idees.NEW,
                "appli_nom": named(idea.project),
                "teinte": tints.get(idea.project, 0),
                "auteur": idea.name,
                "le": portail.day(idea.dropped_at, english),
                "modifiee": portail.day(idea.changed_at, english) if idea.changed_at else "",
                "soutiens": counts.get(idea.id, 0),
                "soutenue": idea.id in mine,
                "mienne": idees.is_mine(user, idea),
                "retirable": idees.is_mine(user, idea) or user.is_tech_admin,
                "repond": idees.may_answer(user, idea),
                "etat": idea.state,
                "etat_nom": langue.t(lang, label),
                "etat_ton": tone,
                "reponse": idea.answer,
                "repondu_par": idea.answered_by,
                "repondu_le": portail.day(idea.answered_at, english) if idea.answered_at else "",
            }

        link = hub.base + PATH
        places = idees.balls([i.id for i in ideas])
        kept = {i.id for i in found}
        used = {i.project for i in ideas}
        return hub.page(
            request,
            user,
            langue.t(lang, "La boîte à idées"),
            "portail_idees.html",
            status,
            connecte=bool(user.login),
            csrf=hub.csrf(user) if user.login else "",
            apercu=trial,
            ouverture=portail.day(datetime(2026, 12, idees.DAY), english),
            lien=link,
            total=len(ideas),
            trouvees=len(found),
            idees=[card(i) for i in on_page],
            arbre=idees.tree(),
            boules=[
                {
                    "id": i.id,
                    "x": places[i.id][0],
                    "y": places[i.id][1],
                    "r": places[i.id][2],
                    "phrase": i.sentence,
                    "auteur": i.name,
                    "teinte": tints.get(i.project, 0),
                    "cachee": i.id not in kept,
                }
                for i in ideas
                if i.id in places
            ],
            legende=[(named(key), tints.get(key, 0), key or idees.NEW) for key in (*listed, idees.TRANSVERSE, "") if key in used],
            posee=number if request.query_params.get("fait") == "deposee" else 0,
            visee=number,
            vu=wanted,
            requete=urlencode(wanted.query),
            page=page,
            pages=pages,
            adresse=lambda **more: link + "?" + urlencode({**wanted.query, **more}),
            applis=apps,
            filtres_applis={key: names.get(key, key) for key in listed},
            etats=idees.STATES,
            nouvelle=idees.NEW,
            transverse=idees.TRANSVERSE,
            attente=idees.WAITING,
            saisie=form or {},
            message=langue.t(lang, MESSAGES[request.query_params["fait"]]) if request.query_params.get("fait") in MESSAGES else "",
            maxi={"phrase": idees.SENTENCE_MAX, "pourquoi": idees.WHY_MAX, "reponse": idees.ANSWER_MAX},
        )

    def done(
        request: Request, token: str, retour: str, form: Dict[str, str], act: Callable[[Session, User, datetime, bool], int], told: str
    ) -> Response:
        """What somebody does, then the idea it is about, with the same filters; a refusal on the page, with what was
        typed. The texts are never written in the log."""
        try:
            user = hub.checked(request, token)
        except access.AccessDenied as exc:
            return hub.refusal(request, hub.who(request), 403, "Action refusée", str(exc))
        if not open_to(hub, request, user):
            return hub.refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        wanted = idees.asked(dict(parse_qsl(retour[:1000])))
        with hub.session() as db:
            try:
                number = act(db, user, datetime.now(), idees.trying(hub.today()))
                db.commit()
            except access.AccessDenied as exc:
                db.rollback()
                return hub.refusal(request, user, 403, "Action refusée", str(exc))
            except AdminError as exc:
                db.rollback()
                form["erreur"] = hub.said(request, exc)
                return shown(request, user, wanted, int(form.get("idee", "0")), 400, form)
        LOG.info("Idea box: %s by %s (idea %s)", told, user.login, number or form.get("idee"))
        query = {**wanted.query, **({"fait": told} if told else {}), **({"idee": str(number)} if number else {})}
        anchor = "#idee-%d" % number if number else ""
        return RedirectResponse("%s%s?%s%s" % (hub.base, PATH, urlencode(query), anchor), status_code=303)

    @app.get(PATH, include_in_schema=False)
    def idea_box(request: Request, idee: str = "") -> Response:
        """The tree, its parcels and the ideas. With the SSO, nobody signed in is sent to it."""
        user = hub.who(request)
        if not open_to(hub, request, user):
            return hub.refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        number = int(idee) if idee.isascii() and idee.isdigit() and len(idee) < 10 else 0
        return shown(request, user, idees.asked(request.query_params), number)

    @app.post(PATH, include_in_schema=False)
    def idea_drop(
        request: Request,
        phrase: str = Form(""),
        pourquoi: str = Form(""),
        appli: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        form = {"fenetre": "deposer", "phrase": phrase, "pourquoi": pourquoi, "appli": appli}
        apps = hub.apps(request)
        # dropped: shown whatever the filters were
        return done(request, token, "", form, lambda db, u, now, t: idees.drop(db, u, appli, phrase, pourquoi, apps, now, t).id, "deposee")

    @app.post(PATH + "/{number}/modifier", include_in_schema=False)
    def idea_change(
        request: Request,
        number: int,
        phrase: str = Form(""),
        pourquoi: str = Form(""),
        appli: str = Form(""),
        retour: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        form = {"fenetre": "modifier", "idee": str(number), "phrase": phrase, "pourquoi": pourquoi, "appli": appli}
        apps = hub.apps(request)

        def act(db: Session, user: User, now: datetime, trial: bool) -> int:
            return idees.change(db, user, number, appli, phrase, pourquoi, apps, now, trial).id

        return done(request, token, retour, form, act, "modifiee")

    @app.post(PATH + "/{number}/retirer", include_in_schema=False)
    def idea_remove(request: Request, number: int, retour: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        def act(db: Session, user: User, now: datetime, trial: bool) -> int:
            idees.remove(db, user, number, now, trial)
            return 0

        return done(request, token, retour, {"idee": str(number)}, act, "retiree")

    @app.post(PATH + "/{number}/soutenir", include_in_schema=False)
    def idea_support(request: Request, number: int, retour: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        def act(db: Session, user: User, now: datetime, trial: bool) -> int:
            idees.support(db, user, number, now, trial)
            return number

        return done(request, token, retour, {"idee": str(number)}, act, "soutien")

    @app.post(PATH + "/{number}/repondre", include_in_schema=False)
    def idea_answer(
        request: Request,
        number: int,
        etat: str = Form(""),
        reponse: str = Form(""),
        retour: str = Form(""),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        form = {"fenetre": "repondre", "idee": str(number), "etat": etat, "reponse": reponse}

        def act(db: Session, user: User, now: datetime, trial: bool) -> int:
            return idees.answer(db, user, number, etat, reponse, now, trial).id

        return done(request, token, retour, form, act, "repondue")


MESSAGES = {
    "deposee": "Votre idée est accrochée au sapin. Merci !",
    "modifiee": "Votre idée est modifiée.",
    "retiree": "L'idée est retirée.",
    "repondue": "Votre réponse est enregistrée.",
}
