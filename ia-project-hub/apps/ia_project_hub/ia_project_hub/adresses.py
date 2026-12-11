"""The addresses of the deliverables: where the four links of a project, Proto, Dev, UAT and Prod, go.

Proto is the prototype (its repository, env "proto"); Dev, UAT and Prod are the implementation on the dev server, on the
acceptance server and in production (same repository, envs "dev", "uat" and "prod"; Bruno, 21/10/2026: « une entrée
prototype, dev, uat, prod. Pour la prod c'est l'actuel lien int »; from 16 to 21/10/2026, three links: Proto, Dev and
Int (Prod), env "int"; before, a dev and a prod address per deliverable).

Before 16/10/2026 each browser kept them in its localStorage (hub.js): another browser, another workstation or a cleaned
storage, and every link went back to http://localhost:<port>. Since then the application keeps them in hub_addresses,
once for everybody who opens the portal on this server:

    read      {depot: {"proto"|"dev"|"uat"|"prod": url}}, what is set (nothing set = the address written in the page);
              an environment switched off reads "" (switched_off): no link, no status (Monitoring and Release: monitored)
    stored    every address set, active or not, and the environments switched off: what the pencil shows
    monitored every address set, active or not (Bruno, 01/12/2026: « à partir du moment où ils sont renseignés, qu'ils
              soient actifs ou pas, monitoring et release doivent afficher le statut ») ; Active only says where links
              show (the hub, the portal); an environment switched off with no address set reads "" (nothing to read)
    to_implementation  at start: the Dev, UAT and Prod links set on a prototype go to the implementation that came
              after it (28/10/2026: HC Monitoring, deployed in dev from its prototype, then given its implementation)
    save      the form of the pencil of a project: an empty field takes its address out, "defaut" takes them all out; the
              Active box of each environment (Bruno, 22/10/2026: « on n'affiche que l'actif »)
    served    a page as written by build.py, with the addresses set: links sent to them (label kept, the UAT and Prod
              links shown), the links of an environment switched off hidden, the fields of the pencil filled, the CSRF
              token and the message in their place, and the mark data-adresses="serveur" on <main> that tells hub.js the
              server did it (hub.js only keeps its localStorage for a page opened from a folder, without the application)

Online (caravelio.net) the pages go through pages.online instead: no Settings there.
"""

from __future__ import annotations

import html
import re
import urllib.parse
from datetime import datetime
from typing import Collection, Dict, Mapping, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub.access import AdminError, User
from ia_project_hub.models import Address

ENVS = ("proto", "dev", "uat", "prod")
ENV = "|".join(ENVS)
MARK = 'data-adresses="serveur"'
CSRF_MARK = "<!--hub:csrf-->"
STATE = '<span class="small muted" id="etat"></span>'
# A link to a deliverable (home badges, Summary tab) and a field of the Settings form, as build.py writes them
LINK = re.compile(r'<a ([^>]*\bdata-adresse="([\w-]+)" data-env="(%s)"[^>]*)>(.*?)</a>' % ENV, re.S)
FIELD = re.compile(r'<input ([^>]*\bname="(%s):([\w-]+)"[^>]*)>' % ENV)
BOX = re.compile(r'<input ([^>]*\bname="actif:(%s):([\w-]+)"[^>]*)>' % ENV)
KEY = re.compile(r"(%s):([\w-]{1,60})" % ENV)
# The « Access to... » menu of a home card: hidden when every environment in it is switched off
ACCESS = re.compile(r'<details class="menu-local acces-env">(.*?)</details>', re.S)
Addresses = Dict[str, Dict[str, str]]
Off = Set[Tuple[str, str]]  # (depot, env) switched off


def concerned(text: str) -> bool:
    return "data-adresse=" in text or CSRF_MARK in text


def stored(db: Session) -> Tuple[Addresses, Off]:
    """Every address set, active or not (the fields of the pencil), and the environments switched off."""
    found: Addresses = {}
    off: Off = set()
    for row in db.scalars(select(Address)).all():
        if row.url:
            found.setdefault(row.depot, {})[row.env] = row.url
        if not row.active:
            off.add((row.depot, row.env))
    return found, off


def read(db: Session) -> Addresses:
    """The addresses that count: an environment switched off reads "", which no link, status or monitoring takes."""
    out: Addresses = {}
    for row in db.scalars(select(Address)).all():
        out.setdefault(row.depot, {})[row.env] = row.url if row.active else ""
    return out


def monitored(db: Session) -> Addresses:
    """What Monitoring and Release read: every address set, active or not; switched off without an address, ""."""
    out: Addresses = {}
    for row in db.scalars(select(Address)).all():
        out.setdefault(row.depot, {})[row.env] = row.url
    return out


def to_implementation(db: Session, implementations: Mapping[str, str]) -> int:
    """{prototype: implementation}: the Dev, UAT and Prod rows of the prototype go to the implementation when it has
    none for that environment (else they stay, harmless); Proto stays on the prototype. Returns how many moved."""
    rows = list(db.scalars(select(Address)).all())
    taken = {(row.depot, row.env) for row in rows}
    moved = 0
    for row in rows:
        target = implementations.get(row.depot)
        if target and row.env != "proto" and (target, row.env) not in taken:
            taken.add((target, row.env))
            row.depot = target
            moved += 1
    return moved


def switched_off(addresses: Mapping[str, Mapping[str, str]], depot: str, env: str) -> bool:
    return (addresses.get(depot) or {}).get(env) == ""


def readable(url: str) -> bool:
    """A host and a port urllib can read, none of the characters an address never holds as they are."""
    try:
        parts = urllib.parse.urlsplit(url)
        return bool(parts.hostname) and (parts.port is None or parts.port > 0) and not re.search(r"""[\\"<>]""", url)
    except ValueError:
        return False


def save(db: Session, form: Mapping[str, str], user: User, now: datetime, reset: bool = False) -> int:
    """The fields proto:<depot> / dev:<depot> / uat:<depot> / prod:<depot> of the form, each with its box
    actif:<env>:<depot> (unticked = not sent; a form without the mark "actifs", written before the boxes, leaves every
    environment active); returns how many addresses are set after it."""
    boxes = "actifs" in form
    wanted: Dict[tuple, Tuple[str, bool]] = {}
    for key, value in form.items():
        m = KEY.fullmatch(key)
        if m is None:
            continue
        url = "" if reset else " ".join(value.split())
        if url and not re.match(r"https?://\S+$", url):
            raise AdminError("Une adresse commence par http:// ou https:// : %s", url)
        if url and not readable(url):
            raise AdminError("Une adresse illisible : %s", url[:100])
        if len(url) > 500:
            raise AdminError("Une adresse de plus de 500 caractères : %s", url[:40] + "...")
        wanted[(m.group(2), m.group(1))] = (url, reset or not boxes or "actif:%s" % key in form)
    if not wanted:
        raise AdminError("Aucun livrable dans le formulaire.")
    rows = {(row.depot, row.env): row for row in db.scalars(select(Address)).all()}
    for (depot, env), (url, active) in wanted.items():
        row = rows.get((depot, env))
        if not url and active:  # the address written in the page, active: nothing to keep
            if row is not None:
                db.delete(row)
            continue
        if row is None:
            db.add(Address(depot=depot, env=env, url=url, active=active, changed_by=user.name, changed_at=now))
        elif (row.url, row.active) != (url, active):
            row.url, row.active, row.changed_by, row.changed_at = url, active, user.name, now
    return sum(1 for url, _ in wanted.values() if url)


def served(text: str, addresses: Addresses, csrf: str = "", message: str = "", off: Collection[Tuple[str, str]] = ()) -> str:
    """The page with the addresses set, marked as done by the server; off: the environments switched off."""

    def link(m: re.Match[str]) -> str:
        attributes, depot, env, inside = m.groups()
        if (depot, env) in off:
            return m.group(0) if re.search(r"\shidden\b", attributes) else "<a %s hidden>%s</a>" % (attributes, inside)
        url = addresses.get(depot, {}).get(env)
        if not url:
            return m.group(0)
        href = 'href="%s"' % html.escape(url)
        attributes = re.sub(r'\bhref="[^"]*"', lambda _: href, attributes) if "href=" in attributes else href + " " + attributes
        attributes = re.sub(r"\s+\bhidden\b", "", attributes)
        shown = inside if "data-garder-texte" in attributes else html.escape(re.sub(r"^https?://", "", url).rstrip("/"))
        return "<a %s>%s</a>" % (attributes, shown)

    def field(m: re.Match[str]) -> str:
        attributes, env, depot = m.groups()
        url = addresses.get(depot, {}).get(env)
        if not url:
            return m.group(0)
        return "<input %s>" % re.sub(r'\bvalue="[^"]*"', lambda _: 'value="%s"' % html.escape(url), attributes)

    def box(m: re.Match[str]) -> str:
        attributes, env, depot = m.groups()
        if (depot, env) not in off:
            return m.group(0)
        return "<input %s>" % re.sub(r"\s+\bchecked\b", "", attributes)

    def access(m: re.Match[str]) -> str:
        shown = [x for x in re.findall(r"<a ([^>]*)>", m.group(1)) if not re.search(r"\shidden\b", x)]
        return m.group(0) if shown else m.group(0).replace("<details ", "<details hidden ", 1)

    text = text.replace('<main class="page">', '<main class="page" %s>' % MARK, 1)
    text = ACCESS.sub(access, BOX.sub(box, FIELD.sub(field, LINK.sub(link, text))))
    if CSRF_MARK in text:
        text = text.replace(CSRF_MARK, '<input type="hidden" name="csrf" value="%s">' % html.escape(csrf))
        if message:
            text = text.replace(STATE, STATE.replace("></span>", ">%s</span>" % html.escape(message)))
    return text
