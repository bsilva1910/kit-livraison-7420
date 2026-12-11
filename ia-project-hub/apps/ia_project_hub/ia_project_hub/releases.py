"""The releases of the applications, from the production hub (workshop of 21/10/2026, Bruno: « je viendrais charger un
zip, il reconnaîtrait le projet, la version, via le monitoring on sait si elle est déjà déployée ou pas et ensuite on
demande à la faire déployer en dev »).

    drop      the zip of zip-livraison.ps1, dropped by the tech admin: its pyproject.toml gives the repository (its name)
              and the version (0.<delivery>.0); the repository gives the project: its implementation or its
              prototype (26/10/2026). Kept in
              <DATA_DIR>/releases/<depot>/<depot>-<version>.zip: one folder per repository, tprm-platform and
              tprm-platform-proto, never the key of the project (Bruno, 26/10/2026: « le répertoire correspondant au
              nom du projet : tprm-platform ou tprm-platform-proto et pas simplement tprm » ; an implementation and its
              prototype are separate technical projects). Before, releases/<project>/ (same day) and, earlier, all in
              releases/ as <depot>-<version>-<id>.zip: tidy moves them. Several at once from the Release page of the
              Tech admin menu (Bruno, 03/11/2026: « dropper plusieurs zip et que ça me demande si je veux les ask for
              dev direct plutôt que de passer par chaque projet ») : each recognised or refused on its own, then one
              window asks for dev those that can be (not_for_dev). A version never changes its zip: a corrected zip of
              a delivery comes under its own number (Bruno, 03/11/2026: « ça incrémenterait le dernier chiffre 0.34.1
              ... 0.34.2 vu que ça reste la même version »), written in its pyproject.toml where the zip is made, and
              follows the road of any version, dev then prod. Not while the prod still waits for another version of
              that delivery (prod_waits): the job would deliver the zip being corrected.
    ask       asked for the development server, then for production; never for an environment that already runs
              that version, unless the tech admin forces it again in dev (Bruno, 29/10/2026: « forcer la
              relivraison en dev », after a window saying it was delivered already: "forcee" in a-livrer.json). Prod
              once asked in dev, after a window where the tech admin says the dev was validated ("dev_valide" in
              a-livrer.json; Bruno, same day: « une modale qui demande si le dev a bien été validé »)
    pending   what the Jenkins job of the integrator has to deliver, written in <DATA_DIR>/releases/a-livrer.json at
              every change (Bruno, 22/10/2026: « un fichier un peu structuré en JSON qui lui dise voici les fichiers qui
              sont à livrer ») : for each project and environment, the latest version asked and not delivered yet
              (neither written delivered by the job nor seen in service, 29/10/2026), with its zip, relative to
              that folder. The job reads the folder on the server: no address to fetch (26/10/2026, Bruno: the /jenkins
              addresses pointed to a folder that does not exist on the server of the bank). Each line
              names the PO of the project and their co-POs: UID, first name, last name and e-mail (28/10/2026,
              Baptiste Cuchet, the integrator: « ajouter l'adresse email du PO » to tell them the update is in;
              Bruno: « l'uid, le mail, le nom et prenom du PO »).
    sweep     the application reads a-livrer.json every SWEEP_SECONDS, without waiting for a Release page (Bruno,
              30/10/2026: « il faudrait lire rapidement que c'est livré ») : a delivered line leaves the file, which
              is empty when nothing is left to deliver.
    harvest   the job writes back into a-livrer.json when it delivered a line: livree_le and livree_par (29/10/2026,
              Marc Poisson of the CTO Office). The hub reads them before every rewrite and on the release screens,
              keeps them in the audit (« Livrée par Jenkins ») and takes the line out of the file: it holds only
              what is still to deliver (Bruno, same day: « le fichier a-livrer ne contient que ce qui est à
              livrer »). A file the job wrote back over a newer one is written again.
    history   the requests that left a-livrer.json, in historique.json beside it (Bruno, same day: « on historise les
              livraisons déjà passées »), most recent first: delivered by the job, in service, or replaced by another
              request before; a redelivered version has a line per request. Rebuilt from the audit at every rewrite:
              nothing is lost if a file is removed.
    seen      the monitoring answers the version asked for an environment: the request is done (« En service »);
              a forced one only once the application started again after it (started_at of its card)
    intervene a delivery that went wrong, or done by hand, noted by the tech admin on the request it closes (Bruno,
              30/10/2026: the hub taken back from 262 to 257 never started, so it could not deliver anything; it was
              delivered again by hand, and the request of 257 stayed « asked », nothing of it in the history):
              « Livrée à la main » or « Échec », when it happened and what happened. Either takes the request out of
              a-livrer.json (the job would deliver a failed version again); historique.json says it (statut echec,
              a_la_main, note).
    back      the versions that do not know every migration of the one in service in an environment (schema.of_zip):
              the window of the request says so before asking (the same day: 257 did not know 0017).
    purge     only the three latest zips of a repository stay on the disk; the rows and their audit stay (the screens
              show every release, « Zip purgé » once its zip is gone).

Every step is written in hub_release_events (who, when, what): the audit. On the release page, the version each
environment runs comes from the monitoring of the project (flotte.of_project).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import threading
import tomllib
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from sqlalchemy import event as db_event
from sqlalchemy import select
from sqlalchemy.orm import Session

from ia_project_hub import schema
from ia_project_hub.access import AdminError, User, pos_of
from ia_project_hub.models import Release, ReleaseEvent
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings

KEEP = 3  # zips kept per repository (Bruno: « garder les 3 dernières versions de demande de livraison en ligne »)
MAX_BYTES = 300 * 1024 * 1024
INDEX = "a-livrer.json"  # what the Jenkins job reads, in the folder of the releases
HISTORY = "historique.json"  # beside it, the requests that left it (29/10/2026)
SWEEP_SECONDS = 30  # a-livrer.json read that often by the running application (30/10/2026)
# Written by zip-livraison.ps1 at the root of the zip (08/10/2026): the variables to set on the server
VARIABLES = "VARIABLES-A-REPORTER.txt"
VARIABLE = re.compile(r"([A-Z][A-Z0-9_]+)=(.*)")
# The line of zip-livraison.ps1 that starts the values of the workstation, after the new variables
WORKSTATION = "Valeurs de ce poste qui peuvent valoir pour le serveur"
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
VERSION = re.compile(r"\d+(\.\d+){1,3}")
# The name zip-livraison.ps1 gives a zip: <depot>-L<delivery>-<yyyymmdd-hhmm>.zip, when it has no pyproject.toml
ZIP_NAME = re.compile(r"(?P<depot>[a-z0-9-]+?)-L(?P<livraison>\d+)(-\d{8}-\d{4})?\.zip$")
# The actions of the audit, in French (the English is in langue.EN_TEXTES)
ACTIONS = {
    "deposee": "Zip déposé",
    "dev": "Demandée en dev",
    "dev-en-service": "En service en dev",
    "prod": "Demandée en prod",
    "prod-en-service": "En service en prod",
    "purgee": "Zip purgé",
    # 29/10/2026: delivered again in dev although it runs there; asked for prod, the dev said validated
    "dev-forcee": "Relivraison forcée en dev",
    "prod-validee": "Demandée en prod, dev validé",
    # 29/10/2026: the job wrote livree_le in a-livrer.json
    "dev-livree": "Livrée par Jenkins en dev",
    "prod-livree": "Livrée par Jenkins en prod",
    # before 26/10/2026, Jenkins fetched the zip at an address of the hub: the audit keeps those lines
    "dev-prise": "Prise par Jenkins pour le dev",
    "prod-prise": "Prise par Jenkins pour la prod",
    # 30/10/2026: noted by the tech admin, the time is the one they give, the detail what happened
    "dev-manuelle": "Livrée à la main en dev",
    "prod-manuelle": "Livrée à la main en prod",
    "dev-echec": "Échec en dev",
    "prod-echec": "Échec en prod",
}
# What the tech admin notes on a request (30/10/2026)
STUCK_AFTER = timedelta(minutes=10)  # delivered by the job, not started again since: said in red after this (01/12/2026)
INTERVENTIONS = {"manuelle": "Livrée à la main", "echec": "Échec"}
NOTE_MAX = 500
BACK = "Retour en arrière : base en"  # the detail of a request back to an older version, in the audit
VIA_COCKPIT = "via Cockpit"  # the end of the detail of a drop or a request made with a personal token (24/11/2026)
TO_SET = "Variables à reporter :"  # the variables a request made by Cockpit brings, in the audit (24/11/2026)

# The actions of the audit that ask for an environment (the latest says who asked, and how)
REQUESTS = {"dev": ("dev", "dev-forcee"), "prod": ("prod", "prod-validee")}
# What follows a request in the audit, for the history: delivered (taken by Jenkins before 26/10/2026), in service
FOLLOWS = {
    "dev-livree": ("dev", "livree"),
    "prod-livree": ("prod", "livree"),
    "dev-prise": ("dev", "livree"),
    "prod-prise": ("prod", "livree"),
    "dev-en-service": ("dev", "en_service"),
    "prod-en-service": ("prod", "en_service"),
    "dev-manuelle": ("dev", "livree"),
    "prod-manuelle": ("prod", "livree"),
    "dev-echec": ("dev", "echec"),
    "prod-echec": ("prod", "echec"),
}
# The actions of the audit that say a release reached an environment (replaced_by)
ARRIVALS = {env: tuple(action for action, (where, what) in FOLLOWS.items() if where == env and what != "echec") for env in REQUESTS}


def folder(settings: Settings) -> Path:
    return Path(settings.data_dir) / "releases"


def relative(release: Release) -> str:
    """Where its zip is, from the folder of the releases: one folder per repository (26/10/2026)."""
    return "%s/%s-%s.zip" % (release.depot, release.depot, release.version)


def file_of(settings: Settings, release: Release) -> Path:
    return folder(settings) / relative(release)


def tidy(db: Session, settings: Settings) -> int:
    """The zips dropped before, all in releases/ as <depot>-<version>-<id>.zip or in the folder of their project
    (releases/tprm/), moved to the folder of their repository; an old folder of a project left empty goes. The number
    moved."""
    moved = 0
    emptied = set()
    for release in db.scalars(select(Release).where(Release.purged_at.is_(None))):
        new = file_of(settings, release)
        for old in (
            folder(settings) / ("%s-%s-%d.zip" % (release.depot, release.version, release.id)),
            folder(settings) / release.project / ("%s-%s.zip" % (release.depot, release.version)),
        ):
            if old != new and old.is_file() and not new.exists():
                new.parent.mkdir(parents=True, exist_ok=True)
                old.replace(new)
                emptied.add(old.parent)
                moved += 1
    for old_folder in emptied - {folder(settings)}:
        if old_folder.is_dir() and not any(old_folder.iterdir()):
            old_folder.rmdir()
    return moved


def recognise(filename: str, data: bytes) -> Tuple[str, str]:
    """(repository, version) of a zip: its pyproject.toml (at its root or in its only folder), otherwise its name."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise AdminError("Ce fichier n'est pas un zip.") from exc
    with archive:
        tomls = sorted(
            (n for n in archive.namelist() if n.rstrip("/").split("/")[-1] == "pyproject.toml" and n.count("/") <= 1),
            key=lambda n: n.count("/"),
        )
        if tomls and archive.getinfo(tomls[0]).file_size < 1024 * 1024:
            try:
                project = tomllib.loads(archive.read(tomls[0]).decode("utf-8")).get("project") or {}
            except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
                raise AdminError("Le pyproject.toml du zip est illisible.") from exc
            depot, version = str(project.get("name", "")), str(project.get("version", ""))
            if NAME.fullmatch(depot) and VERSION.fullmatch(version):
                return depot, version
    found = ZIP_NAME.search(filename.split("/")[-1].split("\\")[-1])
    if found:
        return found.group("depot"), "0.%s.0" % int(found.group("livraison"))
    raise AdminError("Ni pyproject.toml ni nom de livraison dans ce zip : projet et version inconnus.")


def variables(settings: Settings, release: Release) -> str:
    """VARIABLES-A-REPORTER.txt of the zip (at its root or in its only folder) written as the integrator pastes it in
    the file env_file of the compose names (Bruno, 28/10/2026: the prod ran in DEV, the variables put in .env); ""
    when the zip has none, cannot be read or was purged, and when it has no variable to add (Bruno, 29/10/2026: « s'il
    n'y a aucune variable à reporter il ne faut pas ouvrir la fenêtre ni afficher le bouton » ; 30/10/2026: « qu'il
    apparaisse uniquement s'il y a des variables à ajouter ») : the new ones, before the values of the workstation,
    which come back in every zip."""
    text = variables_text(settings, release)
    return env_file(text) if to_add(text) else ""


def variables_text(settings: Settings, release: Release) -> str:
    """VARIABLES-A-REPORTER.txt of the zip as it is, "" when it has none, cannot be read or was purged."""
    if release.purged_at is not None:
        return ""
    try:
        with zipfile.ZipFile(file_of(settings, release)) as archive:
            names = sorted(
                (n for n in archive.namelist() if n.split("/")[-1] == VARIABLES and n.count("/") <= 1), key=lambda n: n.count("/")
            )
            if not names or archive.getinfo(names[0]).file_size > 256 * 1024:
                return ""
            text = archive.read(names[0]).decode("utf-8", errors="replace")
    except OSError, zipfile.BadZipFile:
        return ""
    return text


def to_add(text: str) -> List[str]:
    """The variables a VARIABLES-A-REPORTER.txt asks to add: the new ones (all of them in the first zip of a folder),
    written before the values of the workstation (WORKSTATION), which are no variable to add."""
    lines = text.lstrip("\ufeff").splitlines()
    end = next((n for n, line in enumerate(lines) if line.strip().startswith(WORKSTATION)), len(lines))
    return [found.group(1) for line in lines[:end] if (found := VARIABLE.fullmatch(line.strip()))]


def env_file(text: str) -> str:
    """The lines a docker env_file takes as they are: NAME=value kept, its note (« (si AUTH_MODE=sso) », « (une valeur
    a demander...) », three spaces after the value) a comment above it, since an env_file has no comment at the end of
    a line; NAME= without a value a comment too (pasted at the end of the file, it would empty the value set above: the
    last line wins); every other line a comment."""
    out: List[str] = []
    for line in text.lstrip("\ufeff").splitlines():
        found = VARIABLE.fullmatch(line.strip())
        if found:
            value, _, note = found.group(2).partition("   (")
            if note:
                out.append("# (" + note.strip())
            out.append("%s%s=%s" % ("" if value.strip() else "# ", found.group(1), value.strip()))
        else:
            out.append(line if not line.strip() or line.lstrip().startswith("#") else "# " + line)
    return "\n".join(out).strip("\n") + "\n" if any(x.strip() for x in out) else ""


def audit(db: Session, release: Release, action: str, by: str, now: datetime, detail: str = "") -> None:
    db.add(ReleaseEvent(release_id=release.id, action=action, by=by, at=now, detail=detail))
    db.info.pop(TRAIL, None)


TRAIL = "hub_release_trail"  # the audit of every release, read once for a page (db.info), forgotten at each new line


def _trail(db: Session) -> Dict[str, List[Tuple[ReleaseEvent, Release]]]:
    """The audit read once, oldest first, by release ("<id>") and by repository ("@<depot>"): a page that says where
    each release stands reads it once, never once per release (26/11/2026, bnp_shared.queries)."""
    found = db.info.get(TRAIL)
    if found is None:
        found = {}
        query = select(ReleaseEvent, Release).join(Release, Release.id == ReleaseEvent.release_id).order_by(ReleaseEvent.id)
        for event, release in db.execute(query):
            found.setdefault(str(release.id), []).append((event, release))
            found.setdefault("@" + release.depot, []).append((event, release))
        db.info[TRAIL] = found
    return found


RELEASES = "hub_releases_read"  # the releases read once for a page (db.info), forgotten at each write


@db_event.listens_for(Session, "after_flush")
def _written(db: Session, *_: object) -> None:
    db.info.pop(RELEASES, None)


@db_event.listens_for(Session, "after_commit")
@db_event.listens_for(Session, "after_rollback")
def _ended(db: Session) -> None:
    db.info.pop(RELEASES, None)


def _read(db: Session, what: str) -> List[Release]:
    """The releases ("all", or "prod": those that went to production), read once per session, never once per
    repository (audit of 02/12/2026: thirteen statements on the home page, thirty-eight on the Release page)."""
    if db.new or db.dirty or db.deleted:
        db.flush()  # what a query would have done by itself
    kept: Dict[str, List[Release]] = db.info.setdefault(RELEASES, {})
    if what not in kept:
        query = select(Release).order_by(Release.uploaded_at.desc(), Release.id.desc())
        if what == "prod":
            query = select(Release).where(Release.prod_fetched_at.is_not(None)).order_by(Release.prod_fetched_at)
        kept[what] = list(db.scalars(query))
    return kept[what]


def drop(
    db: Session,
    settings: Settings,
    site: Site,
    filename: str,
    data: bytes,
    user: User,
    now: datetime,
    project: Optional[str] = None,
    via: str = "",
) -> Release:
    """The zip kept, its project and version recognised; project: the page it was dropped on (it must match); via: how
    it came, when not by hand (VIA_COCKPIT, at the end of the detail of the audit)."""
    if not data:
        raise AdminError("Aucun fichier choisi.")
    if len(data) > MAX_BYTES:
        raise AdminError("Zip de plus de %d Mo.", MAX_BYTES // (1024 * 1024))
    depot, version = recognise(filename, data)
    found = site.project_of(depot)
    if found is None:  # a prototype is delivered too (Bruno, 26/10/2026: « ce n'est rien de plus qu'un projet de démo
        # qu'on veut pouvoir livrer »)
        raise AdminError("%s n'est le dépôt d'aucun projet du portail.", depot)
    if project and found != project:
        raise AdminError("Ce zip est celui de %s, pas de ce projet.", site.projects.get(found, found))
    twin = db.scalar(select(Release).where(Release.depot == depot, Release.version == version, Release.purged_at.is_(None)))
    if twin is not None:
        raise AdminError("La version %s de %s est déjà déposée : pour la remplacer, refaire le zip avec un nouveau numéro.", version, depot)
    waited = prod_waits(db, found, depot, version)
    if waited is not None:
        raise AdminError(
            "La prod attend encore la version %s : la noter livrée ou en échec avant de déposer la %s.", waited.version, version
        )
    release = Release(
        project=found,
        depot=depot,
        version=version,
        filename=filename.split("/")[-1][:200],
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        uploaded_by=user.name,
        uploaded_at=now,
    )
    db.add(release)
    db.flush()
    path = file_of(settings, release)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    size = ("%.1f Mo" % (len(data) / 1048576)).replace(".", ",")  # 1,3 Mo, not 1412557 octets (21/10/2026)
    audit(db, release, "deposee", user.name, now, ", ".join(x for x in (release.filename, size, "sha256 " + release.sha256[:12], via) if x))
    purge(db, settings, depot, now)
    return release


def prod_waits(db: Session, project: str, depot: str, version: str) -> Optional[Release]:
    """The release of the same delivery (0.34.0 for 0.34.1) that a request for prod still waits for, if any."""
    return next(
        (x for env, x in waiting(db, project) if env == "prod" and x.depot == depot and x.version.split(".")[:2] == version.split(".")[:2]),
        None,
    )


def get(db: Session, release_id: int, project: str) -> Release:
    release = db.get(Release, release_id)
    if release is None or release.project != project:
        raise AdminError("Release inconnue.")
    return release


def delivery_of(release: Release, majors: Optional[Mapping[str, int]] = None) -> int:
    """The delivery a release carries (0 when it says none). Before a major version, 0.<delivery>.<fix>; from a major
    on (Bruno, 30/11/2026: « repartir de 1.0 quand c'est une majeure, sans casser l'existant »), <major>.<n>.<fix>, the
    n-th delivery after the one that started the major, read in tools/delivery/majeures.json of its repository
    ({"1": 451}: delivery 451 is 1.0.0, 452 is 1.1.0), which the survey brings in pages-projets.json. A major whose
    start the hub does not know says none."""
    parts = release.version.split(".")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        return 0
    major, minor = int(parts[0]), int(parts[1])
    if major == 0:
        return minor
    start = (majors or {}).get(str(major))
    return int(start) + minor if start else 0


def delivered_in_dev(release: Release, running: Mapping[str, str]) -> bool:
    """It runs in dev (the monitoring says so), or it was seen there and the monitoring does not answer now: asking
    for it again has to be forced, or the Jenkins job, comparing the versions, would not deliver it."""
    return running.get("dev") == release.version or (release.dev_fetched_at is not None and "dev" not in running)


def not_for_dev(release: Release, running: Mapping[str, str], dropped: Sequence[Release] = ()) -> Optional[AdminError]:
    """Why a release dropped with others is not asked for dev in one go, None when it can be. Purged by the drop itself;
    asked already; delivered in dev (forcing it again stays a gesture of its own, on the Release tab of its project,
    after the window that says so); or an older version of a repository dropped with a newer one (dropped: a-livrer.json
    holds one version per repository and environment)."""
    if release.purged_at is not None:
        return AdminError("Le zip de cette release est purgé : le déposer à nouveau.")
    if release.dev_asked_at is not None:
        return AdminError("La version %s est déjà demandée en dev.", release.version)
    if delivered_in_dev(release, running):
        return AdminError(
            "La version %s a déjà été livrée en dev : sa relivraison se force sur l'onglet Release du projet.", release.version
        )
    newer = [x for x in dropped if x.depot == release.depot and version_key(x) > version_key(release)]
    if newer:
        return AdminError("Une version plus récente de %s est déposée avec celle-ci : %s.", release.depot, newer[0].version)
    return None


def version_key(release: Release) -> Tuple[int, ...]:
    return tuple(int(part) for part in release.version.split(".") if part.isdigit())


def ask(
    db: Session,
    release: Release,
    env: str,
    user: User,
    now: datetime,
    waiting: Sequence[str] = (),
    running: Mapping[str, str] = {},
    force: bool = False,  # noqa: B006 (read only)
    dev_ok: bool = False,
    unknown: Sequence[str] = (),
    notes: Sequence[str] = (),
) -> None:
    """Asked for dev (again, to deliver it once more), or for prod once asked in dev, the dev said validated by the
    tech admin (dev_ok, 29/10/2026) and every functional requirement it brings validated by the PO (waiting: those
    not validated yet, workshop of 21/10/2026). unknown: the migrations of the version in service this one does not
    know (back), kept in the audit. running: the version each environment answers at the monitoring; one
    that already runs this version is not asked again (Bruno, 22/10/2026: « pour ne pas redéployer sur un
    environnement une version qui existe déjà »), unless the dev is forced (force: Bruno, 29/10/2026). notes: what the audit says
    after that (the variables to set, VIA_COCKPIT: a request made by Cockpit, 24/11/2026)."""
    if release.purged_at is not None:
        raise AdminError("Le zip de cette release est purgé : le déposer à nouveau.")
    forced = force and env == "dev"
    if env in ("dev", "prod") and running.get(env) == release.version and not forced:
        raise AdminError("La version %s est déjà en service en %s.", release.version, env)
    if env == "dev":
        release.dev_asked_at, release.dev_fetched_at = now, None
    elif env == "prod":
        if release.dev_asked_at is None and running.get("dev") != release.version:
            raise AdminError("Une release passe en prod après avoir été demandée en dev.")
        if not dev_ok:
            raise AdminError("Dire que le dev est validé pour demander la prod.")
        if waiting:
            raise AdminError(
                "La mise en production attend la validation du PO : %s.", ", ".join(waiting[:12]) + (" ..." if len(waiting) > 12 else "")
            )
        release.prod_asked_at, release.prod_fetched_at = now, None
    else:
        raise AdminError("Environnement inconnu : %s.", env)
    said = (["%s %s" % (BACK, ", ".join(unknown))] if unknown else []) + [x for x in notes if x]
    audit(db, release, "dev-forcee" if forced else "prod-validee" if env == "prod" else env, user.name, now, "; ".join(said))


def intervene(
    db: Session, release: Release, env: str, kind: str, note: str, user: User, now: datetime, when: Optional[datetime] = None
) -> None:
    """A delivery the tech admin notes on the latest request of a release in an environment: delivered by hand
    (manuelle) or failed (echec), at the time they give (now without one), with what happened. Either closes the
    request: it leaves a-livrer.json. A failure may follow a delivery (Jenkins delivered it, it did not start)."""
    if env not in REQUESTS:
        raise AdminError("Environnement inconnu : %s.", env)
    if kind not in INTERVENTIONS:
        raise AdminError("Intervention inconnue : %s.", kind)
    request = last_request(db, release, env)
    if request is None:
        raise AdminError("La version %s n'a jamais été demandée en %s.", release.version, env)
    note = " ".join(note.split())[:NOTE_MAX]
    if not note:
        raise AdminError("Dire ce qui s'est passé.")
    when = when.replace(second=0, microsecond=0) if when else now  # the window gives it to the minute
    if when > now:
        raise AdminError("Une intervention ne se note pas dans le futur.")
    if when < request.at.replace(second=0, microsecond=0):
        raise AdminError("Une intervention se note après la demande qu'elle clôt.")
    if kind == "manuelle" and delivered(db, release, env) is not None:
        raise AdminError("Cette demande est déjà livrée.")
    if kind == "echec" and failed(db, release, env) is not None:
        raise AdminError("Cette demande est déjà notée en échec.")
    audit(db, release, "%s-%s" % (env, kind), user.name, max(when, request.at), note)  # the minute of the request


def unknown_to(settings: Settings, db: Session, release: Release, version: Optional[str]) -> List[str]:
    """The migrations of the release of that version (the one in service) that this release does not know: asked,
    it would find a database it cannot migrate (schema.ahead; an application from before 30/10/2026 stops on it).
    None when either zip is gone or carries no migration."""
    if not version or version == release.version:
        return []
    there = db.scalar(
        select(Release).where(Release.depot == release.depot, Release.version == version, Release.purged_at.is_(None)).limit(1)
    )
    mine = schema.of_zip(file_of(settings, release)) if release.purged_at is None else None
    theirs = schema.of_zip(file_of(settings, there)) if there is not None else None
    return sorted(theirs - mine) if mine is not None and theirs is not None else []


def of_project(db: Session, project: str) -> List[Release]:
    """The releases of a project, its implementation and its prototype, the most recent first."""
    return [x for x in _read(db, "all") if x.project == project]


def of_depot(db: Session, depot: str) -> List[Release]:
    """The releases of a repository, the most recent first: an implementation and its prototype are separate
    technical projects (Bruno, 26/10/2026)."""
    return [x for x in _read(db, "all") if x.depot == depot]


def events(db: Session, project: str) -> List[Tuple[ReleaseEvent, Release]]:
    """The audit of a project, most recent first."""
    rows = db.execute(
        select(ReleaseEvent, Release)
        .join(Release, Release.id == ReleaseEvent.release_id)
        .where(Release.project == project)
        .order_by(ReleaseEvent.id.desc())
    )
    return [(event, release) for event, release in rows]


def purge(db: Session, settings: Settings, depot: str, now: datetime) -> int:
    """The zips of a repository beyond the three latest leave the disk; their rows and audit stay."""
    kept = 0
    gone = 0
    for release in of_depot(db, depot):
        if release.purged_at is not None:
            continue
        kept += 1
        if kept <= KEEP:
            continue
        file_of(settings, release).unlink(missing_ok=True)
        release.purged_at = now
        audit(db, release, "purgee", "IA Project Hub", now)
        gone += 1
    return gone


def last_request(db: Session, release: Release, env: str) -> Optional[ReleaseEvent]:
    """The latest request of a release for an environment, from the audit: who asked, and how (forced, dev validated)."""
    actions = REQUESTS.get(env, (env,))
    found = [event for event, _ in _trail(db).get(str(release.id), []) if event.action in actions]
    return found[-1] if found else None


def forced(db: Session, release: Release, env: str) -> bool:
    found = last_request(db, release, env)
    return found is not None and found.action == "dev-forcee"


def delivered(db: Session, release: Release, env: str) -> Optional[ReleaseEvent]:
    """The delivery the job wrote in a-livrer.json for the latest request of a release in an environment, or the
    tech admin noted by hand (30/10/2026), if any."""
    request = last_request(db, release, env)
    if request is None:
        return None
    return after(db, release, request, (env + "-livree", env + "-manuelle"))


def failed(db: Session, release: Release, env: str) -> Optional[ReleaseEvent]:
    """The failure the tech admin noted on the latest request of a release in an environment, if any (30/10/2026)."""
    request = last_request(db, release, env)
    return after(db, release, request, (env + "-echec",)) if request is not None else None


def skipped(db: Session, release: Release, env: str) -> bool:
    """Asked in an environment, never delivered there, and a later version of the same repository was asked there since:
    skipped (Bruno, 30/11/2026), it will never be delivered; a version noted failed stays failed."""
    mine = last_request(db, release, env)
    if (
        mine is None
        or fetched_at(release, env) is not None
        or delivered(db, release, env) is not None
        or failed(db, release, env) is not None
    ):
        return False
    return any(
        event.id > mine.id and event.action in REQUESTS[env] and other.id != release.id
        for event, other in _trail(db).get("@" + release.depot, [])
    )


def after(db: Session, release: Release, request: ReleaseEvent, actions: Sequence[str]) -> Optional[ReleaseEvent]:
    found = [event for event, _ in _trail(db).get(str(release.id), []) if event.action in actions and event.id > request.id]
    return found[-1] if found else None


def to_deliver(db: Session, project: Optional[str] = None) -> List[Tuple[str, Release]]:
    """For each repository and environment, the latest release asked (until another one is asked), oldest request
    first; none when its zip was purged. A project may deliver its prototype and its implementation."""
    latest: Dict[Tuple[str, str], Release] = {}
    for release in sorted(_read(db, "all"), key=lambda x: x.id):
        if project is not None and release.project != project:
            continue
        for env in ("dev", "prod"):
            asked = asked_at(release, env)
            known = latest.get((release.depot, env))
            if asked is not None and (known is None or asked > (asked_at(known, env) or asked)):
                latest[(release.depot, env)] = release
    found = [(env, release) for (_, env), release in latest.items() if release.purged_at is None]
    return sorted(found, key=lambda x: (asked_at(x[1], x[0]) or datetime.min, x[0]))


def replaced_by(db: Session, release: Release, env: str, running: Mapping[str, str]) -> str:
    """The version that took over from a release in an environment, or "": the first one asked after its latest request
    that reached that environment, from the audit, so that a later delivery changes nothing (Bruno, 03/11/2026: 215
    stays replaced by 217 once 220 is delivered, only 217 says replaced by 220). A request that failed or was never
    delivered replaces nothing; the version the monitoring answers there counts as having reached it."""
    mine = last_request(db, release, env)
    if mine is None or running.get(env) == release.version:
        return ""
    asked = set()
    for event, other in _trail(db).get("@" + release.depot, []):
        if event.id <= mine.id or event.action not in REQUESTS[env] + ARRIVALS[env]:
            continue
        if other.version == release.version:
            continue
        if event.action in REQUESTS[env]:
            asked.add(other.id)
        if other.id in asked and (event.action in ARRIVALS[env] or other.version == running.get(env)):
            return other.version
    return ""


def waiting(db: Session, project: Optional[str] = None) -> List[Tuple[str, Release]]:
    """What is still to deliver: the latest request of each repository and environment, until the job writes it
    delivered or the monitoring sees it in service (29/10/2026: a-livrer.json holds nothing else), or the tech admin
    notes it delivered by hand or failed (30/10/2026)."""
    return [
        (env, release)
        for env, release in to_deliver(db, project)
        if fetched_at(release, env) is None and delivered(db, release, env) is None and failed(db, release, env) is None
    ]


def asked_at(release: Release, env: str) -> Optional[datetime]:
    return release.dev_asked_at if env == "dev" else release.prod_asked_at


def fetched_at(release: Release, env: str) -> Optional[datetime]:
    return release.dev_fetched_at if env == "dev" else release.prod_fetched_at


def stamp(when: Optional[datetime]) -> Optional[str]:
    """A date of a-livrer.json, to the second."""
    return when.isoformat(timespec="seconds") if when is not None else None


def pending(db: Session, now: datetime) -> Dict[str, object]:
    """The content of a-livrer.json: what the job has still to deliver (waiting); the dates to the second; "forcee":
    deliver it even though the environment runs that version (29/10/2026); "dev_valide": the tech admin
    said the dev was validated before asking for prod; the PO of the project and their co-POs (UID, first name, last
    name, e-mail; "" when the e-mail is not known) so that the integrator can tell them the update is in service."""
    lines = []
    for env, release in waiting(db):
        request = last_request(db, release, env)
        how = request.action if request is not None else ""
        lines.append(
            {
                "projet": release.project,
                "depot": release.depot,
                "version": release.version,
                "environnement": env,
                "zip": relative(release),
                "sha256": release.sha256,
                "taille": release.size,
                "demandee_le": stamp(asked_at(release, env)),
                "demandee_par": request.by if request is not None else "",
                "forcee": how == "dev-forcee",
                "dev_valide": how == "prod-validee",
                "en_service_le": None,  # a line in service leaves the file (29/10/2026); kept for the job that reads it
                "po": [
                    {"uid": po.login, "prenom": po.first_last[0], "nom": po.first_last[1], "email": po.email}
                    for po in pos_of(db, release.project)
                ],
            }
        )
    return {"genere_le": stamp(now), "a_livrer": lines}


def harvest(db: Session, settings: Settings, now: datetime) -> bool:
    """What the job wrote back in a-livrer.json: each line it delivered (livree_le, livree_par) for the latest request
    of that release, kept in the audit at the time it gives. True when the file must be written again: a delivery
    kept (its line leaves the file), or a file the job wrote back over a newer one (a request it does not list)."""
    try:
        found = json.loads((folder(settings) / INDEX).read_text(encoding="utf-8"))
        lines = [x for x in found["a_livrer"] if isinstance(x, dict)]
    except OSError, ValueError, KeyError, TypeError:
        return False
    current = {(release.depot, env): release for env, release in to_deliver(db)}
    kept = False
    for line in lines:
        env = line.get("environnement")
        release = current.get((line.get("depot"), env))  # type: ignore[arg-type]
        if (
            release is None
            or release.version != line.get("version")
            or not line.get("livree_le")
            or line.get("demandee_le") != stamp(asked_at(release, str(env)))
            or delivered(db, release, str(env))
        ):
            continue
        try:
            when = datetime.fromisoformat(str(line["livree_le"]))
        except ValueError:
            continue
        if when.tzinfo is not None:
            when = when.astimezone().replace(tzinfo=None)
        audit(db, release, "%s-livree" % env, str(line.get("livree_par") or "Jenkins")[:200], when, INDEX)
        db.flush()
        kept = True

    def requests(rows: List[Dict[str, object]]) -> set:
        return {(x.get("depot"), x.get("environnement"), x.get("version"), x.get("demandee_le")) for x in rows}

    return kept or requests(lines) != requests(pending(db, now)["a_livrer"])  # type: ignore[arg-type]


def history(db: Session, project: Optional[str] = None) -> List[Dict[str, object]]:
    """The requests that left a-livrer.json, most recent first, from the audit: who asked and how, when the job
    delivered it, when the monitoring saw it in service; "statut": livree, en_service, remplacee (another request
    came before it was delivered), or echec (noted by the tech admin, 30/10/2026: echec_le, and note, what happened;
    a_la_main: delivered by hand). A request still to deliver is not in it. Also on the Release tab of a project.
    The audit itself keeps every request and delivery, never deleted."""
    asked = {action: env for env, actions in REQUESTS.items() for action in actions}
    still = {(release.id, env) for env, release in waiting(db)}
    lines: List[Dict[str, object]] = []
    latest: Dict[Tuple[int, str], Dict[str, object]] = {}
    query = select(ReleaseEvent, Release).join(Release, Release.id == ReleaseEvent.release_id)
    if project is not None:
        query = query.where(Release.project == project)
    for event, release in db.execute(query.order_by(ReleaseEvent.id)):
        if event.action in asked:
            env = asked[event.action]
            line: Dict[str, object] = {
                "projet": release.project,
                "depot": release.depot,
                "version": release.version,
                "environnement": env,
                "zip": relative(release),
                "zip_purge": release.purged_at is not None,
                "sha256": release.sha256,
                "demandee_le": stamp(event.at),
                "demandee_par": event.by,
                "forcee": event.action == "dev-forcee",
                "dev_valide": event.action == "prod-validee",
                "livree_le": None,
                "livree_par": None,
                "en_service_le": None,
                "a_la_main": False,
                "echec_le": None,
                "echec_par": None,
                "note": None,
            }
            lines.append(line)
            latest[(release.id, env)] = line
        elif event.action in FOLLOWS:
            env, what = FOLLOWS[event.action]
            found = latest.get((release.id, env))
            if found is not None and found[what + "_le"] is None:
                found[what + "_le"] = stamp(event.at)
                if what in ("livree", "echec"):
                    found[what + "_par"] = event.by
                if event.action.endswith(("-manuelle", "-echec")):  # noted by the tech admin
                    found["a_la_main"] = found["a_la_main"] or event.action.endswith("-manuelle")
                    found["note"] = "; ".join(str(x) for x in (found["note"], event.detail) if x)
    left = [line for line in lines if not any(line is latest.get(key) for key in still)]  # the line a-livrer.json still holds stays out
    for line in left:
        line["statut"] = (
            "echec" if line["echec_le"] else "en_service" if line["en_service_le"] else "livree" if line["livree_le"] else "remplacee"
        )
    return list(reversed(left))


def write(path: Path, content: object) -> None:
    """A file of the releases folder written whole: a temporary file renamed, the job never reads half of it. One
    temporary file per writer: a page and the sweep of the application may write at the same time."""
    temporary = path.with_suffix(".%d-%d.tmp" % (os.getpid(), threading.get_ident()))
    temporary.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def publish(db: Session, settings: Settings, now: datetime) -> Path:
    """a-livrer.json written again, whole, after what the job wrote back in it is kept (harvest); historique.json
    beside it."""
    harvest(db, settings, now)
    path = folder(settings) / INDEX
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, pending(db, now))
    write(folder(settings) / HISTORY, {"genere_le": stamp(now), "livraisons": history(db)})
    return path


def seen(
    db: Session, project: str, depot: Optional[str], running: Mapping[str, str], now: datetime, started: Mapping[str, datetime] = {}
) -> bool:  # noqa: B006 (read only)
    """The monitoring answers, for an environment, the version asked for it: the request is done (asked again, it is
    listed again). depot: the repository the monitoring reads (Site.deployed). A forced request (it ran that version
    already) is done once the application started again after it (started: when each environment started, read on
    its card; without it, the version alone, as before 29/10/2026), or once the job wrote it delivered. True when one was marked."""
    marked = False
    for release in of_project(db, project):
        if release.depot != depot:
            continue
        for env in ("dev", "prod"):
            asked = asked_at(release, env)
            if (
                running.get(env) == release.version
                and asked is not None
                and fetched_at(release, env) is None
                and not (env in started and started[env] < asked and forced(db, release, env) and delivered(db, release, env) is None)
            ):
                if env == "dev":
                    release.dev_fetched_at = now
                else:
                    release.prod_fetched_at = now
                audit(db, release, env + "-en-service", "Monitoring", now)
                marked = True
    return marked


def in_prod(db: Session, depot: Optional[str]) -> List[Release]:
    """The releases of a repository seen running in production (taken by Jenkins before 26/10/2026), oldest first:
    the first and last prod builds."""
    if not depot:
        return []
    return [x for x in _read(db, "prod") if x.depot == depot]
