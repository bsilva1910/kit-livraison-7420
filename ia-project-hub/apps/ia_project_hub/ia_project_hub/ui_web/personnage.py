"""The screens of the Christmas character (door 9 of the advent calendar, avatars.py): the quiz and its result, the head
adopted or taken off, the eight drawings, and what the account menu shows of them. app.py gives what they need."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Dict, Optional
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ia_project_hub import access, avatars
from ia_project_hub.access import AdminError, User

LOG = logging.getLogger("ia_project_hub.web")
PATH = "/adventcalendar/personnage"


@dataclass(frozen=True)
class Hub:
    """What the routes need of create_app."""

    base: str
    site: Path
    online: bool
    today: Callable[[], date]
    session: Callable[[], Session]
    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    language: Callable[[Request], str]
    said: Callable[[Request, AdminError], str]
    refusal: Callable[..., HTMLResponse]
    back_to: Callable[[str], str]
    page: Callable[..., Response]  # (request, user, title, template, **values): a page in the world of the calendar

    def shown(self, user: User) -> bool:
        return not self.online and avatars.shown(self.today(), user.may_switch)

    def badge(self, request: Request, user: User) -> Optional[Dict[str, object]]:
        """What the account menu shows: the head worn (empty: the initials) and whether the quiz was taken. None when
        the door is not open for that person. One query, once per page."""
        if not user.login or not self.shown(user):
            return None
        with self.session() as db:
            found = avatars.mine(db, user.login, avatars.trying(self.today()))
            head = found.head if found is not None and found.head in avatars.HEADS else ""
            return {"tete": head, "fait": found is not None, "quiz": self.base + PATH}


def routes(app: FastAPI, hub: Hub) -> None:
    def back(**told: str) -> RedirectResponse:
        return RedirectResponse("%s%s%s" % (hub.base, PATH, "?" + urlencode(told) if told else ""), status_code=303)

    def absent(request: Request, user: User) -> Response:
        return hub.refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")

    @app.get("/avatars/{key}.svg", include_in_schema=False)
    def head_drawing(key: str) -> Response:
        """A head, open without signing in like the logos: the badge of every page shows it."""
        drawing = avatars.svg(hub.site, key)
        if not drawing:
            return Response(status_code=404)
        return Response(drawing, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})

    @app.get(PATH, include_in_schema=False)
    def character_page(request: Request) -> Response:
        user = hub.who(request)
        if not hub.shown(user):
            return absent(request, user)
        trial = avatars.trying(hub.today())
        with hub.session() as db:
            found = avatars.mine(db, user.login, trial)
            result = found.character if found is not None and found.character in avatars.HEADS else ""
            worn = found.head if found is not None else ""
            asked = not result or request.query_params.get("refaire") == "1"
            team = {} if asked else avatars.spread(db, trial)
        lang = hub.language(request)
        return hub.page(
            request,
            user,
            "Votre personnage de Noël",
            "personnage.html",
            questions=avatars.QUESTIONS,
            tetes=avatars.HEADS,
            dit=lambda text: avatars.said_in(lang, text),
            refaire=asked,
            resultat=result,
            portee=worn,
            equipe=team,
            participants=sum(team.values()),
            essai=trial,
            erreur=request.query_params.get("erreur", "")[:300],
            message=request.query_params.get("etat", ""),
        )

    @app.post(PATH, include_in_schema=False)
    def character_answer(
        request: Request,
        q1: int = Form(-1),
        q2: int = Form(-1),
        q3: int = Form(-1),
        q4: int = Form(-1),
        q5: int = Form(-1),
        q6: int = Form(-1),
        token: str = Form("", alias="csrf"),
    ) -> Response:
        """The six answers; nothing of them is kept nor written in the log."""
        return change(
            request,
            token,
            lambda db, user, trial: avatars.answer(db, user, (q1, q2, q3, q4, q5, q6), datetime.now(), trial),
            "quiz taken",
            lambda: back(),
            refaire="1",
        )

    def change(
        request: Request, token: str, act: Callable[[Session, User, bool], object], label: str, done: Callable[[], Response], **failed: str
    ) -> Response:
        try:
            user = hub.checked(request, token)
        except access.AccessDenied as exc:
            return hub.refusal(request, hub.who(request), 403, "Action refusée", str(exc))
        if not hub.shown(user):
            return absent(request, user)
        with hub.session() as db:
            try:
                act(db, user, avatars.trying(hub.today()))
                db.commit()
            except AdminError as exc:
                db.rollback()
                return back(erreur=hub.said(request, exc), **failed)
        LOG.info("Christmas character: %s by %s", label, user.login)
        return done()

    @app.post(PATH + "/adopter", include_in_schema=False)
    def character_adopt(request: Request, token: str = Form("", alias="csrf")) -> Response:
        return change(
            request,
            token,
            lambda db, user, trial: avatars.adopt(db, user, datetime.now(), trial),
            "head adopted",
            lambda: back(etat="adoptee"),
        )

    @app.post(PATH + "/initiales", include_in_schema=False)
    def character_initials(request: Request, retour: str = Form(""), token: str = Form("", alias="csrf")) -> Response:
        """Back to the initials, from the account menu of any page: back to that page."""
        return change(
            request,
            token,
            lambda db, user, trial: avatars.initials(db, user, trial),
            "back to the initials",
            lambda: RedirectResponse(hub.back_to(retour), status_code=303),
        )
