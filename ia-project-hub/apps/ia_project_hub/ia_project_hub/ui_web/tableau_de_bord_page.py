"""The dashboard of the tech admin, /admin (Bruno, 07/12/2026: « un écran d'accueil tableau de bord pour un pilotage global
de toutes ces infos »): for the tech admin only (not while acting with another role), never online. What it shows is
gathered by create_app (tableau_de_bord.build, with the monitoring read now); here, the route and what the page needs to
say it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, Response

from ia_project_hub import access, langue, machine, meteo_heures, portail, releases, tableau_de_bord, vitrine
from ia_project_hub.access import User
from ia_project_hub.settings import Settings

PATH = "/admin"
REFRESH = 300  # seconds: the page reads itself again, like the weather page (data-rafraichir of hub.js)
# The badge of the kit and the word of each state of the weather
WEATHER = {
    vitrine.AVAILABLE: ("success", "Disponible"),
    vitrine.LIGHT: ("success", "Disponible"),
    vitrine.DISTURBED: ("warning", "Perturbée"),
    vitrine.DOWN: ("danger", "Indisponible"),
    vitrine.UNKNOWN: ("neutral", "État inconnu"),
}
HOURS = {
    vitrine.AVAILABLE: "Disponible",
    vitrine.LIGHT: "Quelques erreurs",
    vitrine.DISTURBED: "Perturbée",
    vitrine.DOWN: "Indisponible",
    vitrine.UNKNOWN: "État inconnu",
    meteo_heures.NOT_READ: "Non lue",
    meteo_heures.TO_COME: "À venir",
}
GAUGES = {"processeur": "Processeur", "memoire": "Mémoire", "disque": "Disque"}
ROLES = {access.TECH_ADMIN: "tech admin", access.PO: "PO", access.READER: "lecteur"}
SERVER = {machine.CALM: ("success", "Calme"), machine.BUSY: ("warning", "Chargé"), machine.TENSE: ("danger", "Tendu")}
SHOWN_RELEASES = 4  # the latest releases in the compact card; all of them on Release
UP = (vitrine.AVAILABLE, vitrine.LIGHT)


@dataclass(frozen=True)
class Pulse:
    """One figure of the line that says the state of the production at a glance."""

    label: str  # in French
    value: str
    tone: str
    href: str


def pulse(found: tableau_de_bord.Dashboard) -> List[Pulse]:
    live = found.live
    down = any(x["etat"] == vitrine.DOWN for x in live)
    worse = down or any(x["etat"] in (vitrine.DISTURBED, vitrine.UNKNOWN) for x in live)
    up = sum(1 for x in live if x["etat"] in UP)
    errors = [int(str(x["erreurs"])) for x in live if x.get("erreurs") is not None]
    server = SERVER.get(found.server_state, ("neutral", "non lu"))
    models = found.models
    return [
        Pulse("Applications", "%d/%d" % (up, len(live)), "danger" if down else "warning" if worse else "success", "/monitoring.html"),
        Pulse("Incidents ouverts", str(found.incidents), "danger" if found.incidents else "success", "/admin/incidents"),
        Pulse("Serveur", server[1], server[0], "/portal/meteo#serveur"),
        Pulse(
            "Modèles IA",
            "%d/%d" % models if models else "non lus",
            "neutral" if not models else "success" if models[0] == models[1] else "danger",
            "/passerelle",
        ),
        Pulse(
            "Erreurs 24 h",
            str(sum(errors)) if errors else "non lues",
            "neutral" if not errors else "warning" if sum(errors) else "success",
            "/monitoring.html",
        ),
    ]


def headline(live: List[Dict[str, object]]) -> Dict[str, object]:
    """The sentence of the state of the production: what is down or disturbed, and who."""
    down = [str(x["nom"]) for x in live if x["etat"] == vitrine.DOWN]
    disturbed = [str(x["nom"]) for x in live if x["etat"] == vitrine.DISTURBED]
    return {"indispo": len(down), "perturbees": len(disturbed), "qui": ", ".join(down + disturbed), "total": len(live)}


@dataclass(frozen=True)
class Tools:
    """What create_app lends the page."""

    who: Callable[[Request], User]
    refusal: Callable[..., HTMLResponse]
    screen: Callable[..., HTMLResponse]
    gather: Callable[[Request, User], tableau_de_bord.Dashboard]
    language: Callable[[Request], str]


def in_sync(sync: List[Dict[str, object]]) -> int:
    """The applications whose dev and prod were read and are the same; one not read is never counted in sync."""
    return sum(1 for x in sync if not x.get("retard"))


def register(app: FastAPI, settings: Settings, tools: Tools) -> None:
    @app.get(PATH, include_in_schema=False)
    def dashboard(request: Request) -> Response:
        user = tools.who(request)
        if settings.online_links is not None or not user.is_tech_admin:
            return tools.refusal(request, user, 404, "Page introuvable", "Cette page n'existe pas.")
        lang = tools.language(request)
        english = lang == langue.EN
        found = tools.gather(request, user)
        return tools.screen(
            request,
            user,
            "Tableau de bord",
            "tableau_de_bord.html",
            tb=found,
            lu_a=portail.moment(found.read_at, english)[-5:],
            rafraichir=REFRESH,
            meteo=WEATHER,
            heures_dites=HOURS,
            jauges=GAUGES,
            roles=ROLES,
            actions=releases.ACTIONS,
            quand=lambda when: portail.moment(when, english),
            desync=[x for x in found.sync if x.get("retard")],
            synchronisees=in_sync(found.sync),
            pouls=pulse(found),
            etat=headline(found.live),
            priorites=tableau_de_bord.PRIORITY_LABELS,
            serveur=SERVER,
            dernieres=found.releases[:SHOWN_RELEASES],
            env=settings.own_env,
            releases_allumees=settings.release_enabled,
        )
