"""The pages written by tools/build.py, served to everybody alike: everybody sees everything (since 30/09/2026); the
Tech admin menu and the Settings tab are for the tech admin (20/10/2026).

build.py leaves three places for the application: <!--hub:user--> (the account menu), <!--hub:admin--> (the Tech admin
menu) and, in _cadre.html, <!--hub:contenu--> (the screens of the application itself). The marks it still writes around
the fragments of a project (<!--projet:key-->), the Projects part (<!--hub:projets-->) and the AI usage
(<!--hub:reserve-->) are left as they are: invisible comments. pages-projets.json names the projects.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Mapping, Optional

from bnp_ui.env import Mark
from bnp_ui.season import PATH

from bnp_shared import hub as shared_hub
from ia_project_hub import langue
from ia_project_hub import site as site_files

# A link to a deliverable at the address of the workstation (home badges, Proto and Dev of the Infos tab), as build.py
# writes it
DELIVERABLE = re.compile(r'<a ([^>]*\bdata-adresse="([\w-]+)" data-env="(?:proto|dev)"[^>]*)>(.*?)</a>', re.S)
# Online, what only makes sense on the workstation goes: the UAT and Prod links (set with the pencil of the Summary) and
# the Settings tab of the pages written before 21/10/2026
PROD_LINK = re.compile(r'<a [^>]*\bdata-env="(?:uat|prod)"[^>]*>.*?</a>', re.S)
SETTINGS_TAB = re.compile(r'<a href="[\w-]+-reglages\.html"[^>]*>.*?</a>', re.S)
SETTINGS_PAGE = re.compile(r"(^|/)[\w-]+-reglages\.html$")
# Online, no Monitoring either: the applications it reads are those of the server of the bank
MONITORING_ENTRY = re.compile(r'<a href="[^"]*monitoring\.html"[^>]*>.*?</a>', re.S)
# The tab icon and the body of a page, as build.py writes them (marked)
ICON = re.compile(r'(<link rel="icon" href="[^"]*assets/)favicon\.svg')
BODY = re.compile(r"<body[^>]*>")
THEME_SCRIPT = re.compile(r'<script src="[^"]*theme\.js[^"]*"></script>')
# The sentence of the band, in French (its English through langue.EN_TEXTES): the environment, without « pas la
# production » (Bruno, 26/10/2026: « on est pas débiles »), which the kit still says
BANNERS = {"dev": "Environnement de développement", "demo": "Démonstration - données fictives", "uat": "Environnement de recette (UAT)"}


@dataclass(frozen=True)
class Site:
    folder: Path
    projects: Dict[str, str]  # key: name, in the order of the portal
    # key: {"prototype": depot or None, "implementation": depot or None}
    depots: Dict[str, Dict[str, Optional[str]]] = field(default_factory=dict)
    statuses: Dict[str, str] = field(default_factory=dict)  # key: the status the survey knows (statuts.py)
    ports: Dict[str, int] = field(default_factory=dict)  # depot: its port on the workstation (http://localhost:<port>)
    # depot: the delivery that started each major version ({"1": 451}, tools/delivery/majeures.json of the repository)
    majors: Dict[str, Dict[str, int]] = field(default_factory=dict)

    @classmethod
    def read(cls, folder: Path) -> Site:
        data = site_files.decoded(folder / "pages-projets.json", {})
        return cls(
            folder,
            dict(data.get("projets", {})),
            dict(data.get("depots", {})),
            dict(data.get("statuts", {})),
            dict(data.get("ports", {})),
            dict(data.get("majeures", {})),
        )

    def implementation(self, project: str) -> Optional[str]:
        return (self.depots.get(project) or {}).get("implementation")

    def deployed(self, project: str) -> Optional[str]:
        """The repository behind the Dev, UAT and Prod links: the implementation, else the prototype deployed as it is
        (Bruno, 22/10/2026: « je viens de déployer HC Monitoring en dev »)."""
        found = self.depots.get(project) or {}
        return found.get("implementation") or found.get("prototype")

    def project_of(self, depot: str) -> Optional[str]:
        """The project of a repository (its implementation or its prototype)."""
        return next((key for key, found in self.depots.items() if depot in (found or {}).values()), None)

    def frame(self, base: str, title: str, body: str, user_menu: str, admin_menu: str = "") -> str:
        """A screen of the application in the frame of the pages: same header, same menu, same footer."""
        path = self.folder / "_cadre.html"
        text = path.read_text(encoding="utf-8") if path.is_file() else "<!doctype html><title>__TITRE__</title><!--hub:contenu-->"
        text = text.replace("__BASE__", base).replace("__TITRE__", html.escape(title))
        return fill(text.replace("<!--hub:contenu-->", body), user_menu, admin_menu)


def online(text: str, links: Mapping[str, str]) -> str:
    """The hub served online (caravelio.net): each link to a deliverable goes to its online address, its label kept; a
    deliverable that has none loses its link (21/10/2026: an entry of the « Access to... » menu, a button of the project).
    The UAT and Prod links, the pencil of the links and the Monitoring entry, which only make sense on the workstation
    and the server of the bank, are taken out."""

    def one(m: re.Match[str]) -> str:
        attributes, depot, inside = m.group(1), m.group(2), m.group(3)
        url = links.get(depot)
        if not url:
            return ""
        attributes = re.sub(r'\bhref="[^"]*"', lambda _: 'href="%s"' % html.escape(url), attributes)
        shown = inside if "data-garder-texte" in attributes else html.escape(re.sub(r"^https?://", "", url).rstrip("/"))
        return "<a %s>%s</a>" % (attributes, shown)

    text = MONITORING_ENTRY.sub("", SETTINGS_TAB.sub("", PROD_LINK.sub("", text)))
    return DELIVERABLE.sub(one, text)


def fill(text: str, user_menu: str, admin_menu: str = "") -> str:
    """The page with the account menu in its place, and the Tech admin menu for a tech admin (20/10/2026)."""
    return text.replace("<!--hub:user-->", user_menu).replace("<!--hub:admin-->", admin_menu)


def seasoned(text: str, base: str, fresh: bool = False, hub: bool = False) -> str:
    """Where theme.js reads the season of the Seasonal theme (kit 0.13.0): /saison.json of the hub itself, named just
    before theme.js. build.py writes the pages without it, like the environment mark; a page without theme.js (a page
    copied as it is) stays untouched. fresh: theme.js asks again at once (the screen of the tech admin right after a
    change), instead of the season it kept for a quarter of an hour. And where theme.js asks what the hub has for the
    person (espace.py, kit 0.23.0), as in every application; hub false: not named (online)."""
    meta = '<meta name="bnp-ui-season-source" content="%s%s"%s>\n' % (html.escape(base), PATH, " data-fresh" if fresh else "")
    if hub:
        meta += '<meta name="bnp-ui-hub" content="%s%s">\n' % (html.escape(base), shared_hub.PATH)
    return THEME_SCRIPT.sub(lambda m: meta + m.group(0), text, count=1)


def marked(text: str, mark: Mark, lang: str = langue.EN) -> str:
    """Where the portal runs, seen at a glance (kit 0.12.0, Bruno 26/10/2026): the environment first in the tab title,
    its tab icon, and outside production its band above the header (the badge is in the account menu). build.py writes
    the pages without it: they do not know the server they will be served by. A page copied as it is (carousels,
    prototypes, Power BI guide) has not the icon of the portal and stays untouched."""
    if not mark.label or not ICON.search(text):
        return text
    text = text.replace("<title>", "<title>%s - " % html.escape(mark.label), 1)
    text = ICON.sub(lambda m: m.group(1) + mark.icon, text, count=1)
    band = '<div class="env-banner %s"><strong>%s</strong> %s</div>' % (
        mark.css,
        html.escape(mark.label),
        html.escape(langue.t(lang, BANNERS[mark.key])),
    )
    return BODY.sub(lambda m: m.group(0) + "\n" + band, text, count=1)


HTML_TAG = re.compile(r"<html\b")


def snow_preview(text: str, on: bool) -> str:
    """Snow on demand (kit 0.19.0, door 4 of the advent calendar) is revealed to all on 4 December 2026; the tech admin
    tries it before, in the hub as in any application: <html data-neige-apercu> arms the word « neige » for him. Never
    for the others (Bruno, 30/11/2026). build.py writes the pages without it."""
    return HTML_TAG.sub("<html data-neige-apercu", text, count=1) if on else text


SNOW_SCRIPTS = ("neige-page.js", "neige.js")


def snowed(text: str, base: str, version: Callable[[str], str]) -> str:
    """Snow on demand on a page copied as it is (carousels, Power BI guide), which has not theme.js (Bruno, 03/12/2026:
    « n'importe quel écran »): neige.js, the part of theme.js that build.py takes out of the kit, and what a carousel
    needs around it (neige-page.js). A page with theme.js stays untouched."""
    if THEME_SCRIPT.search(text):
        return text
    scripts = "".join('<script src="%s/assets/%s?v=%s"></script>\n' % (html.escape(base), name, version(name)) for name in SNOW_SCRIPTS)
    head, mark, tail = text.rpartition("</body>")
    return head + scripts + mark + tail if mark else text


FOOTER = re.compile(r'(<footer class="foot"><div class="foot-inner">.*?)(\s*</div></footer>)', re.S)


def contacted(text: str, mail: str, lang: str = langue.EN) -> str:
    """« Contact the team » at the bottom right of every page (Bruno, 30/11/2026: « toutes les applis doivent avoir en
    bas à droite et dans le badge en haut à droite l'entrée contact the team »), a mailto to CONTACT_MAIL as in the
    other applications; the account menu has it already. build.py writes the footer without it: the address is the
    server's. A page without the footer of the portal (carousels, prototypes) stays untouched."""
    link = '<a href="mailto:%s">%s</a>' % (html.escape(mail), html.escape(langue.t(lang, "Contacter l'équipe")))

    def one(found: re.Match[str]) -> str:
        inside = found.group(1)
        if '<div class="foot-actions">' in inside:
            return inside.replace('<div class="foot-actions">', '<div class="foot-actions">' + link + " ", 1) + found.group(2)
        return inside + '<div class="foot-actions">' + link + "</div>" + found.group(2)

    return FOOTER.sub(one, text, count=1) if mail else text
