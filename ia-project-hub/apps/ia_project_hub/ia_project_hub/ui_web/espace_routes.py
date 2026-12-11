"""The addresses of what the hub brings to every screen (espace.py): the one the other applications ask, the one its own
pages ask (as theirs do), the requests for help of the PO, the dashboard of use of the portal. Never online."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from fastapi import FastAPI, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from bnp_shared import hub, monitoring, usage
from ia_project_hub import access, avent, espace, langue, portail
from ia_project_hub.access import AdminError, User
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings

LOG = logging.getLogger("ia_project_hub")
NO_STORE = {"Cache-Control": "no-store"}
MAX_BODY = 4 * hub.MAX_BODY


@dataclass(frozen=True)
class Tools:
    """What app.py lends: its session, the person, its screens."""

    session: Callable[[], Session]
    site: Callable[[], Site]
    signed: Callable[[Request], User]
    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    screen: Callable[..., Response]
    refusal: Callable[..., Response]
    said: Callable[[Request, AdminError], str]
    language: Callable[[Request], str]
    today: Callable[[], date]
    version: str
    uses: Mapping[str, object]
    usage_page: Callable[..., Response]
    head: espace.Head


def remember_language(
    session: Callable[[], Session], signed: Callable[[Request], User], settings: Settings, request: Request, chosen: str, today: date
) -> None:
    """The language chosen in the account menu, kept for the person (door 16); nobody signed in, the browser alone."""
    try:
        user = signed(request)
    except access.SignInNeeded:
        return
    if not user.login or not espace.opened(espace.PREFERENCES, today, user.login in settings.tech_admins):
        return
    try:
        with session() as db:
            espace.prefer(db, user.login, datetime.now(), language=chosen)
            db.commit()
    except SQLAlchemyError as exc:
        LOG.warning("Language not kept: %s", type(exc).__name__)


def install(app: FastAPI, settings: Settings, tools: Tools) -> None:
    online = settings.online_links is not None
    base = settings.root_path

    def told(who: Mapping[str, str]) -> Dict[str, Any]:
        with tools.session() as db:
            try:
                found = espace.told(
                    db, tools.site(), settings.app_base_url, who, settings.tech_admins, tools.today(), datetime.now(), tools.head
                )
                db.commit()
                return found
            except SQLAlchemyError as exc:  # two tabs at once on a first visit: the next page asks again
                db.rollback()
                LOG.info("Hub part not told: %s", type(exc).__name__)
                return {}

    def did(who: Mapping[str, str], name: str, action: str, sent: Mapping[str, str], lang: str) -> Tuple[int, Dict[str, Any]]:
        with tools.session() as db:
            try:
                espace.did(db, tools.site(), who, name, action, sent, settings.tech_admins, tools.today(), datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                text = langue.t(lang, exc.text)
                return 400, {"detail": text % exc.values if exc.values else text}
            except SQLAlchemyError as exc:
                db.rollback()
                LOG.warning("Not kept (%s): %s", action, type(exc).__name__)
                return 400, {"detail": langue.t(lang, "Cette demande n'a pas pu être lue.")}
        LOG.info("%s received from %s %s", action, who["app"], who["version"])  # never the words, never the person
        return 200, {"ok": True}

    @app.post(hub.HUB_PATH, include_in_schema=False)
    async def of_application(request: Request) -> Response:
        """What another application asks or passes on for the person signed in there, at the monitoring token only."""
        if online or not monitoring.token_ok(settings, request.headers):
            return JSONResponse({"detail": "monitoring token"}, status_code=403)
        raw = await request.body()
        try:
            who, name, action, sent = espace.asked(json.loads(raw.decode("utf-8")) if len(raw) <= MAX_BODY else None)
        except (ValueError, AdminError) as exc:
            text = exc.text if isinstance(exc, AdminError) else "Cette demande n'a pas pu être lue."
            return JSONResponse({"detail": langue.t(langue.EN, text)}, status_code=400, headers=NO_STORE)
        if action == "open":
            return JSONResponse(await asyncio.to_thread(told, who), headers=NO_STORE)
        status, content = await asyncio.to_thread(did, who, name, action, sent, langue.EN)
        return JSONResponse(content, status_code=status, headers=NO_STORE)

    def here(request: Request) -> Optional[User]:
        try:
            user = tools.signed(request)
        except access.SignInNeeded:
            return None
        return user if user.login else None

    @app.get(hub.PATH, include_in_schema=False)
    def of_page(request: Request) -> Response:
        """The same for a page of the hub itself; and the language chosen on another browser, from the next page on."""
        if online:
            return Response(status_code=404)
        user = here(request)
        if user is None:
            return JSONResponse({}, headers=NO_STORE)
        usage.note(settings, user.login)
        found = told({"app": settings.app, "version": tools.version, "login": user.login})
        response = JSONResponse(found, headers=NO_STORE)
        kept = (found.get("preferences") or {}).get("language")
        if kept and kept != request.cookies.get(langue.COOKIE):
            response.set_cookie(langue.COOKIE, langue.of(kept), samesite="lax", max_age=365 * 24 * 3600)
        return response

    @app.post(hub.PATH, include_in_schema=False)
    async def from_page(request: Request) -> Response:
        if online:
            return Response(status_code=404)
        lang = tools.language(request)
        status, sent = hub.read(request.headers, await request.body())
        if status != 200:
            return JSONResponse(sent, status_code=status, headers=NO_STORE)
        user = await asyncio.to_thread(here, request)
        if user is None:
            detail = langue.t(lang, "Connexion expirée : recharger la page et recommencer.")
            return JSONResponse({"detail": detail}, status_code=403, headers=NO_STORE)
        who = {"app": settings.app, "version": tools.version, "login": user.login}
        fields = {**{k: v for k, v in sent.items() if k != "action"}, "seen": sent.get("version", ""), "env": settings.env}
        status, content = await asyncio.to_thread(did, who, user.name, sent["action"], fields, lang)
        return JSONResponse(content, status_code=status, headers=NO_STORE)

    def mine(request: Request) -> Tuple[User, Dict[str, str]]:
        """The person and the projects whose requests they read: their PO's, or all of them for the tech admin."""
        user = tools.who(request)
        projects = {k: name for k, name in tools.site().projects.items() if user.may_edit(k)}
        if online or not projects or not espace.opened(espace.HELP, tools.today(), user.is_tech_admin):
            raise access.AccessDenied("Les demandes d'aide se lisent par le PO du projet et le tech admin.")
        return user, projects

    @app.get("/aide", include_in_schema=False)
    def help_page(request: Request) -> Response:
        try:
            user, projects = mine(request)
        except access.AccessDenied as exc:
            return tools.refusal(request, tools.who(request), 403, "Accès réservé", str(exc))
        trials = user.is_tech_admin
        with tools.session() as db:
            found = espace.requests(db, list(projects), trials)
        english = tools.language(request) == langue.EN
        return tools.screen(
            request,
            user,
            "Demandes d'aide",
            "aide.html",
            demandes=found,
            projets=projects,
            sortes=espace.KINDS,
            apercu=not avent.revealed(espace.HELP, tools.today()),
            moment=lambda when: portail.moment(when, english),
        )

    @app.post("/aide/{number}", include_in_schema=False)
    def help_settle(request: Request, number: int, token: str = Form("", alias="csrf")) -> Response:
        try:
            tools.checked(request, token)
            user, projects = mine(request)
            with tools.session() as db:
                espace.settle(db, number, list(projects), user.name or user.login, datetime.now())
                db.commit()
        except access.AccessDenied as exc:
            return tools.refusal(request, tools.who(request), 403, "Action refusée", str(exc))
        except AdminError as exc:
            return tools.refusal(request, tools.who(request), 404, "Page introuvable", exc.text)
        return RedirectResponse(base + "/aide", status_code=303)

    @app.get("/portal/usage", include_in_schema=False)
    def use_of_applications(request: Request) -> Response:
        """The dashboard of use of the portal (door 21): open like the portal, from its day on; figures only."""
        try:
            user: Optional[User] = tools.who(request)
        except access.SignInNeeded:
            user = None
        if online or not espace.opened(espace.USAGE, tools.today(), user is not None and user.is_tech_admin):
            return Response(status_code=404)
        return tools.usage_page(request, user, lambda key: espace.figures(tools.uses.get(key)))
