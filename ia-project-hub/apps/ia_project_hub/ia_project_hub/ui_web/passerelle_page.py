"""The page « Modèles IA » of the hub (passerelle.catalogue, 07/12/2026): what the gateway of the language model offers,
to choose a model by its use. Every person signed in reads it (the SSO, or View as); the tech admin alone fills the card
of a model, in a window of the kit. Never online: the demo of caravelio has no gateway. register() is called once by
create_app, with what the screens of the hub share."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Mapping, Optional

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, Response

from ia_project_hub import access, langue, passerelle, portail
from ia_project_hub.access import AdminError, User
from ia_project_hub.models import LlmModel
from ia_project_hub.settings import Settings

LOG = logging.getLogger("ia_project_hub.passerelle")
TITLE = "Modèles IA"
LATENCIES = {"non-lu": "non lu", "non-appele": "non appelé", "muet": "ne répond plus"}
EVENTS = {"arrive": "%s arrivé", "retire": "%s retiré", "revient": "%s revenu"}


def took(ms: Optional[int], english: bool) -> str:
    """230 ms, 1,4 s (1.4 s in English)."""
    if ms is None:
        return ""
    if ms < 1000:
        return "%d ms" % ms
    said = "%.1f s" % (ms / 1000)
    return said if english else said.replace(".", ",")


def number(value: Optional[float], english: bool) -> str:
    """31 B, 1,5 B; a note of 72; nothing when not said."""
    if value is None:
        return ""
    said = ("%d" % value) if float(value).is_integer() else ("%.1f" % value)
    return said if english else said.replace(".", ",")


def context(tokens: Optional[int]) -> str:
    """128 k for 128 000 tokens; under a thousand, the number itself."""
    if tokens is None:
        return ""
    return "%d k" % round(tokens / 1000) if tokens >= 1000 else str(tokens)


def register(
    app: FastAPI,
    settings: Settings,
    *,
    base: str,
    session: Callable[[], Any],
    who: Callable[[Request], User],
    checked: Callable[[Request, str], User],
    language: Callable[[Request], str],
    said: Callable[[Request, AdminError], str],
    refusal: Callable[..., Response],
    screen: Callable[..., Response],
    used: Callable[[], Mapping[str, List[str]]],
    names: Callable[[], Mapping[str, str]],
    read: Callable[[], bool],
) -> None:
    def page(request: Request, user: User, edition: Optional[Dict[str, Any]] = None, erreur: str = "") -> Response:
        lang = language(request)
        english = lang == langue.EN
        with session() as db:
            found = passerelle.catalogue(db, used(), datetime.now(), names(), read(), lang)
        told = langue.t(lang, "Fiche enregistrée.") if request.query_params.get("etat") == "ok" and not erreur else ""
        return screen(
            request,
            user,
            TITLE,
            "passerelle.html",
            vu=found,
            peut=user.is_tech_admin,
            kinds=passerelle.KINDS,
            usages=passerelle.USES,
            libelles=passerelle.USE_LABELS,
            modalites=passerelle.MODALITIES,
            modalites_libelles=passerelle.MODALITY_LABELS,
            reference_le=portail.day(datetime.fromisoformat(passerelle.checked()), english) if passerelle.checked() else "",
            latences=LATENCIES,
            evenements=EVENTS,
            duree=lambda ms: took(ms, english),
            nombre=lambda value: number(value, english),
            contexte=context,
            jour=lambda when: portail.day(when, english),
            note_max=passerelle.NOTE_MAX,
            edition=edition or {},
            message=told,
            erreur=erreur,
        )

    @app.get(passerelle.PATH, include_in_schema=False)
    def models_page(request: Request) -> Response:
        user = who(request)  # with the SSO, nobody signed in is sent to it and comes back here (SignInNeeded)
        if settings.online_links is not None:
            return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        return page(request, user)

    @app.post(passerelle.PATH + "/{name:path}", include_in_schema=False)
    async def card_save(request: Request, name: str) -> Response:
        posted = await request.form()
        form: Dict[str, object] = {k: v for k, v in posted.items() if isinstance(v, str)}
        form["uses"] = [str(v) for v in posted.getlist("uses")]
        form["modalities"] = [str(v) for v in posted.getlist("modalities")]
        # the base in a thread, as a plain route would: never a write that waits on a lock on the loop of the application
        return await asyncio.to_thread(saved, request, name, form)

    def saved(request: Request, name: str, form: Dict[str, object]) -> Response:
        if settings.online_links is not None:
            return refusal(request, who(request), 404, "Page introuvable", "Cette page n'existe pas.")
        try:
            user = checked(request, str(form.get("csrf", "")))
            if not user.is_tech_admin:
                raise access.AccessDenied("Les fiches des modèles sont remplies par le tech admin.")
        except access.AccessDenied as exc:
            return refusal(request, who(request), 403, "Action refusée", str(exc))
        with session() as db:
            if db.get(LlmModel, name) is None:
                return refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
            try:
                passerelle.save_card(db, name, form, user, datetime.now())
                db.commit()
            except AdminError as exc:
                db.rollback()
                return page(request, user, {**form, "nom": name}, said(request, exc))
        LOG.info("Card of the model %s saved by %s", name, user.login)
        return RedirectResponse("%s%s?etat=ok" % (base, passerelle.PATH), status_code=303)
