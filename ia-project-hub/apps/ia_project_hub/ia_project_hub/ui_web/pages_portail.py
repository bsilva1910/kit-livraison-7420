"""Two pages of the CTO Office Portal: What's new (journal.py, 17 December 2026) and AI at the bank (outils_ia.py, 18
December), with the screen of the tech admin for the second. Both pages are for the people signed in (the SSO, or View
as), from their day; before, the tech admin alone, in preview. Never online. register() is called once by create_app,
with what the pages of the portal share."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response

from ia_project_hub import access, avent, journal, langue, outils_ia, portail, vitrine
from ia_project_hub.access import AdminError, User
from ia_project_hub.settings import Settings

LOG = logging.getLogger(__name__)
PAGES = {"nouveautes": (journal, "Quoi de neuf ?"), "ia": (outils_ia, "L'IA à la banque")}


def visible(page: str, settings: Settings, user: Optional[User], today: date, users_view: bool) -> bool:
    tech = user is not None and user.is_tech_admin and not users_view
    return settings.online_links is None and PAGES[page][0].shown(today, tech)


def to_come(today: date) -> bool:
    """Something of these pages is still hidden from the users (the switch of the tech admin)."""
    return not all(module.shown(today) for module, _ in PAGES.values())


def register(
    app: FastAPI,
    settings: Settings,
    site: Path,
    *,
    base: str,
    session: Callable[[], Any],
    today: Callable[[], date],
    who: Callable[[Request], User],
    checked: Callable[[Request, str], User],
    language: Callable[[Request], str],
    said: Callable[[Request, AdminError], str],
    refusal: Callable[..., Response],
    screen: Callable[..., Response],
    users_view: Callable[[Request, Optional[User]], bool],
    apps_of: Callable[[str], List[vitrine.App]],
    page_of: Callable[..., Response],
    models_on: Mapping[str, bool],
) -> None:
    def opened(request: Request, page: str) -> Optional[User]:
        """The person when the page shows to them; None otherwise. With the SSO, nobody signed in is sent to it."""
        user = who(request)
        return user if visible(page, settings, user, today(), users_view(request, user)) else None

    def preview(page: str, lang: str) -> str:
        """« visible de tous le 17 décembre 2026 », while it is not."""
        module = PAGES[page][0]
        if module.shown(today()):
            return ""
        return portail.day(datetime(avent.YEAR, avent.MONTH, module.DAY), lang == langue.EN)

    @app.get(journal.PATH, include_in_schema=False)
    def whats_new(request: Request, appli: str = "") -> Response:
        user = opened(request, "nouveautes")
        if user is None:
            return Response(status_code=404)
        lang = language(request)
        apps = apps_of(lang)
        keys = [str(a["cle"]) for a in apps]
        chosen = appli if appli in keys else ""
        with session() as db:
            entries = journal.entries(db, site, [chosen] if chosen else keys, lang)
        return page_of(
            request,
            user,
            "portail_nouveautes.html",
            langue.t(lang, "Quoi de neuf ?"),
            journal.PATH,
            apps=apps,
            par_cle={str(a["cle"]): a for a in apps},
            appli=chosen,
            entrees=entries,
            apercu=preview("nouveautes", lang),
            jour=lambda d: portail.day(datetime(d.year, d.month, d.day), lang == langue.EN),
        )

    @app.get(outils_ia.PATH, include_in_schema=False)
    def bank_ai(request: Request, besoin: str = "") -> Response:
        user = opened(request, "ia")
        if user is None:
            return Response(status_code=404)
        lang = language(request)
        need = besoin if besoin in outils_ia.NEEDS else ""
        with session() as db:
            every = outils_ia.tools(db)
            rules = outils_ia.rules(db)
            using = outils_ia.applications(db, apps_of(lang), models_on, lang)
        return page_of(
            request,
            user,
            "portail_ia.html",
            langue.t(lang, "L'IA à la banque"),
            outils_ia.PATH,
            outils=[x for x in every if not need or need in outils_ia.needs_of(x)],
            total=len(every),
            besoin=need,
            besoins={k: v for k, v in outils_ia.NEEDS.items() if any(k in outils_ia.needs_of(x) for x in every)},
            noms_besoins=outils_ia.NEEDS,
            besoins_de=outils_ia.needs_of,
            champs=outils_ia.FIELDS,
            dit=lambda row, field: outils_ia.text(row, field, lang),
            regles=rules,
            applis_ia=using,
            apercu=preview("ia", lang),
        )

    # The screen of the tech admin --------------------------------------------------------------------------------------

    def keeper(request: Request, token: Optional[str] = None) -> User:
        user = who(request) if token is None else checked(request, token)
        if not user.is_tech_admin:
            raise access.AccessDenied("L'écran est réservé au tech admin.")
        return user

    def admin_screen(
        request: Request, user: User, edition: Optional[Dict[str, Any]] = None, message: str = "", erreur: str = ""
    ) -> Response:
        lang = language(request)
        with session() as db:
            tools, rules, notes = outils_ia.tools(db), outils_ia.rules(db), outils_ia.app_notes(db)
        named = {str(a["cle"]): str(a["nom"]) for a in apps_of(lang)}
        return screen(
            request,
            user,
            "L'IA à la banque",
            "ia_admin.html",
            outils=tools,
            regles=rules,
            notes=notes,
            applis=named,
            besoins=outils_ia.NEEDS,
            besoins_de=outils_ia.needs_of,
            champs=outils_ia.FIELDS,
            dit=lambda row, field: outils_ia.text(row, field, lang),
            edition=edition or {},
            texte_max=outils_ia.TEXT_MAX,
            nom_max=outils_ia.NAME_MAX,
            page_ia=base + outils_ia.PATH,
            message=message,
            erreur=erreur,
        )

    def values_of(row: Any) -> Dict[str, Any]:
        return {column.name: getattr(row, column.name) for column in row.__table__.columns}

    @app.get("/admin/ia", include_in_schema=False)
    def ai_admin(
        request: Request,
        outil: Optional[int] = None,
        regle: Optional[int] = None,
        appli: str = "",
        etat: str = "",
    ) -> Response:
        try:
            user = keeper(request)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Accès réservé", str(exc))
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang = language(request)
        edition: Dict[str, Any] = {}
        with session() as db:
            for kind, number, rows in (("outil", outil, outils_ia.tools(db)), ("regle", regle, outils_ia.rules(db))):
                row = next((x for x in rows if x.id == number), None)
                if row is not None:
                    edition = {"quoi": kind, **values_of(row)}
            note = outils_ia.app_notes(db).get(appli)
            if note is not None:
                edition = {"quoi": "appli", **values_of(note)}
        told = {"ok": "Enregistré.", "retire": "Retiré de la page."}.get(etat, "")
        return admin_screen(request, user, edition, langue.t(lang, told) if told else "")

    def changed(request: Request, token: str, change: Callable[[Any, User], None], done: str, typed: Dict[str, Any]) -> Response:
        """A change of the tech admin, then the screen again; refused: the screen with what was typed and why."""
        try:
            user = keeper(request, token)
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        with session() as db:
            try:
                change(db, user)
                db.commit()
            except AdminError as exc:
                db.rollback()
                return admin_screen(request, user, typed, erreur=said(request, exc))
        LOG.info("AI at the bank: %s by %s", done, user.login)
        return RedirectResponse("%s/admin/ia?%s" % (base, urlencode({"etat": done})), status_code=303)

    @app.post("/admin/ia/{quoi}", include_in_schema=False)
    async def ai_save(request: Request, quoi: str) -> Response:
        form = await request.form()
        typed = {k: v for k, v in form.items() if isinstance(v, str)}
        needs = [str(v) for v in form.getlist("needs")]
        number = int(typed["id"]) if typed.get("id", "").isdigit() else None
        lang = language(request)

        def change(db: Any, user: User) -> None:
            if quoi == "outil":
                outils_ia.save_tool(db, typed, needs, number, user, datetime.now())
            elif quoi == "regle":
                outils_ia.save_rule(db, typed, number, user, datetime.now())
            elif quoi == "appli":
                outils_ia.save_app(db, typed, [str(a["cle"]) for a in apps_of(lang)], user, datetime.now())
            else:
                raise AdminError("Cette ligne n'existe plus.")

        back: Dict[str, Any] = (
            {**typed, "quoi": quoi, "needs": ",".join(needs), "id": number} if quoi in ("outil", "regle", "appli") else {}
        )
        return await asyncio.to_thread(changed, request, typed.get("csrf", ""), change, "ok", back)

    @app.post("/admin/ia/{quoi}/{number}/{geste}", include_in_schema=False)
    def ai_gesture(request: Request, quoi: str, number: int, geste: str, token: str = Form("", alias="csrf")) -> Response:
        tool = quoi == "outil"

        def change(db: Any, user: User) -> None:
            if geste == "retirer":
                outils_ia.remove(db, tool, number, user, datetime.now())
            elif geste in ("monter", "descendre"):
                outils_ia.move(db, tool, number, geste == "monter")
            else:
                raise AdminError("Cette ligne n'existe plus.")

        return changed(request, token, change, "retire" if geste == "retirer" else "ok", {})
