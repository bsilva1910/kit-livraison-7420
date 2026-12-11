"""The rights of every application, managed from the screens of the hub (07/12/2026, spec 2026-12-07-droits-partages-
design.md, task 9): tabs of the Access rights screen, next to the one of the hub itself (/admin/acces).

/admin/droits?vue=personne|nouvelle|application|demandes: a person (searched by UID or name, all their rights application
by application, taken away behind the confirmation of the kit), a new person (one form, the applications ticked, a role
and its perimeter each, nothing ticked in advance, the applications called in parallel, then what became of each, the
unreachable ones tried again with the form kept), the people of one application, and the requests to check (task 10).

For the tech admin of the hub (not while acting with another role) and the PO, reduced to their projects; 404 for anybody
else and online. The applications are only those of droits_apps (app.state.rights_apps: the environment of the hub, never
an address of the form), the environment of a write is the one of the hub. A UID never goes in an address: a search is
posted, the next pages carry a short token kept here, for the person who searched (Found)."""

from __future__ import annotations

import asyncio
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from bnp_shared.droits import Holding
from ia_project_hub import acces_demandes, access, droits_apps, langue, portail
from ia_project_hub.access import AdminError, User
from ia_project_hub.droits_apps import App, Grant, Outcome
from ia_project_hub.settings import Settings

PATH = "/admin/droits"
HUB = "hub"  # the project of the hub: its catalogue (droits_hub) is written in French, translated on the screens
VIEWS = ("personne", "nouvelle", "application", "demandes")
FOUND_SECONDS = 1800  # a person searched stays open half an hour
FOUND_MAX = 500
MAX_FIELD = 200
SEARCH_MIN = 2
# What the screens say (French, their English in langue.EN_TEXTES)
EXPIRED = "La recherche a expiré : chercher la personne à nouveau."
NO_UID = "Donner l'UID de la personne."
NOT_A_UID = "Un UID a une lettre ou un chiffre puis cinq chiffres (A12345)."
NO_APP = "Cocher au moins une application."
NO_ROLE = "Choisir un rôle pour %s."
NOBODY = "Personne ne porte ce nom ou cet UID dans les applications lues."
TOO_SHORT = "Donner au moins deux caractères."
TAKEN_AWAY = "Rôle retiré dans %s."
IGNORED = "Demande ignorée."
# Where a request to check comes from (French, their English in langue.EN_TEXTES)
SOURCES = {"logs": ("warning", "Accès refusé"), "portail": ("info", "Demande du portail")}
# The badge of the kit and the word of each outcome of droits_apps
OUTCOMES = {
    "fait": ("success", "Fait"),
    "refuse": ("danger", "Refusé"),
    "injoignable": ("warning", "Injoignable"),
    "interdit": ("neutral", "Hors de vos droits"),
}


@dataclass(frozen=True)
class Person:
    """A person opened on the screens: their UID, and the name and e-mail read in the applications."""

    uid: str
    name: str
    email: str


class Found:
    """The persons searched, under a short token for the person who searched, kept FOUND_SECONDS (one process, like the
    nonces of the signature); with the message of their last change, said once."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._kept: Dict[str, Tuple[str, float, Person, str]] = {}

    def put(self, owner: str, person: Person, now: float) -> str:
        token = secrets.token_urlsafe(9)
        with self._lock:
            self._kept = {k: v for k, v in self._kept.items() if now - v[1] < FOUND_SECONDS}
            if len(self._kept) >= FOUND_MAX:
                self._kept.pop(min(self._kept, key=lambda k: self._kept[k][1]))
            self._kept[token] = (owner, now, person, "")
        return token

    def get(self, token: str, owner: str, now: float) -> Optional[Person]:
        with self._lock:
            found = self._kept.get(token)
        if found is None or found[0] != owner or not 0 <= now - found[1] < FOUND_SECONDS:
            return None
        return found[2]

    def note(self, token: str, text: str) -> None:
        with self._lock:
            if token in self._kept:
                self._kept[token] = self._kept[token][:3] + (text,)

    def said(self, token: str) -> str:
        """The message of the last change of the person, once."""
        with self._lock:
            found = self._kept.get(token)
            if found is None or not found[3]:
                return ""
            self._kept[token] = found[:3] + ("",)
            return found[3]


@dataclass(frozen=True)
class Tools:
    """What create_app lends the screens."""

    who: Callable[[Request], User]
    checked: Callable[[Request, str], User]
    refusal: Callable[..., HTMLResponse]
    screen: Callable[..., HTMLResponse]
    language: Callable[[Request], str]
    rights_apps: Callable[[], List[App]]
    caller: Callable[[], droits_apps.Caller]
    projects: Callable[[], Mapping[str, str]]
    session: Callable[[], Session]
    keep: Callable[[Dict[str, List[Holding]]], None] = field(default=lambda _: None)  # the holders read, for the dashboard


def may_see(user: User, projects: Sequence[str]) -> bool:
    """The tech admin of the hub (not while acting with another role), or a PO of at least one project."""
    return (user.is_tech_admin and not user.switched) or any(user.may_edit(p) for p in projects)


def mine(apps: Sequence[App], user: User) -> List[App]:
    """The applications the person may manage: every one for the tech admin, those of their projects for a PO."""
    return [a for a in apps if droits_apps.acting_as(user, a.project) is not None]


def to_check(
    db: Session, apps: Sequence[App], env: str, holders: Mapping[str, Sequence[Holding]], now: datetime
) -> List[droits_apps.Request]:
    """The requests to check of the applications the person manages (droits_apps.requests)."""
    return droits_apps.requests(db, apps, env, now, holders)


def role_labels(app: App) -> Dict[str, str]:
    return {str(r.get("code")): str(r.get("label") or r.get("code")) for r in (app.catalogue or {}).get("roles", []) if isinstance(r, dict)}


def _text(form: Any, name: str) -> str:
    value = form.get(name, "")
    return value.strip()[:MAX_FIELD] if isinstance(value, str) else ""


def grants_of(form: Any, apps: Sequence[App], user: User) -> Tuple[List[Grant], Dict[str, Dict[str, Any]], str]:
    """The grants of the form (only the applications the person may manage, ticked), what was filled (to show the form
    again) and what is missing (French, % the name of the application)."""
    ticked = set(form.getlist("appli"))
    grants: List[Grant] = []
    filled: Dict[str, Dict[str, Any]] = {}
    missing = ""
    for app in mine(apps, user):
        if app.project not in ticked:
            continue
        role = _text(form, "role:" + app.project)
        prefix = "perimeter:%s:%s:" % (app.project, role)
        perimeter: Dict[str, List[str]] = {}
        for key in form:
            if role and key.startswith(prefix):
                values = [v.strip() for v in form.getlist(key) if isinstance(v, str) and v.strip()]
                if values:
                    perimeter[key[len(prefix) :]] = values[:200]
        filled[app.project] = {"role": role, "perimeter": perimeter}
        if not role:
            missing = missing or app.name
            continue
        grants.append(Grant(app.project, role, perimeter))
    return grants, filled, missing


def register(app: FastAPI, settings: Settings, tools: Tools, base: str) -> None:
    found = Found()

    def opened(request: Request) -> Optional[User]:
        user = tools.who(request)
        if settings.online_links is not None or not may_see(user, list(tools.projects())):
            return None
        return user

    def not_found(request: Request) -> HTMLResponse:
        return tools.refusal(request, tools.who(request), 404, "Page introuvable", "Cette page n'existe pas.")

    def to(view: str, **query: str) -> RedirectResponse:
        return RedirectResponse(
            "%s%s?%s" % (base, PATH, urlencode(dict(vue=view, **{k: v for k, v in query.items() if v}))), status_code=303
        )

    def page(request: Request, user: User, view: str, status: int = 200, **values: Any) -> HTMLResponse:
        lang = tools.language(request)
        values.setdefault("message", "")
        values.setdefault("erreur", "")

        def label(project: str, text: str) -> str:
            """A label of a catalogue as the application wrote it; those of the hub (droits_hub, French) in lang."""
            return langue.t(lang, text) if project == HUB else text

        return tools.screen(
            request,
            user,
            "Droits d'accès",
            "droits_apps.html",
            status=status,
            vue=view,
            onglet_droits=view,
            tech=user.is_tech_admin and not user.switched,
            issues=OUTCOMES,
            dit=lambda outcome: outcome.said(lang),
            libelles=lambda a: {k: label(a.project, v) for k, v in role_labels(a).items()},
            lib=label,
            jour=lambda when: portail.day(when, lang == langue.EN),
            **values,
        )

    def form_view(
        request: Request, user: User, apps: List[App], person: Optional[Person], filled: Mapping[str, Any], **values: Any
    ) -> HTMLResponse:
        caller = tools.caller()
        options = droits_apps.options_of([a for a in apps if a.plugged], caller, settings.monitoring_token)
        roles = {a.project: droits_apps.roles_for(a, by) for a in apps if (by := droits_apps.acting_as(user, a.project))}
        return page(request, user, "nouvelle", apps=apps, personne=person, rempli=filled, options=options, roles=roles, **values)

    def checking(request: Request, user: User, apps: List[App], status: int = 200, **values: Any) -> HTMLResponse:
        """The tab « À vérifier »: the people of the applications read together (a request closes once a role is held),
        then the requests (droits_apps.requests)."""
        holders = droits_apps.holders_of(apps, tools.caller(), settings.monitoring_token)
        if user.is_tech_admin and not user.switched:
            tools.keep(holders)
        with tools.session() as db:
            found_requests = to_check(db, apps, settings.env, holders, datetime.now())
        names = {a.project: a.name for a in apps}
        return page(request, user, "demandes", status=status, apps=apps, demandes=found_requests, noms=names, sources=SOURCES, **values)

    @app.get(PATH, include_in_schema=False)
    def rights(request: Request, vue: str = "personne", p: str = "", projet: str = "", role: str = "", etat: str = "") -> Response:
        user = opened(request)
        if user is None:
            return not_found(request)
        view = vue if vue in VIEWS else "personne"
        now = time.monotonic()
        person = found.get(p, user.login, now) if p else None
        if view == "personne":
            if person is None:
                return page(request, user, view, erreur=langue.t(tools.language(request), EXPIRED) if p else "")
            apps = mine(tools.rights_apps(), user)
            held = droits_apps.person_rights(apps, person.uid, tools.caller(), settings.monitoring_token)
            return page(
                request,
                user,
                view,
                apps=apps,
                personne=person,
                jeton=p,
                droits=held,
                peut={
                    a.project: {str(r.get("code")) for r in droits_apps.roles_for(a, by)}
                    for a in apps
                    if (by := droits_apps.acting_as(user, a.project))
                },
                message=found.said(p),
            )
        apps = mine(tools.rights_apps(), user)
        if view == "nouvelle":
            filled: Dict[str, Any] = {}
            if person and projet in {a.project for a in apps} and not role:  # « Donner des droits » on a request
                filled = {projet: {"role": "", "perimeter": {}}}
            if projet in {a.project for a in apps} and role:  # « Modifier » a role held: the role and its perimeter as they are
                held = (
                    droits_apps.person_rights(
                        [a for a in apps if a.project == projet], person.uid, tools.caller(), settings.monitoring_token
                    )
                    if person
                    else {}
                )
                now_held = next((h for h in held.get(projet, []) if h.role == role and h.active), None)
                if now_held is not None:
                    filled = {projet: {"role": role, "perimeter": now_held.perimeter}}
            return form_view(request, user, apps, person, filled, jeton=p if person else "", coche=projet if filled else "")
        if view == "application":
            chosen = next((a for a in apps if a.project == projet), None)
            people = droits_apps.holders_of([chosen], tools.caller(), settings.monitoring_token).get(projet) if chosen else None
            return page(request, user, view, apps=apps, choisie=chosen, gens=people)
        return checking(request, user, apps, message=langue.t(tools.language(request), IGNORED) if etat == "ignoree" else "")

    def posted(request: Request, form: Any) -> Tuple[Optional[User], Optional[Response]]:
        """Who posts the form, or the answer when they may not: 404 when the screen is not theirs (a reader, online), then
        403 without the CSRF. Called off the event loop, like everything after it (droits_apps reads the database and the
        catalogues over HTTP, the hub's own included: on the loop, the hub could not answer itself)."""
        if opened(request) is None:
            return None, not_found(request)
        try:
            return tools.checked(request, str(form.get("csrf", ""))), None
        except access.AccessDenied as exc:
            return None, tools.refusal(request, tools.who(request), 403, "Action refusée", str(exc))

    def searched(request: Request, form: Any) -> Response:
        user, answer = posted(request, form)
        if user is None:
            return answer or not_found(request)
        lang = tools.language(request)
        exact = access.uid_of(_text(form, "uid"))
        typed = _text(form, "q")
        if not exact and len(typed) < SEARCH_MIN:
            return page(request, user, "personne", status=400, cherche=typed, erreur=langue.t(lang, TOO_SHORT))
        apps = mine(tools.rights_apps(), user)
        everybody = droits_apps.holders_of(apps, tools.caller(), settings.monitoring_token)
        names = {a.project: a.name for a in apps}
        people: Dict[str, Dict[str, Any]] = {}
        wanted = (exact or access.uid_of(typed)).lower()
        low = typed.lower()
        for project, holdings in everybody.items():
            for h in holdings:
                if h.uid.lower() == wanted or (not exact and low in h.name.lower()):
                    one = people.setdefault(h.uid, {"uid": h.uid, "name": h.name, "email": h.email, "apps": []})
                    if names[project] not in one["apps"]:
                        one["apps"].append(names[project])
        if len(people) == 1 or (not people and access.is_uid(wanted.upper())):
            if people:
                one = next(iter(people.values()))
                person = Person(one["uid"], one["name"], one["email"])
            else:
                person = Person(wanted.upper(), "", "")
            return to("personne", p=found.put(user.login, person, time.monotonic()))
        if not people:
            return page(request, user, "personne", cherche=typed, erreur=langue.t(lang, NOBODY))
        return page(request, user, "personne", cherche=typed, trouves=sorted(people.values(), key=lambda x: (x["name"].lower(), x["uid"])))

    @app.post(PATH + "/chercher", include_in_schema=False)
    async def search(request: Request) -> Response:
        form = await request.form()
        return await asyncio.to_thread(searched, request, form)

    def given(request: Request, form: Any) -> Response:
        user, answer = posted(request, form)
        if user is None:
            return answer or not_found(request)
        lang = tools.language(request)
        apps = mine(tools.rights_apps(), user)
        uid = access.uid_of(_text(form, "uid")).upper()
        person = Person(uid, _text(form, "name"), _text(form, "email"))
        grants, filled, missing = grants_of(form, apps, user)
        error = ""
        if not uid:
            error = langue.t(lang, NO_UID)
        elif not access.is_uid(uid):
            error = langue.t(lang, NOT_A_UID)
        elif missing:
            error = langue.t(lang, NO_ROLE) % missing
        elif not grants:
            error = langue.t(lang, NO_APP)
        if error:
            return form_view(request, user, apps, person, filled, status=400, erreur=error, saisi=True)
        outcomes: List[Outcome] = droits_apps.grant_all(
            apps,
            (person.uid, person.name, person.email),
            grants,
            user,
            tools.caller(),
            settings.monitoring_token,
            settings.env,
        )
        done = [o.project for o in outcomes if o.state == "fait"]
        if done:
            opened_by_rights(done, person.uid, user.name or user.login)
        again = {o.project for o in outcomes if o.state == "injoignable"}
        kept = {k: v for k, v in filled.items() if k in again}
        token = found.put(user.login, person, time.monotonic())
        report = [(next(a for a in apps if a.project == g.project), g, o) for g, o in zip(grants, outcomes, strict=True)]
        return form_view(
            request,
            user,
            [a for a in apps if a.project in again],
            person,
            kept,
            compte_rendu=report,
            jeton=token,
            saisi=True,
        )

    async def give(request: Request) -> Response:
        form = await request.form()
        return await asyncio.to_thread(given, request, form)

    def opened_by_rights(projects: Sequence[str], uid: str, by: str) -> None:
        """The requests of the portal of the person on the applications where rights were given: opened."""
        with tools.session() as db:
            for project in projects:
                acces_demandes.opened_by_rights(db, project, uid, by, datetime.now())
            db.commit()

    def requested(request: Request, form: Any) -> Response:
        user, answer = posted(request, form)
        if user is None:
            return answer or not_found(request)
        project, uid = _text(form, "projet"), access.uid_of(_text(form, "uid")).upper()
        if project not in {a.project for a in mine(tools.rights_apps(), user)} or not uid:
            return not_found(request)
        token = found.put(user.login, Person(uid, _text(form, "name"), ""), time.monotonic())
        return to("nouvelle", p=token, projet=project)

    @app.post(PATH + "/demande", include_in_schema=False)
    async def from_request(request: Request) -> Response:
        """« Donner des droits » on a request to check: the form of a new person filled with the UID, the name and the
        application, the UID kept here under a short token (never in the address)."""
        form = await request.form()
        return await asyncio.to_thread(requested, request, form)

    def ignoring(request: Request, form: Any) -> Response:
        user, answer = posted(request, form)
        if user is None:
            return answer or not_found(request)
        project, uid = _text(form, "projet"), access.uid_of(_text(form, "uid")).upper()
        apps = mine(tools.rights_apps(), user)
        if project not in {a.project for a in apps} or not uid:
            return not_found(request)
        try:
            with tools.session() as db:
                droits_apps.ignore(db, uid, project, _text(form, "mot"), user.name or user.login, datetime.now())
                db.commit()
        except AdminError as exc:
            return checking(request, user, apps, 400, erreur=langue.t(tools.language(request), exc.text))
        return to("demandes", etat="ignoree")

    @app.post(PATH + "/ignorer", include_in_schema=False)
    async def ignored(request: Request) -> Response:
        """A request to check ignored, with a word (required)."""
        form = await request.form()
        return await asyncio.to_thread(ignoring, request, form)

    @app.post(PATH + "/donner", include_in_schema=False)
    async def grant(request: Request) -> Response:
        return await give(request)

    @app.post(PATH + "/reessayer", include_in_schema=False)
    async def retry(request: Request) -> Response:
        return await give(request)

    def revoked(request: Request, form: Any) -> Response:
        user, answer = posted(request, form)
        if user is None:
            return answer or not_found(request)
        lang = tools.language(request)
        token = _text(form, "p")
        person = found.get(token, user.login, time.monotonic())
        if person is None:
            return page(request, user, "personne", status=400, erreur=langue.t(lang, EXPIRED))
        project, role = _text(form, "projet"), _text(form, "role")
        chosen = next((a for a in tools.rights_apps() if a.project == project), None)
        if chosen is None:
            outcome = Outcome(project, "interdit", droits_apps.FORBIDDEN)
        else:
            outcome = droits_apps.revoke_one(chosen, person.uid, role, user, tools.caller(), settings.monitoring_token, settings.env)
        name = chosen.name if chosen else project
        said = (
            langue.t(lang, TAKEN_AWAY) % name
            if outcome.state == "fait"
            else ("%s: %s" if lang == langue.EN else "%s : %s") % (name, outcome.said(lang))
        )
        found.note(token, said)
        return to("personne", p=token)

    @app.post(PATH + "/retirer", include_in_schema=False)
    async def revoke(request: Request) -> Response:
        form = await request.form()
        return await asyncio.to_thread(revoked, request, form)

    @app.get(PATH + "/valeurs/{project}", include_in_schema=False)
    def values(request: Request, project: str, dimension: str = "", q: str = "") -> Response:
        """The values found for a search field of the form (the kit asks ?dimension=..&q=..)."""
        user = opened(request)
        chosen = next((a for a in mine(tools.rights_apps(), user) if a.project == project), None) if user else None
        if chosen is None:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        pairs = droits_apps.values_of(chosen, dimension[:80], q[:80], tools.caller(), settings.monitoring_token)
        return JSONResponse({"values": [{"code": c, "label": label} for c, label in pairs]}, headers={"Cache-Control": "no-store"})
