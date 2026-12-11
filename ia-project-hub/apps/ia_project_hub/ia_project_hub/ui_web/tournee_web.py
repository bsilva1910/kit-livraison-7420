"""The routes of the delivery round (tournee.py): its page, the start of a game, its score. Registered by app.py, which
lends what its own screens use."""

from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Dict, Tuple

from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, Response
from jinja2 import Environment
from markupsafe import Markup
from sqlalchemy.orm import Session

from ia_project_hub import access, avent, langue, portail, tournee
from ia_project_hub.access import AdminError, User
from ia_project_hub.settings import Settings

LOG = logging.getLogger(__name__)

# What tournee.js says, in French (English in langue.EN_TEXTES)
TEXTS: Dict[str, str] = {
    "atelier": "L'atelier",
    "charge": "Traîneau chargé",
    "serie": "Tournée complète !",
    "eteinte": "Une bougie s'est éteinte",
    "renard": "Un renard a pris un colis !",
    "vide": "Aucun vœu",
    "aube": "L'aube se lève",
    "livraisons": "%d livraisons",
    "livraison": "%d livraison",
    "record": "Votre meilleur score !",
    "meilleur": "Votre meilleur score : %d",
    "place": "Place %d sur %d.",
    "perdu": "Votre score n'a pas pu être enregistré.",
    "envoi": "Enregistrement du score...",
    "reste": "%d s de bougie",
    "trajet": "%d s de trajet",
    "cadeau0": "paquet rouge, étoile",
    "cadeau1": "paquet or, cœur",
    "cadeau2": "paquet vert, sapin",
    "a_bord": "à bord",
    "calme": "Version calme",
    "depart": "Choisissez une maison ou l'atelier.",
    "sans_score": "Choisissez qui vous êtes dans le menu du compte pour entrer au classement.",
    "rejouer": "Rejouer",
    "partir": "Partir en tournée",
}


def register(
    app: FastAPI,
    *,
    settings: Settings,
    site: Path,
    base: str,
    templates: Environment,
    session: Callable[[], Session],
    who: Callable[[Request], User],
    checked: Callable[[Request, str], User],
    csrf: Callable[[User], str],
    language: Callable[[Request], str],
    said: Callable[[Request, AdminError], str],
    refusal: Callable[..., Response],
    frame: Callable[[Request, User, str, str], Tuple[str, str]],
    finish: Callable[[str, User, str], Response],
    today: Callable[[], date],
    fingerprint: Callable[[Path], str],
) -> None:
    """frame: the head and the header of the hub, for a title; finish: the page as the hub serves it."""

    def open_to(user: User) -> bool:
        return settings.online_links is None and tournee.shown(today(), user.may_switch)

    def lines(db: Session, login: str) -> Dict[str, object]:
        found = tournee.ranking(db, login, tournee.trying(today()))
        return {
            "classement": [{"place": x.place, "nom": x.name, "score": x.score, "calme": x.calm, "moi": x.mine} for x in found.first],
            "moi": {"place": found.mine.place, "nom": found.mine.name, "score": found.mine.score, "calme": found.mine.calm}
            if found.mine
            else None,
            "joueurs": found.players,
        }

    def refused(request: Request, status: int, text: str) -> JSONResponse:
        return JSONResponse({"ok": False, "raison": langue.t(language(request), text)}, status_code=status)

    @app.get(tournee.PATH, include_in_schema=False)
    def tour_page(request: Request) -> Response:
        """The game and its ranking, from its day; a tech admin before, in preview; never online."""
        user = who(request)
        if not open_to(user):
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang = language(request)
        title = langue.t(lang, "La tournée des livraisons")
        head, bar = frame(request, user, lang, title)
        sheets = "".join(
            '<link rel="stylesheet" href="%s/assets/%s?v=%s">' % (base, name, fingerprint(site / "assets" / name))
            for name in ("avent.css", "tournee.css")
        )
        with session() as db:
            ranked = lines(db, user.login)
        body = templates.get_template("tournee.html").render(
            base=base,
            langue=lang,
            head=Markup(head.replace("</head>", sheets + "</head>", 1)),  # noqa: S704  written by build.py
            entete=Markup(bar),  # noqa: S704  written by build.py and the templates
            titre=title,
            regles=tournee.rules(),
            noms=[langue.t(lang, name) for name, _x, _y in tournee.HOUSES],
            textes={key: langue.t(lang, text) for key, text in TEXTS.items()},
            connecte=bool(user.login),
            csrf=csrf(user) if user.login else "",
            apercu=tournee.trying(today()),
            ouverture=portail.day(datetime(avent.YEAR, avent.MONTH, tournee.DAY), lang == langue.EN),
            premiers=tournee.FIRST,
            hub=base + "/index.html",
            calendrier=base + "/adventcalendar" + ("?apercu=1" if tournee.trying(today()) else ""),
            v_js=fingerprint(site / "assets" / "tournee.js"),
            **ranked,
        )
        return finish(body, user, lang)

    def player(request: Request, token: str) -> User:
        user = checked(request, token)
        if not user.login:
            raise access.AccessDenied("Connectez-vous pour garder votre score.")
        return user

    @app.post(tournee.PATH + "/depart", include_in_schema=False)
    def tour_start(request: Request, calme: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """A game starts: its ticket, that its score will have to carry."""
        try:
            user = player(request, token)
        except access.AccessDenied as exc:
            return refused(request, 403, str(exc))
        if not open_to(user):
            return refused(request, 404, "Cette page n'existe pas.")
        told = tournee.ticket(settings.secret_key, user.login, calme == "1", datetime.now().timestamp())
        return JSONResponse({"ok": True, "billet": told})

    @app.post(tournee.PATH + "/score", include_in_schema=False)
    def tour_score(request: Request, billet: str = Form(""), journal: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """The journal of a game: its score counted here, kept if it is the best of its player; the ranking after it."""
        try:
            user = player(request, token)
        except access.AccessDenied as exc:
            return refused(request, 403, str(exc))
        if not open_to(user):
            return refused(request, 404, "Cette page n'existe pas.")
        with session() as db:
            try:
                kept = tournee.keep(db, user, settings.secret_key, billet, journal, today(), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                LOG.info("Delivery round: a game of %s not kept", user.login)
                return JSONResponse({"ok": False, "raison": said(request, exc)}, status_code=422)
            ranked = lines(db, user.login)
        LOG.info("Delivery round: %d points by %s", kept.score, user.login)
        return JSONResponse({"ok": True, "score": kept.score, "record": kept.record, "meilleur": kept.best, **ranked})
