"""The console of the tech admin (07/12/2026, Bruno: « le menu est illisible, interminable, sur un 13 pouces je n'arrive
pas en bas »): every screen of the tech admin in the side menu of the kit (.module-nav, it scrolls alone), ranged by
families; a short Tech admin entry in the header, one link per family. Some screens live under another: the Logs under
Applications, the project requests under Planning."""

from __future__ import annotations

import html
from typing import Callable, Dict, List, Mapping, Sequence, Tuple

Entry = Tuple[str, str]  # path, label (French, translated by langue)
Family = Tuple[str, List[Entry]]  # heading ("" for the dashboard alone), entries
Counts = Mapping[str, Tuple[int, str]]  # path: (count, tone of the kit)

DASHBOARD = "/admin"
APPLICATIONS = "/monitoring.html"
PLANNING = "/admin/planning"

# The screens that live under another entry of the console: that entry is the one lit.
UNDER = {"/admin/logs": APPLICATIONS, "/admin/demandes": PLANNING}
TONES = ("danger", "warning", "info")  # worst first


def families(offline: bool, release: bool, advent: bool, models: str) -> List[Family]:
    """The families of the console, in order; a family with nothing is left out. Online nothing is read: no dashboard,
    no Run, no Pilotage."""
    found: List[Family] = [
        ("", [(DASHBOARD, "Tableau de bord")] if offline else []),
        ("Run", [(APPLICATIONS, "Applications"), ("/admin/incidents", "Incidents"), (models, "Modèles IA")] if offline else []),
        ("Livraisons", [("/admin/releases", "Release")] if release else []),
        ("Utilisateurs", [("/admin/acces", "Droits d'accès")]),
        ("Pilotage", [(PLANNING, "Planning"), ("/admin/avis", "Avis du mois")] if offline else []),
        (
            "Portail",
            ([("/admin/ia", "L'IA à la banque")] if offline else [])
            + [("/admin/saison", "Thème de saison")]
            + ([("/adventcalendar?apercu=1", "Calendrier de l'avent")] if advent else []),
        ),
        (
            "Outils",
            ([("/admin/jetons", "Jetons personnels")] if release else [])
            + ([("/admin/synchro", "Synchro des exigences")] if offline else []),
        ),
    ]
    return [(title, entries) for title, entries in found if entries]


def lit(active: str) -> str:
    """The entry of the console a screen lights."""
    return UNDER.get(active, active)


def paths(found: Sequence[Family]) -> List[str]:
    return [path for _, entries in found for path, _ in entries]


def badge(count: int, tone: str) -> str:
    return ' <span class="badge badge-%s">%d</span>' % (tone, count) if count else ""


def family_count(entries: Sequence[Entry], counts: Counts) -> Tuple[int, str]:
    """The counters of a family added up, with the worst tone."""
    found = [counts[path] for path, _ in entries if counts.get(path, (0, ""))[0]]
    tones = [tone for _, tone in found]
    return sum(n for n, _ in found), next((t for t in TONES if t in tones), "")


def nav(found: Sequence[Family], active: str, counts: Counts, base: str, t: Callable[[str], str]) -> str:
    """The side menu of the console."""
    here = lit(active)
    out = '<nav class="module-nav" aria-label="%s"><span class="module-title">%s</span>' % (html.escape(t("Tech admin")), t("Tech admin"))
    for title, entries in found:
        if title:
            out += '<div class="module-nav-group">%s</div>' % html.escape(t(title), quote=False)
        for path, label in entries:
            count, tone = counts.get(path, (0, ""))
            current = ' class="active" aria-current="page"' if path == here else ""
            out += '<a href="%s%s"%s>%s%s</a>' % (base, path, current, html.escape(t(label), quote=False), badge(count, tone))
    return out + "</nav>"


def framed(page: str, side: str) -> str:
    """The page with its content in the module of the kit: the side menu, then the body in place of main.page."""
    start = page.find('<main class="page">')
    end = page.rfind("</main>")
    if start < 0 or end < start:
        return page
    inside = page[start + len('<main class="page">') : end]
    return page[:start] + '<div class="module">' + side + '<main class="module-body">' + inside + "</main></div>" + page[end + 7 :]


def entry(found: Sequence[Family], active: str, counts: Counts, base: str, t: Callable[[str], str]) -> str:
    """The Tech admin entry of the header: the dashboard, then one link per family to its first screen, with the
    counters of the family; the summary carries them all."""
    links = ""
    every: Dict[str, Tuple[int, str]] = {}
    for title, entries in found:
        path, label = entries[0]
        count, tone = family_count(entries, counts)
        every[title or path] = (count, tone)
        links += '<a href="%s%s">%s%s</a>' % (base, path, html.escape(t(title or label), quote=False), badge(count, tone))
    total = sum(n for n, _ in every.values())
    tone = next((x for x in TONES if x in [tn for n, tn in every.values() if n]), "")
    here = lit(active) in paths(found)
    return '<details><summary%s>%s%s</summary><div class="appbar-menu" role="menu">%s</div></details>' % (
        ' class="active"' if here else "",
        html.escape(t("Tech admin")),
        badge(total, tone),
        links,
    )
