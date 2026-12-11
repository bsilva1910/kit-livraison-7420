"""What the application writes in the pages of build.py that only the server knows (workshop of 21/10/2026):

    <!--statut:key-->           the status of a project: its highest active environment (statuts.py), a release in prod
    <!--hub:tuiles-->           the tiles of the home page, counted again with those statuses
    <!--hub:po:key-->           the PO and co-POs declared on the Access rights screen, each with a Teams link
    <!--hub:prod:key-->         the first and last production builds (releases Jenkins took for production)
    <!--hub:archi:key-->        the connectors and sources the application declares to its monitoring
    <!--hub:usage-app:key-->    the use of its production instance, when its monitoring reports it ("usage")
    <!--hub:avis:key-->         the feedback given on the CTO Office Portal (avis.py), for its PO and the tech admin
    <!--hub:incidents:key-->    the incidents of the project (incidents_suivi.py): read by its PO, managed by the tech admin
    <!--hub:livrees:key:EX-..-->  the requirements a delivery brought, with their state; for the PO, a box to tick
    <!--hub:valider-livraisons:key-->  the PO's form: validate them, or send them back « à revoir »
    <!--hub:livraisons-prod:key-->  each release that went to production, newest first, and what it brought
    <!--hub:reglages-->         the pencil of the links, for the tech admin only
    <!--hub:release-tab-->      the Release tab, for the tech admin, where releases are on

Python and the standard library only, but for the remote reports (bnp_shared.monitoring.Remote) it is given.
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Callable, Iterable, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import quote

from bnp_shared.monitoring import Remote
from ia_project_hub import adresses, exigences, flotte, statuts
from ia_project_hub.access import User

PO = re.compile(r"<!--hub:po:([\w-]+)-->.*?<!--/hub:po-->", re.S)
PROD = re.compile(r"<!--hub:prod:([\w-]+)(?::([\d-]*))?-->.*?<!--/hub:prod-->", re.S)
CONNECTOR_COUNT = re.compile(r"<!--hub:nb-connecteurs:([\w-]+)-->(.*?)<!--/hub:nb-connecteurs-->", re.S)
ARCHI = re.compile(r"<!--hub:archi:([\w-]+)-->.*?<!--/hub:archi-->", re.S)
USAGE = re.compile(r"<!--hub:usage-app:([\w-]+)-->.*?<!--/hub:usage-app-->", re.S)
AVIS = re.compile(r"<!--hub:avis:([\w-]+)-->.*?<!--/hub:avis-->", re.S)
INCIDENTS = re.compile(r"<!--hub:incidents:([\w-]+)-->.*?<!--/hub:incidents-->", re.S)
SETTINGS = re.compile(r"<!--hub:reglages-->.*?<!--/hub:reglages-->", re.S)
# The link to the transcript of a workshop (Ateliers tab, 26/10/2026): taken out online, with the page itself
TRANSCRIPT = re.compile(r"<!--hub:transcript-->.*?<!--/hub:transcript-->", re.S)
RELEASE_TAB = re.compile(r"<!--hub:release-tab-->.*?<!--/hub:release-tab-->", re.S)
RELEASE = re.compile(r"<!--hub:release:([\w-]+)-->.*?<!--/hub:release-->", re.S)
LIVREES = re.compile(r"<!--hub:livrees:([\w-]+):([\w,-]*)-->.*?<!--/hub:livrees-->", re.S)
VALIDATE_HERE = re.compile(r"<!--hub:valider-livraisons:([\w-]+)-->.*?<!--/hub:valider-livraisons-->", re.S)
PROD_DELIVERIES = re.compile(r"<!--hub:livraisons-prod:([\w-]+)-->.*?<!--/hub:livraisons-prod-->", re.S)
PROD_COUNT = re.compile(r"<!--hub:prod-nb:([\w-]+)-->.*?<!--/hub:prod-nb-->", re.S)
TEAMS = "https://teams.microsoft.com/l/chat/0/0?users=%s"
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
T = Callable[[str], str]
TICK_HELP = "Cocher pour valider, puis Valider la sélection en bas de l'écran"


def e(text: object) -> str:
    return html.escape(str(text))


def day(when: Optional[datetime], english: bool) -> str:
    """To the day, never the hour (the history of the hub, Bruno 26/09/2026)."""
    if when is None:
        return "-"
    if english:
        return "%d %s %d" % (when.day, MONTHS_EN[when.month - 1], when.year)
    return "%s %s %d" % ("1er" if when.day == 1 else when.day, MONTHS[when.month - 1], when.year)  # 1er octobre


def moment(when: Optional[datetime], english: bool) -> str:
    """To the minute: the releases and their audit (Bruno, 22/10/2026: « il faut afficher la date et l'heure »)."""
    if when is None:
        return "-"
    return "%s%s %02d:%02d" % (day(when, english), "," if english else " à", when.hour, when.minute)


def project_statuses(
    surveyed: Mapping[str, str], deployed: Mapping[str, Optional[str]], addresses: Mapping[str, Mapping[str, str]], released: Iterable[str]
) -> dict:
    """The status of each project: the highest environment of what it deploys (its implementation, else its prototype:
    Site.deployed) that is active (Bruno, 22/10/2026), in production also once a release of it went there, unless its
    Prod link is switched off; a Dev link set, in development; its Dev link switched off and nothing higher, back to
    prototyping; the survey's otherwise. addresses: as adresses.read gives them."""
    in_prod = set(released)
    out = {}
    for key, status in surveyed.items():
        depot = deployed.get(key)
        links = addresses.get(depot or "") or {}
        if not depot:
            out[key] = status
        elif links.get("prod") or (depot in in_prod and not adresses.switched_off(addresses, depot, "prod")):
            out[key] = statuts.PRODUCTION
        elif links.get("uat"):
            out[key] = statuts.RECETTE
        elif links.get("dev"):
            out[key] = statuts.DEVELOPPEMENT
        elif adresses.switched_off(addresses, depot, "dev"):
            out[key] = statuts.PROTOTYPAGE
        else:
            out[key] = status
    return out


def pos(people: List[User], t: T) -> str:
    if not people:
        return '<span class="muted">%s</span>' % e(t("Pas encore désigné"))
    shown = []
    for person in people:
        teams = (
            ' <a class="small" href="%s" target="_blank" rel="noopener">Teams <span class="tag-fleche" '
            'aria-hidden="true">&#8599;</span></a>' % e(TEAMS % quote(person.email))
            if person.email
            else ""
        )
        shown.append('<span class="po-nom">%s%s</span>' % (e(person.name), teams))
    return '<span class="po-liste">%s</span>' % "".join(shown)


def prod_builds(
    dates: List[datetime], english: bool, since: str = "", t: Optional[T] = None, tn: Optional[Callable[[str, int], str]] = None
) -> str:
    """The first and last production builds, and under the first one the days since the first prototype build (since,
    YYYY-MM-DD; workshop of 21/10/2026)."""
    first, last = (dates[0], dates[-1]) if dates else (None, None)
    days = ""
    if first is not None and since and t is not None and tn is not None:
        days = '<br><span class="small muted">%s</span>' % e(
            t("%s après le prototype") % tn("%d jour(s)", (first.date() - datetime.strptime(since, "%Y-%m-%d").date()).days)
        )
    return '<td class="nowrap">%s%s</td><td class="nowrap">%s</td>' % (e(day(first, english)), days, e(day(last, english)))


def connector_count(remote: Optional[Remote], link: str, t: T, tn: Callable[[str, int], str]) -> str:
    """The Connectors line of the Summary: how many the application declares to its monitoring, and a link to their
    list on the Architecture tab."""
    report = remote.report if remote is not None else None
    if report is None:
        return '<span class="muted">%s</span> &middot; %s' % (e(t("Monitoring non lu")), link)
    connectors_, sources = len(report.get("connectors") or []), len(report.get("sources") or [])
    return "%s, %s &middot; %s" % (e(tn("%d connecteur(s)", connectors_)), e(tn("%d source(s) de données", sources)), link)


def connectors(remote: Optional[Remote], where: str, t: T) -> str:
    """The blocks of the flow after the application: what it declares to its monitoring."""
    if remote is None:
        return '<div class="flux-bloc"><span class="flux-titre">%s</span><span class="flux-ligne muted">%s</span></div>' % (
            e(t("Connecteurs")),
            e(t("Aucune adresse à lire pour ce projet.")),
        )
    report = remote.report
    if report is None:
        return '<div class="flux-bloc"><span class="flux-titre">%s</span><span class="flux-ligne muted">%s</span></div>' % (
            e(t("Connecteurs")),
            e(t("Monitoring non lu (%s) : %s") % (where, flotte.said(remote.problem, t))),
        )
    tones = {"ok": "success", "warning": "warning", "error": "danger"}
    blocks = []
    for c in report.get("connectors") or []:
        blocks.append(
            '<div class="flux-bloc"><span class="flux-titre">%s</span><span class="flux-ligne">%s</span>'
            '<span class="flux-ligne"><span class="badge badge-%s">%s</span></span></div>'
            % (
                e(c.get("connector", "")),
                e(c.get("target", "")),
                tones.get(str(c.get("status")), "neutral"),
                e(flotte.state(str(c.get("status", "")), t)),
            )
        )
    for s in report.get("sources") or []:
        blocks.append(
            '<div class="flux-bloc"><span class="flux-titre">%s</span><span class="flux-ligne">%s</span>'
            '<span class="flux-ligne"><span class="badge badge-%s">%s</span></span></div>'
            % (
                e(t("Source")),
                e(s.get("name", "")),
                tones.get(str(s.get("status")), "neutral"),
                e(flotte.state(str(s.get("status", "")), t)),
            )
        )
    if not blocks:
        return '<div class="flux-bloc"><span class="flux-titre">%s</span><span class="flux-ligne muted">%s</span></div>' % (
            e(t("Connecteurs")),
            e(t("Aucun connecteur déclaré (%s).") % where),
        )
    return '<div class="flux-groupe"><span class="small muted">%s</span>%s</div>' % (e(t("Lu en %s") % where), "".join(blocks))


def usage(remote: Optional[Remote], t: T) -> str:
    """The use of the production instance (workshop: unique users, returning users, time spent), as the application
    reports it in the "usage" of its monitoring: {"days": 30, "users": n, "returning": n, "minutes": n}."""
    title = "<h2>%s</h2>" % e(t("Usage de la production"))
    if remote is None:
        return title + '<p class="muted">%s</p>' % e(t("Pas encore de lien de production."))
    found = (remote.report or {}).get("usage")
    if not isinstance(found, dict):
        why = flotte.said(remote.problem, t) if remote.problem else t("l'application ne remonte pas encore son usage")
        return title + '<p class="muted">%s</p>' % e(t("Non remonté : %s.") % why)
    days = int(found.get("days") or 30)
    tiles = [
        (t("Utilisateurs uniques"), found.get("users")),
        (t("Utilisateurs revenus"), found.get("returning")),
        (t("Temps passé (heures)"), round(int(found.get("minutes") or 0) / 60) if found.get("minutes") is not None else None),
    ]
    return title + '<p class="small muted">%s</p><div class="tiles">%s</div>' % (
        e(t("Sur les %d derniers jours.") % days),
        "".join(
            '<div class="tile"><span class="tile-label">%s</span><span class="tile-value">%s</span></div>'
            % (e(label), e(value if value is not None else "-"))
            for label, value in tiles
        ),
    )


def frame_for(text: str, user: User, releases_on: bool) -> str:
    """What only the tech admin has: the pencil of the links, the Release tab where releases are on."""
    if not user.is_tech_admin:
        text = SETTINGS.sub("", text)
    if not (user.is_tech_admin and releases_on):
        text = RELEASE_TAB.sub("", text)
    return text


def tick(number: object, form_id: str, t: T) -> str:
    """The box of a requirement that waits for its PO, which says what it is for (Bruno, 02/11/2026: an unnamed box « ne
    se comprend pas bien »): it picks the requirement, « Validate the selection » then shows up at the bottom of the screen."""
    return (
        '<label class="exig-coche" title="%s"><input type="checkbox" name="numeros" value="%s" form="%s" aria-label="%s">'
        "<span>%s</span></label>" % (e(t(TICK_HELP)), e(number), e(form_id), e(t("Valider %s") % number), e(t("Valider")))
    )


def _requirement(x: Mapping[str, object], t: T, english: bool, page: str, form_id: str, cards: str = "") -> str:
    """One requirement in the list of a delivery: its number (linked to its row), its sentence and its state; a box to
    tick for the PO when it waits for them. cards: where the frozen card of a requirement is read (<cards>EX-012/fiche),
    opened in a window over the page (Bruno, 30/10/2026)."""
    state = str(x["etat"])
    box = tick(x["numero"], form_id, t) if form_id and state in ("a-valider", "a-revoir") else ""
    card = ' data-fiche="%s%s/fiche"' % (e(cards), e(x["numero"])) if cards else ""
    return (
        '<li><span class="livree-num">%s<a class="code" href="%s#%s"%s>%s</a></span><span>%s</span>'
        '<span class="badge badge-%s" title="%s">%s</span></li>'
        % (
            box,
            e(page),
            e(x["numero"]),
            card,
            e(x["numero"]),
            exigences._phrase_html(x, english, gras=False),
            exigences.TONS[state],
            e(x.get("detail") or ""),
            e(t(exigences.ETATS[state])),
        )
    )


def delivered(
    numbers: Sequence[str],
    listed: Mapping[str, Mapping[str, object]],
    t: T,
    tn: Callable[[str, int], str],
    english: bool,
    page: str,
    form_id: str = "",
    cards: str = "",
) -> str:
    """The requirements a delivery brought, each with its state (workshop of 21/10/2026: from the delivery, the PO sees
    what was asked and validates it); open while some wait for the PO."""
    found = [listed[n] for n in numbers if n in listed]
    if not found:
        return ""
    waiting = sum(1 for x in found if x["etat"] in ("a-valider", "a-revoir"))
    summary = e(tn("%d exigence(s) livrée(s)", len(found))) + (" &middot; " + e(tn("%d à valider", waiting)) if waiting else "")
    return '<details class="chrono-exig small"%s><summary>%s</summary><ul class="livrees">%s</ul></details>' % (
        " open" if waiting else "",
        summary,
        "".join(_requirement(x, t, english, page, form_id, cards) for x in found),
    )


def prod_deliveries(
    taken: Sequence[Tuple[str, int, datetime]],
    listed: Sequence[Mapping[str, object]],
    t: T,
    tn: Callable[[str, int], str],
    english: bool,
    page: str,
    cards: str = "",
) -> str:
    """Each release that went to production, newest first (workshop of 21/10/2026: « pour chaque release, what's
    new »): the requirements it brought since the previous one. taken: (version, delivery, day), oldest first."""
    if not taken:
        return '<div class="card muted">%s</div>' % e(t("Aucune mise en production enregistrée."))
    rows = []
    before = 0
    for i, (version, delivery, when) in enumerate(taken):
        # what it put in production: the requirements brought since the previous one that are there now (a functional
        # one only once validated: the others wait in dev)
        new = [
            x
            for x in listed
            if isinstance(x.get("livraison"), int) and x["etat"] == "en-prod" and before < int(x["livraison"]) <= delivery  # type: ignore[call-overload]
        ]
        none = t("Aucune exigence nouvelle : des changements techniques seulement.")
        what = (
            '<details class="chrono-exig small"%s><summary>%s</summary><ul class="livrees">%s</ul></details>'
            % (
                " open" if i == len(taken) - 1 else "",
                e(tn("Quoi de neuf : %d exigence(s)", len(new))),
                "".join(_requirement(x, t, english, page, "", cards) for x in new),
            )
            if new
            else '<p class="chrono-exig small muted">%s</p>' % e(none)
        )
        rows.append(
            '<li class="metier"><div class="chrono-quand"><span class="chrono-num">%s</span>%s</div><div>'
            '<div class="chrono-titre">%s</div>%s</div></li>'
            % (
                e(t("Version %s") % version),
                e(day(when, english)),
                e(t("Mise en production des livraisons jusqu'à la %d") % delivery),
                what,
            )
        )
        before = max(before, delivery)
    return '<div class="card"><ul class="chrono">%s</ul></div>' % "".join(reversed(rows))
