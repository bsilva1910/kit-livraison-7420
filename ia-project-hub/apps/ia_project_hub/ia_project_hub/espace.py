"""What the hub brings to every screen of every application (bnp_shared.hub, kit 0.23.0), doors 14, 16, 17 and 21 of the
advent calendar (December 2026). One address asked from server to server, at the monitoring token: the application says
who is signed in and its version, the hub alone decides what is open that day. Before its day each part is the tech
admin's alone (TECH_ADMINS of the hub), in preview; a preview keeps nothing but a trial.

    told         what there is for a person on a version of an application: help, news, preferences, head
    did          what a person did: a request for help, the news shown, a preference
    requests     the requests for help of some projects, the newest first, in one query
    settle       a request dealt with, or open again
    news_of      the requirements delivered since the version a person last saw, in both languages; never an invented text
    figures      the use of one application as the portal shows it, from the figures of its monitoring
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ia_project_hub import avent, exigences, langue, modifications, portail, releases
from ia_project_hub.access import AdminError, person
from ia_project_hub.models import HelpRequest, Incident, NewsSeen, Preference, Release
from ia_project_hub.pages import Site

HELP, PREFERENCES, NEWS, USAGE = 14, 16, 17, 21  # their doors
HEAD_EVERYWHERE = 16  # the head of a person in the applications (the hub draws it in its own badge from the 9th)
HUB = "ia_project_hub"
KINDS: Dict[str, str] = {"problem": "Problème signalé", "question": "Question au PO"}
THEMES = ("light", "dark", "seasonal")
WORD_MAX = 1000
A_DAY = 20  # requests for help of one person in a day
LINES = 3
LINE_MAX = 160
HEAD_MAX = 32 * 1024
APP = re.compile(r"[a-z0-9_-]{1,60}")
VERSION = re.compile(r"[0-9A-Za-z.+-]{0,40}")
SURPRISE = re.compile(r"(?i)(?:à partir du|du) (\d{1,2})(?:er)? (?:au \d{1,2} )?décembre")
CUTS = (" ; ", " : ", " (", ". ", ", ")
Head = Callable[[Session, str], str]


def no_head(db: Session, login: str) -> str:
    """Nobody has a head yet."""
    return ""


def opened(day: int, today: date, tech_admin: bool) -> bool:
    return tech_admin or avent.revealed(day, today)


def preview(day: int, today: date) -> Dict[str, Any]:
    """The sentence of a preview, in both languages; nothing once its day has come."""
    if avent.revealed(day, today):
        return {}
    when = datetime(avent.YEAR, avent.MONTH, day)
    text = "Aperçu : visible de tous le %s"
    return {"preview": {lang: langue.t(lang, text) % portail.day(when, lang == langue.EN) for lang in (langue.FR, langue.EN)}}


def project_of(site: Site, app: str) -> Optional[str]:
    """The project of an application, from its short name (tprm_platform, bnp_data_app)."""
    depot = app.replace("_", "-")
    return site.project_of(depot) or site.project_of(depot.removesuffix("-app"))


def short(text: str) -> str:
    """A requirement on one line: whole when it fits, otherwise cut where a clause ends, and said cut."""
    line = " ".join(exigences.texte_seul(text).split())
    line = line[:1].upper() + line[1:]
    if len(line) <= LINE_MAX:
        return line
    part = line[:LINE_MAX]
    for mark in CUTS:
        at = part.rfind(mark)
        if at >= LINE_MAX // 3:
            return part[:at].rstrip() + "…"
    return part.rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def _deliveries(found: Mapping[str, Any]) -> List[int]:
    return [int(x[0]) for x in found.get("livraisons") or ()]


def news_of(site: Site, project: str, since: Optional[int], current: int, today: date) -> Tuple[List[Dict[str, str]], int, int]:
    """(the first LINES requirements, how many more, the last delivery the hub knows) delivered after « since » up to
    « current » ; since None (never seen): those of the current delivery alone. Functional ones, not cancelled, the
    newest first, as the repository wrote them, in French and in English. One that says « à partir du 21 décembre » waits
    for that day: a surprise of the calendar is never told before its door."""
    french = modifications.surveyed(langue.folder(site.folder, langue.FR)).get(project, [])
    english = {x["numero"]: x for x in modifications.surveyed(langue.folder(site.folder, langue.EN)).get(project, [])}
    first = current - 1 if since is None else since
    known = max((n for x in french for n in _deliveries(x)), default=0)
    chosen = []
    for x in french:
        came = [n for n in _deliveries(x) if first < n <= current]
        waits = SURPRISE.search(str(x["veux"]))
        if waits and not avent.revealed(int(waits.group(1)), today):
            continue
        if came and x.get("type") == "fonctionnelle" and x.get("etat") != "annulee":
            chosen.append((-max(came), str(x["numero"]), x))
    chosen.sort(key=lambda y: y[:2])
    lines = [{langue.FR: short(str(x["veux"])), langue.EN: short(str(english.get(number, x)["veux"]))} for _n, number, x in chosen[:LINES]]
    return lines, max(0, len(chosen) - LINES), known


def _news(
    db: Session, site: Site, hub_url: str, app: str, version: str, login: str, today: date, now: datetime
) -> Optional[Dict[str, Any]]:
    project = project_of(site, app)
    depot = app.replace("_", "-")
    current = releases.delivery_of(Release(version=version), site.majors.get(depot))
    if project is None or not current:
        return None
    seen = db.get(NewsSeen, (login, app))
    lines, more, known = news_of(site, project, seen.delivery if seen else None, current, today)
    if lines:
        url = "%s/projets/%s-livraisons.html" % (hub_url.rstrip("/"), project)
        return {"version": version, "lines": lines, "more": more, "url": url, **preview(NEWS, today)}
    if seen is None and current <= known and avent.revealed(NEWS, today):  # nothing to tell of it: the next one is the first
        db.add(NewsSeen(login=login, app=app, version=version, delivery=current, seen_at=now))
    return None


def told(
    db: Session,
    site: Site,
    hub_url: str,
    who: Mapping[str, str],
    tech_admins: Sequence[str],
    today: date,
    now: datetime,
    head: Head = no_head,
) -> Dict[str, Any]:
    """who: {"app", "version", "login"}, checked (asked) or the hub's own. Nothing of anybody else."""
    app, version, login = who["app"], who["version"], who["login"]
    tech = login in set(tech_admins)
    out: Dict[str, Any] = {"version": version}
    if opened(HELP, today, tech) and project_of(site, app) is not None:
        out["help"] = {"word_max": WORD_MAX, **preview(HELP, today)}
    if opened(PREFERENCES, today, tech):
        kept = db.get(Preference, login)
        out["preferences"] = {"theme": kept.theme if kept else "", "language": kept.language if kept else ""}
    if opened(NEWS, today, tech):
        found = _news(db, site, hub_url, app, version, login, today, now)
        if found is not None:
            out["news"] = found
    # the hub draws the head in its own badge (menu_compte.html): sent to it too, the kit added a second one, and kept a
    # head taken off in the tab for five minutes (Bruno, 09/12/2026)
    if app != HUB and opened(HEAD_EVERYWHERE, today, tech):
        drawn = head(db, login)
        if drawn.startswith("<svg") and len(drawn) <= HEAD_MAX:
            out["avatar"] = drawn
    return out


def _ask_help(db: Session, site: Site, who: Mapping[str, str], name: str, sent: Mapping[str, str], today: date, now: datetime) -> None:
    project = project_of(site, who["app"])
    kind, word = sent.get("kind", ""), sent.get("word", "").strip()
    if project is None or kind not in KINDS:
        raise AdminError("Cette demande n'a pas pu être lue.")
    if not word:
        raise AdminError("Écrivez votre message.")
    if len(word) > WORD_MAX:
        raise AdminError("Votre message tient en %d caractères au plus.", WORD_MAX)
    midnight = datetime(now.year, now.month, now.day)
    asked = select(func.count(HelpRequest.id)).where(HelpRequest.login == who["login"], HelpRequest.sent_at >= midnight)
    opened = select(func.count(Incident.id)).where(
        Incident.origin == "utilisateur", Incident.opened_by == who["login"], Incident.started_at >= midnight
    )
    if sum(db.execute(select(asked.scalar_subquery(), opened.scalar_subquery())).one()) >= A_DAY:
        raise AdminError("Vous avez déjà envoyé %d demandes aujourd'hui : écrivez à l'équipe.", A_DAY)
    screen = " ".join(sent.get("screen", "").split())[:120]
    path = sent.get("path", "").split("?", 1)[0].split("#", 1)[0][:300]  # never what follows: it may hold data
    env = sent.get("env", "")[:20]
    trial = not avent.revealed(HELP, today)
    if kind == "problem" and not trial:  # an incident since 07/12/2026: the tech admins deal with it, the PO sees it
        _report(db, project, who, name, word, screen, path, env, now)
        return
    db.add(
        HelpRequest(
            app=who["app"],
            project=project,
            kind=kind,
            word=word,
            screen=screen,
            path=path,
            version=who["version"],
            env=env,
            login=who["login"],
            name=name or who["login"],
            trial=trial,
            sent_at=now,
        )
    )


def _report(
    db: Session, project: str, who: Mapping[str, str], name: str, word: str, screen: str, path: str, env: str, now: datetime
) -> None:
    """A problem a person reports from a screen (Bruno, 07/12/2026: « un user doit pouvoir ouvrir un incident aussi »): an
    incident to classify, P3, in the incidents of the tech admins and on the Summary of its project for the PO."""
    where = env.lower() or "prod"
    db.add(
        Incident(
            key="%s:%s" % (project, where),
            name=project,
            env=where[:10],
            kind="appli",
            cause="",
            detail=("%s\n\n%s" % (word, screen) if screen else word)[:4000],
            started_at=now,
            seen_at=now,
            actions="[]",
            told="[]",
            closed_by="",
            note="",
            origin="utilisateur",
            category="a_classer",
            state="nouveau",
            impact=2,
            urgency=2,
            priority=3,
            project="" if project == "hub" else project,  # the hub: its incidents are the tech admin's alone
            opened_by=who["login"][:200],
            opened_by_name=(name or who["login"])[:200],
            title=" ".join(word.split())[:120],
            path=path,
            version=who["version"][:40],
        )
    )


def prefer(db: Session, login: str, now: datetime, theme: str = "", language: str = "") -> None:
    """Keep the theme, the language, or both; "" leaves what is there."""
    if (theme and theme not in THEMES) or (language and language not in langue.LANGUES) or not (theme or language):
        raise AdminError("Ce choix n'existe pas.")
    kept = db.get(Preference, login)
    if kept is None:
        kept = Preference(login=login, theme="", language="")
        db.add(kept)
    kept.theme, kept.language, kept.changed_at = theme or kept.theme, language or kept.language, now


def did(
    db: Session,
    site: Site,
    who: Mapping[str, str],
    name: str,
    action: str,
    sent: Mapping[str, str],
    tech_admins: Sequence[str],
    today: date,
    now: datetime,
) -> None:
    """Keep what a person did, or refuse it in words (AdminError): closed that day, unknown, too long."""
    tech = who["login"] in set(tech_admins)
    door = {"help": HELP, "preferences": PREFERENCES, "news-seen": NEWS}.get(action)
    if door is None or not opened(door, today, tech):
        raise AdminError("Ce n'est pas encore ouvert.")
    if action == "help":
        _ask_help(db, site, who, name, sent, today, now)
    elif action == "preferences":
        prefer(db, who["login"], now, sent.get("theme", ""), sent.get("language", ""))
    elif avent.revealed(NEWS, today):  # a preview is shown again
        current = releases.delivery_of(Release(version=who["version"]), site.majors.get(who["app"].replace("_", "-")))
        if sent.get("seen") != who["version"] or not current:
            raise AdminError("Cette version n'est pas celle de l'application.")
        db.merge(NewsSeen(login=who["login"], app=who["app"], version=who["version"], delivery=current, seen_at=now))


def asked(body: object) -> Tuple[Dict[str, str], str, str, Dict[str, str]]:
    """(who, name, action, the rest) of what an application sent, every value a short text."""
    if not isinstance(body, dict) or not all(isinstance(k, str) and isinstance(v, str) and len(v) <= 4 * WORD_MAX for k, v in body.items()):
        raise AdminError("Cette demande n'a pas pu être lue.")
    sent = {str(k): str(v) for k, v in body.items()}
    app, version, login, name = (sent.pop(k, "") for k in ("app", "version", "login", "name"))
    user = person(login, name)
    if not APP.fullmatch(app) or not VERSION.fullmatch(version) or not 0 < len(user.login) <= 200 or len(name) > 200:
        raise AdminError("Cette demande n'a pas pu être lue.")
    return {"app": app, "version": version, "login": user.login}, user.name, sent.pop("action", ""), sent


def requests(db: Session, projects: Sequence[str], trials: bool) -> List[HelpRequest]:
    """Those still open first, then the newest; a trial of the tech admin is for them alone."""
    query = select(HelpRequest).where(HelpRequest.project.in_(projects))
    if not trials:
        query = query.where(HelpRequest.trial.is_(False))
    return list(db.scalars(query.order_by(HelpRequest.done_at.is_not(None), HelpRequest.sent_at.desc(), HelpRequest.id.desc()).limit(500)))


def settle(db: Session, number: int, projects: Sequence[str], by: str, now: datetime) -> None:
    found = db.get(HelpRequest, number)
    if found is None or found.project not in projects:
        raise AdminError("Cette demande n'existe pas.")
    if found.done_at is None:
        found.done_at, found.done_by = now, by
    else:
        found.done_at, found.done_by = None, None


def figures(found: object) -> Optional[Dict[str, Any]]:
    """What the portal shows of the « usage » of one application: today, the last days and a bar for each of the last 14;
    None when it says nothing that can be read."""
    if not isinstance(found, Mapping):
        return None
    daily = found.get("daily")
    if not isinstance(daily, list):
        return None
    try:
        days = [(str(x["day"]), max(0, int(x["users"]))) for x in daily][-30:]
        total = {"users": int(found.get("users") or 0), "returning": int(found.get("returning") or 0), "days": int(found.get("days") or 30)}
    except KeyError, TypeError, ValueError, OverflowError:
        return None
    last = days[-14:]
    high = max((n for _d, n in last), default=0) or 1
    return {**total, "today": days[-1][1] if days else 0, "bars": [(d, n, round(100 * n / high)) for d, n in last]}
