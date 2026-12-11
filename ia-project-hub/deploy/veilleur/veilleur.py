#!/usr/bin/env python3
"""Le veilleur des applications, lancé par Jenkins depuis un autre serveur (23/11/2026).

Bruno : « on a encore eu des problèmes de monitoring ce weekend, des trucs sont tombés sans qu'on le sache ». À chaque
passage :

1. il contrôle le hub (IA Project Hub) : s'il répond, le hub lui donne la liste des applications à contrôler, les
   maintenances déclarées et les livraisons en cours (GET /health/flotte, au jeton du monitoring) ; s'il ne répond pas,
   le veilleur reprend la dernière liste lue ;
2. il contrôle chaque application : /health, puis /health/logs quand elle répond 503 (elle n'a pas démarré : sa page
   de secours répond à sa place), /health/details pour une vérification en erreur, /health/info pour un mauvais
   ENVIRONMENT ;
3. il ne dit rien pendant une maintenance, une livraison (a-livrer.json, ou livrée il y a moins de 20 minutes) ou les
   premières minutes d'un conteneur qui démarre ;
4. il remet en route ce qui est tombé, par SSH sur le serveur Docker : docker start ou docker restart, puis docker
   compose up -d ; deux tentatives au plus par application en six heures, jamais pour une application qui n'a pas
   démarré (sa configuration ou sa base l'en empêche : redémarrer n'y change rien) ;
5. il prévient la conversation Teams de l'équipe (TITRE, EQUIPE mentionnée), et envoie à part un message aux usagers,
   COPIE en copie : « indisponible », puis « était indisponible, désolés » ;
6. il envoie au hub ce qu'il a vu (POST /health/incidents), qui le montre sur l'écran Tech admin > Incidents ; le hub
   tombé, il le garde et l'envoie au passage suivant.

Le rythme : Jenkins le lance toutes les 5 minutes. En semaine de 8 h à 20 h (heure de Paris), chaque passage compte, et
une panne confirmée par trois essais est traitée tout de suite. La nuit et le week-end (des maintenances y ont lieu),
il ne passe que toutes les 30 minutes (15 quand quelque chose est suspect) et n'ouvre un incident qu'après deux
passages en échec de suite. Le lundi à 8 h, le récapitulatif du week-end part dans Teams (« week-end calme » compris :
la preuve que le veilleur tourne).

Python seul, sans aucune librairie à installer. Les secrets viennent de Jenkins (withCredentials), jamais du fichier :
MONITORING_TOKEN (celui des applications), TEAMS_EQUIPE_URL et TEAMS_COPIE_URL (les adresses des deux flux Teams
« Workflows »), et la clé SSH par sshagent. Code de sortie : 0 tout va bien, 1 un incident est ouvert (Jenkins
UNSTABLE), 2 le veilleur lui-même n'a pas pu tourner.

    python3 veilleur.py --hub https://hub.example --hub-env prod --serveur prod=veille@srv-prod --serveur dev=veille@srv-dev
    python3 veilleur.py ... --essai      # dit ce qu'il ferait : aucun redémarrage, aucun message, rien d'envoyé au hub
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

VERSION = "1"

# --- À régler ici : qui est prévenu ------------------------------------------------------------------------------------

TITRE = "CTO IA Factory - APS Monitoring"  # le titre de la conversation Teams de l'équipe
# Les personnes de la conversation, mentionnées dans chaque message : (nom affiché, adresse Teams, c'est-à-dire l'e-mail)
EQUIPE: List[Tuple[str, str]] = [
    # ("Prénom Nom", "prenom.nom@bnpparibas.com"),
]
# En copie des messages aux usagers (« indisponible », puis « était indisponible, désolés ») ; les PO plus tard
COPIE: List[Tuple[str, str]] = [
    # ("Bruno Silva", "prenom.nom@bnpparibas.com"),
]

# --- Le rythme ------------------------------------------------------------------------------------------------------------

HEURES_OUVREES = (8, 20)  # du lundi au vendredi, heure de Paris
PAS_HORS_HEURES = timedelta(minutes=30)  # la nuit et le week-end, un passage toutes les 30 minutes...
PAS_SUSPECT = timedelta(minutes=15)  # ... toutes les 15 quand quelque chose est suspect ou en panne
ESSAIS = {True: (3, 20), False: (2, 60)}  # (essais, secondes entre deux) dans un passage : en heures ouvrées, sinon
PASSAGES_POUR_CONFIRMER = {True: 1, False: 2}  # passages en échec de suite avant d'ouvrir un incident
RELANCE = timedelta(hours=2)  # une relance tant que ça dure, en heures ouvrées seulement
REDEMARRAGES_MAX = 2  # par application...
REDEMARRAGES_FENETRE = timedelta(hours=6)  # ... sur six heures
ENTRE_DEUX_TENTATIVES = timedelta(minutes=20)
ATTENTE_DEMARRAGE = 150  # secondes pour que /health réponde après un redémarrage (start-period de l'image : 90)
DEMARRAGE_RECENT = timedelta(minutes=3)  # un conteneur plus jeune démarre encore
DELAI = 10  # secondes par appel HTTP
GARDER_JOURNAL = timedelta(days=10)

# Ce qui se remet en route par un redémarrage ; les autres causes se disent seulement
REDEMARRABLES = {"injoignable", "http"}
SANS_USAGERS = {"degradee", "environnement"}  # l'application répond : rien à dire aux usagers
CAUSES = {
    "injoignable": "ne répond plus",
    "pas-demarre": "n'a pas démarré",
    "http": "répond en erreur",
    "degradee": "a une vérification en erreur",
    "environnement": "tourne avec le mauvais ENVIRONMENT",
}
ENVS_LUS = {"PROD": "prod", "PRD": "prod", "PREPROD": "prod", "PPROD": "prod", "UAT": "uat", "DEV": "dev", "DEMO": "dev"}

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


# --- L'heure de Paris, sans fichier de fuseaux obligatoire --------------------------------------------------------------


def _dernier_dimanche(annee: int, mois: int) -> datetime:
    jour = datetime(annee, mois + 1, 1) - timedelta(days=1) if mois < 12 else datetime(annee, 12, 31)
    return jour - timedelta(days=(jour.weekday() + 1) % 7)


def heure_de_paris(utc: Optional[datetime] = None) -> datetime:
    """L'heure de Paris sans fuseau : la règle CET/CEST écrite en clair, comme le TZ de l'image du hub."""
    utc = utc or maintenant_utc()
    debut = _dernier_dimanche(utc.year, 3).replace(hour=1)
    fin = _dernier_dimanche(utc.year, 10).replace(hour=1)
    return utc + timedelta(hours=2 if debut <= utc < fin else 1)


def maintenant_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # noqa: UP017  datetime.UTC: Python 3.11, Jenkins peut-être pas


def ouvre(quand: datetime) -> bool:
    return quand.weekday() < 5 and HEURES_OUVREES[0] <= quand.hour < HEURES_OUVREES[1]


def iso(quand: Optional[datetime]) -> Optional[str]:
    return quand.isoformat(timespec="seconds") if quand else None


def lu(valeur: Optional[str]) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(valeur).replace(tzinfo=None) if valeur else None
    except ValueError:
        return None


def dit_le(quand: datetime) -> str:
    return "%s %02d/%02d à %dh%02d" % (JOURS[quand.weekday()], quand.day, quand.month, quand.hour, quand.minute)


def dit_duree(debut: datetime, fin: datetime) -> str:
    minutes = max(0, int((fin - debut).total_seconds() // 60))
    heures, reste = divmod(minutes, 60)
    return "%d h %02d" % (heures, reste) if heures else "%d min" % reste


# --- HTTP -----------------------------------------------------------------------------------------------------------------


@dataclass
class Reponse:
    code: int  # 0 : pas de réponse
    corps: bytes = b""
    erreur: str = ""
    duree: float = 0.0

    def json(self) -> Any:
        try:
            return json.loads(self.corps or b"null")
        except ValueError:
            return None


class Http:
    def __init__(self, ca: Optional[str] = None) -> None:
        self.contexte = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()

    def appel(self, url: str, entetes: Optional[Dict[str, str]] = None, corps: Optional[bytes] = None, delai: float = DELAI) -> Reponse:
        if not url.startswith(("http://", "https://")):
            return Reponse(0, b"", "adresse refusée : %s" % url[:80])
        entetes = {"User-Agent": "veilleur/%s" % VERSION, **(entetes or {})}
        methode = "POST" if corps is not None else "GET"
        demande = urllib.request.Request(url, data=corps, headers=entetes, method=methode)  # noqa: S310  http(s), vu au-dessus
        debut = time.monotonic()
        try:
            with urllib.request.urlopen(demande, timeout=delai, context=self.contexte) as reponse:  # noqa: S310
                return Reponse(reponse.status, reponse.read(2_000_000), duree=time.monotonic() - debut)
        except urllib.error.HTTPError as exc:
            return Reponse(exc.code, exc.read(200_000), "HTTP %d" % exc.code, time.monotonic() - debut)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raison = getattr(exc, "reason", exc)
            return Reponse(0, b"", "%s: %s" % (type(exc).__name__, raison), time.monotonic() - debut)


# --- Ce qu'on contrôle --------------------------------------------------------------------------------------------------


@dataclass
class Appli:
    cle: str  # tprm:prod, hub
    nom: str
    env: str
    url: str
    depot: str
    nature: str = "appli"  # appli | hub


@dataclass
class Constat:
    ok: bool
    cause: str = ""
    detail: str = ""


def controle(http: Http, appli: Appli, jeton: str) -> Constat:
    """Un essai : /health, puis ce qui dit pourquoi."""
    base = appli.url.rstrip("/")
    jetons = {"X-Monitoring-Token": jeton} if jeton else {}
    sante = http.appel(base + "/health")
    if sante.code == 0:
        return Constat(False, "injoignable", sante.erreur)
    if sante.code == 503:
        logs = http.appel(base + "/health/logs", jetons) if jeton else Reponse(0)
        trouve = logs.json() if logs.code == 200 else None
        if isinstance(trouve, dict) and trouve.get("running") is False:
            lignes = [str(x) for x in (trouve.get("startup") or [])][-20:]
            return Constat(False, "pas-demarre", "Code %s. %s" % (trouve.get("exit"), "\n".join(lignes)))
        return Constat(False, "http", "HTTP 503")
    if sante.code != 200:
        return Constat(False, "http", "HTTP %d" % sante.code)
    if appli.env in ("prod", "uat"):
        info = http.appel(base + "/health/info").json()
        lu_env = ENVS_LUS.get(str((info or {}).get("env", "")).upper()) if isinstance(info, dict) else None
        if lu_env == "dev":
            return Constat(False, "environnement", "ENVIRONMENT=%s" % info.get("env"))
    if jeton:
        details = http.appel(base + "/health/details", jetons)
        rapport = details.json() if details.code == 200 else None
        if isinstance(rapport, dict) and rapport.get("status") == "error":
            noms = [str(c.get("name")) for c in rapport.get("checks") or [] if isinstance(c, dict) and c.get("status") == "error"]
            return Constat(False, "degradee", ", ".join(noms) or "status error")
    return Constat(True)


def controle_insistant(
    http: Http, appli: Appli, jeton: str, essais: int, pause: int, dormir: Callable[[float], None] = time.sleep
) -> Constat:
    """Plusieurs essais dans le passage : une erreur passagère n'est pas une panne."""
    constat = Constat(True)
    for numero in range(essais):
        constat = controle(http, appli, jeton)
        if constat.ok or constat.cause in ("pas-demarre", "environnement"):
            return constat
        if numero + 1 < essais:
            dormir(pause)
    return constat


# --- Docker par SSH -----------------------------------------------------------------------------------------------------


class Docker:
    """Le serveur Docker d'un environnement, par SSH (la clé : sshagent de Jenkins, ou --cle-ssh)."""

    def __init__(self, cible: str, cle: Optional[str] = None, essai: bool = False) -> None:
        self.cible, self.cle, self.essai = cible, cle, essai
        self._conteneurs: Optional[List[dict]] = None

    def ssh(self, commande: str, delai: int = 60) -> Tuple[int, str]:
        args = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=accept-new"]
        if self.cle:
            args += ["-i", self.cle]
        try:
            fait = subprocess.run(args + [self.cible, commande], capture_output=True, text=True, timeout=delai)  # noqa: S603
        except (OSError, subprocess.TimeoutExpired) as exc:
            return 255, str(exc)
        return fait.returncode, (fait.stdout + fait.stderr).strip()

    def joignable(self) -> Tuple[bool, str]:
        code, sortie = self.ssh("docker info --format '{{.ServerVersion}}'", 30)
        return code == 0, sortie[-300:]

    def conteneurs(self) -> List[dict]:
        if self._conteneurs is None:
            code, sortie = self.ssh("docker ps -a --format '{{json .}}'")
            self._conteneurs = []
            for ligne in sortie.splitlines() if code == 0 else []:
                try:
                    self._conteneurs.append(json.loads(ligne))
                except ValueError:
                    continue
        return self._conteneurs

    def conteneur_de(self, depot: str) -> Optional[dict]:
        """Le conteneur d'un dépôt : <appli>.<suffixe> au format du serveur de la banque, ou son image <registre>/<appli>."""
        for c in self.conteneurs():
            nom, image = str(c.get("Names", "")), str(c.get("Image", ""))
            if nom.split(".")[0] == depot or image.rsplit("/", 1)[-1].split(":")[0] == depot:
                return c
        return None

    def etat(self, nom: str) -> dict:
        code, sortie = self.ssh("docker inspect --format '{{json .State}}' %s" % shlex.quote(nom), 30)
        try:
            return json.loads(sortie) if code == 0 else {}
        except ValueError:
            return {}

    def disque(self) -> str:
        """Les disques pleins à 90 % ou plus : la première cause d'une application qui tombe sans raison."""
        code, sortie = self.ssh("df -P / /var/lib/docker 2>/dev/null | tail -n +2", 30)
        pleins = []
        for ligne in sortie.splitlines() if code == 0 else []:
            parts = ligne.split()
            if len(parts) >= 6 and parts[4].rstrip("%").isdigit() and int(parts[4].rstrip("%")) >= 90:
                pleins.append("%s plein à %s" % (parts[5], parts[4]))
        return ", ".join(dict.fromkeys(pleins))

    def agir(self, commande: str) -> Tuple[bool, str]:
        if self.essai:
            print("  [essai] ssh %s %s" % (self.cible, commande))
            return True, "essai"
        code, sortie = self.ssh(commande, 180)
        return code == 0, sortie[-300:]


def demarre_depuis(etat: dict, maintenant_utc: datetime) -> Optional[timedelta]:
    quand = str(etat.get("StartedAt", ""))[:19]
    try:
        return maintenant_utc - datetime.fromisoformat(quand)
    except ValueError:
        return None


# --- Teams --------------------------------------------------------------------------------------------------------------


def carte(
    titre: str,
    texte: str,
    faits: Sequence[Tuple[str, str]],
    gens: Sequence[Tuple[str, str]],
    liens: Sequence[Tuple[str, str]] = (),
    ton: str = "attention",
) -> dict:
    """Le message attendu par le flux Teams « Workflows » (« Publier dans une conversation quand une requête webhook
    est reçue ») : une carte adaptative, les personnes mentionnées par leur adresse Teams."""
    corps: List[dict] = [
        {"type": "TextBlock", "text": titre, "weight": "Bolder", "size": "Medium", "wrap": True, "color": ton},
        {"type": "TextBlock", "text": texte, "wrap": True},
    ]
    if faits:
        corps.append({"type": "FactSet", "facts": [{"title": a, "value": b} for a, b in faits if b]})
    if gens:
        corps.append({"type": "TextBlock", "wrap": True, "spacing": "Medium", "text": " ".join("<at>%s</at>" % nom for nom, _ in gens)})
    contenu = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": corps,
        "actions": [{"type": "Action.OpenUrl", "title": nom, "url": url} for nom, url in liens],
        "msteams": {
            "width": "Full",
            "entities": [
                {"type": "mention", "text": "<at>%s</at>" % nom, "mentioned": {"id": adresse, "name": nom}} for nom, adresse in gens
            ],
        },
    }
    return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": contenu}]}


# --- Le passage ---------------------------------------------------------------------------------------------------------


@dataclass
class Reglages:
    hub: str
    hub_env: str
    serveurs: Dict[str, str]
    etat: Path
    jeton: str
    teams_equipe: str
    teams_copie: str
    essai: bool = False
    force: bool = False
    cle_ssh: Optional[str] = None
    ca: Optional[str] = None


@dataclass
class Veilleur:
    reglages: Reglages
    maintenant: datetime
    http: Http
    memoire: dict
    dormir: Callable[[float], None] = time.sleep
    maintenant_utc: datetime = field(default_factory=maintenant_utc)
    docker: Dict[str, Docker] = field(default_factory=dict)
    journal: List[str] = field(default_factory=list)

    # mémoire : {"dernier_passage", "flotte", "suspects": {cle: {"fois", "depuis"}}, "incidents": {cle: {...}},
    #            "a_envoyer": [incidents clos pas encore reçus par le hub], "redemarrages": {cle: [iso]},
    #            "clos": [incidents clos des derniers jours, pour le récapitulatif], "recap_le": "AAAA-MM-JJ", "passages": n}

    @property
    def ouvre(self) -> bool:
        return ouvre(self.maintenant)

    def dire(self, texte: str) -> None:
        self.journal.append(texte)
        print(texte)

    def serveur(self, env: str) -> Optional[Docker]:
        cible = self.reglages.serveurs.get(env)
        if not cible:
            return None
        if env not in self.docker:
            self.docker[env] = Docker(cible, self.reglages.cle_ssh, self.reglages.essai)
        return self.docker[env]

    # -- le rythme --

    def a_passer(self) -> bool:
        if self.reglages.force or self.ouvre:
            return True
        dernier = lu(self.memoire.get("dernier_passage"))
        pas = PAS_SUSPECT if (self.memoire.get("suspects") or self.memoire.get("incidents")) else PAS_HORS_HEURES
        return dernier is None or self.maintenant - dernier >= pas - timedelta(minutes=1)

    # -- la flotte --

    def flotte(self) -> Tuple[Constat, List[Appli], dict]:
        hub = Appli("hub", "IA Hub", self.reglages.hub_env, self.reglages.hub, "ia-project-hub", "hub")
        essais, pause = ESSAIS[self.ouvre]
        constat = controle_insistant(self.http, hub, self.reglages.jeton, essais, pause, self.dormir)
        lue = None
        if constat.ok or constat.cause in ("degradee", "environnement"):
            reponse = self.http.appel(self.reglages.hub.rstrip("/") + "/health/flotte", {"X-Monitoring-Token": self.reglages.jeton})
            lue = reponse.json() if reponse.code == 200 else None
            if not isinstance(lue, dict):
                self.dire("Liste du hub non lue (%s) : la dernière connue sert." % (reponse.erreur or reponse.code))
                lue = None
        if lue is not None:
            self.memoire["flotte"] = lue
        flotte = lue or self.memoire.get("flotte") or {"applis": [], "maintenances": [], "livraisons": []}
        hub_url = self.reglages.hub.rstrip("/")
        applis = [hub] + [
            Appli(str(a.get("cle")), str(a.get("nom")), str(a.get("env") or ""), str(a.get("url")), str(a.get("depot") or ""))
            for a in flotte.get("applis") or []
            if isinstance(a, dict) and a.get("url") and str(a.get("url")).rstrip("/") != hub_url
        ]
        return constat, applis, flotte

    def au_calme(self, appli: Appli, flotte: dict) -> str:
        """Pourquoi ne rien dire de cette application maintenant : maintenance ou livraison ; "" sinon."""
        base = appli.cle.split(":")[0]
        for m in flotte.get("maintenances") or []:
            debut, fin = lu(m.get("debut")), lu(m.get("fin"))
            if m.get("cle") in ("*", base) and m.get("env") in ("", appli.env, None) and debut and fin and debut <= self.maintenant < fin:
                return "maintenance jusqu'au %s%s" % (dit_le(fin), " : %s" % m["raison"] if m.get("raison") else "")
        for x in flotte.get("livraisons") or []:
            if appli.depot and x.get("depot") == appli.depot and x.get("env") == appli.env:
                return "livraison en cours" if x.get("demandee_le") else "livrée à l'instant"
        return ""

    # -- un passage --

    def passer(self) -> int:
        self.memoire.setdefault("suspects", {})
        self.memoire.setdefault("incidents", {})
        constat_hub, applis, flotte = self.flotte()
        essais, pause = ESSAIS[self.ouvre]
        with ThreadPoolExecutor(max_workers=min(12, max(1, len(applis) - 1))) as pool:
            constats = [constat_hub] + list(
                pool.map(lambda a: controle_insistant(self.http, a, self.reglages.jeton, essais, pause, self.dormir), applis[1:])
            )
        en_panne = {a.cle: (a, c) for a, c in zip(applis, constats) if not c.ok}  # noqa: B905  Python 3.8 à 3.13
        self.dire("%s : %d contrôlée(s), %d en échec." % (dit_le(self.maintenant), len(applis), len(en_panne)))

        # Un serveur entier : toutes ses applications injoignables (deux au moins) et SSH qui ne passe pas
        for env in sorted({a.env for a in applis if a.env}):
            siennes = [a for a in applis if a.env == env]
            tombees = [a for a in siennes if a.cle in en_panne and en_panne[a.cle][1].cause == "injoignable"]
            if len(siennes) >= 2 and len(tombees) == len(siennes):
                docker = self.serveur(env)
                ok, sortie = docker.joignable() if docker else (False, "aucun accès SSH déclaré")
                if not ok:
                    serveur = Appli("serveur:%s" % env, "Serveur %s" % env.upper(), env, "", "", "serveur")
                    for a in siennes:
                        del en_panne[a.cle]
                    en_panne[serveur.cle] = (
                        serveur,
                        Constat(False, "injoignable", "%d application(s) injoignable(s) ; SSH : %s" % (len(siennes), sortie)),
                    )

        for appli, constat in en_panne.values():
            self.panne(appli, constat, flotte)
        for cle in list(self.memoire["suspects"]):
            if cle not in en_panne:
                del self.memoire["suspects"][cle]
        for cle in list(self.memoire["incidents"]):
            if cle not in en_panne:
                self.retour(cle)
        self.recapitulatif()
        self.envoyer_au_hub(len(applis))
        self.memoire["dernier_passage"] = iso(self.maintenant)
        self.memoire["passages"] = int(self.memoire.get("passages", 0)) + 1
        return 1 if self.memoire["incidents"] else 0

    def panne(self, appli: Appli, constat: Constat, flotte: dict) -> None:
        calme = self.au_calme(appli, flotte) if appli.nature != "serveur" else ""
        if calme:
            self.dire("  %s %s : rien à faire (%s)." % (appli.nom, appli.env, calme))
            return
        docker = self.serveur(appli.env) if appli.nature != "serveur" else None
        conteneur = docker.conteneur_de(appli.depot) if docker and appli.depot else None
        if conteneur and constat.cause in REDEMARRABLES:
            age = demarre_depuis(docker.etat(str(conteneur.get("Names"))), self.maintenant_utc)
            if age is not None and age < DEMARRAGE_RECENT:
                self.dire("  %s %s : conteneur démarré il y a %d s, on attend." % (appli.nom, appli.env, age.total_seconds()))
                return
        incident = self.memoire["incidents"].get(appli.cle)
        if incident is None:
            suspect = self.memoire["suspects"].setdefault(appli.cle, {"fois": 0, "depuis": iso(self.maintenant)})
            suspect["fois"] += 1
            if suspect["fois"] < PASSAGES_POUR_CONFIRMER[self.ouvre]:
                self.dire("  %s %s %s : suspect, à confirmer au prochain passage." % (appli.nom, appli.env, CAUSES[constat.cause]))
                return
            del self.memoire["suspects"][appli.cle]
            incident = {
                "cle": appli.cle,
                "nom": appli.nom,
                "env": appli.env,
                "nature": appli.nature,
                "url": appli.url,
                "depot": appli.depot,
                "debut": suspect["depuis"],
                "actions": [],
                "teams": [],
            }
            self.memoire["incidents"][appli.cle] = incident
            nouveau = True
        else:
            nouveau = False
        incident.update(cause=constat.cause, detail=constat.detail[:3000], vu_le=iso(self.maintenant))
        self.dire("  %s %s %s : %s" % (appli.nom, appli.env, CAUSES[constat.cause], constat.detail[:200]))

        revenu = self.remettre_en_route(appli, incident, docker, conteneur) if constat.cause in REDEMARRABLES else False
        if revenu:
            self.retour(appli.cle, automatique=True)
            return
        if nouveau:
            self.message_equipe(incident, "ouverture")
            if constat.cause not in SANS_USAGERS:
                self.message_usagers(incident, "usagers-ouverture")
        elif self.ouvre and not self.au_calme(appli, flotte):
            dernier = max(
                (lu(m["le"]) for m in incident["teams"] if m["quoi"] in ("ouverture", "relance", "humain") and lu(m["le"])), default=None
            )
            if dernier is None or self.maintenant - dernier >= RELANCE:
                self.message_equipe(incident, "relance")

    def remettre_en_route(self, appli: Appli, incident: dict, docker: Optional[Docker], conteneur: Optional[dict]) -> bool:
        """docker start ou restart, puis docker compose up -d ; True quand /health répond de nouveau."""
        if docker is None or conteneur is None:
            incident.setdefault(
                "sans_action",
                "aucun accès SSH au serveur %s" % appli.env if docker is None else "conteneur de %s introuvable" % appli.depot,
            )
            return False
        faits = [
            t
            for t in (lu(x) for x in self.memoire.setdefault("redemarrages", {}).get(appli.cle, []))
            if t and self.maintenant - t < REDEMARRAGES_FENETRE
        ]
        if faits and self.maintenant - max(faits) < ENTRE_DEUX_TENTATIVES:
            return False
        if len(faits) >= REDEMARRAGES_MAX:
            if not any(a["quoi"] == "abandon" for a in incident["actions"]):
                self.action(incident, "abandon", False, "%d redémarrages en %d h" % (len(faits), REDEMARRAGES_FENETRE.seconds // 3600))
                self.message_equipe(incident, "humain")
            return False
        nom = str(conteneur.get("Names"))
        etat = docker.etat(nom)
        disque = docker.disque()
        if etat.get("OOMKilled"):
            incident["detail"] = ("Tué faute de mémoire (OOMKilled). " + incident.get("detail", ""))[:3000]
        if disque:
            incident["detail"] = ("Disque : %s. " % disque + incident.get("detail", ""))[:3000]
        self.memoire["redemarrages"][appli.cle] = [iso(t) for t in faits] + [iso(self.maintenant)]
        quoi = "restart" if etat.get("Running") else "start"
        ok, sortie = docker.agir("docker %s %s" % ("restart -t 30" if quoi == "restart" else "start", shlex.quote(nom)))
        self.action(incident, quoi, ok, "" if ok else sortie)
        if ok and self.attendre(appli):
            return True
        labels = str(conteneur.get("Labels", ""))
        dossier = service = ""
        for part in labels.split(","):
            cle, _, valeur = part.partition("=")
            if cle == "com.docker.compose.project.working_dir":
                dossier = valeur
            elif cle == "com.docker.compose.service":
                service = valeur
        if dossier and service:
            ok, sortie = docker.agir("cd %s && docker compose up -d %s" % (shlex.quote(dossier), shlex.quote(service)))
            self.action(incident, "compose", ok, "" if ok else sortie)
            if ok and self.attendre(appli):
                return True
        return False

    def attendre(self, appli: Appli) -> bool:
        if self.reglages.essai:
            return False
        fin = time.monotonic() + ATTENTE_DEMARRAGE
        while time.monotonic() < fin:
            self.dormir(10)
            if self.http.appel(appli.url.rstrip("/") + "/health").code == 200:
                return True
        return False

    def action(self, incident: dict, quoi: str, ok: bool, detail: str = "") -> None:
        incident["actions"].append({"le": iso(self.maintenant), "quoi": quoi, "ok": ok, "detail": detail[:300]})
        self.dire("    action %s : %s %s" % (quoi, "réussie" if ok else "en échec", detail[:120]))

    def retour(self, cle: str, automatique: bool = False) -> None:
        incident = self.memoire["incidents"].pop(cle)
        incident["fin"] = iso(self.maintenant)
        self.dire(
            "  %s %s : de nouveau en service%s."
            % (incident["nom"], incident["env"], " après redémarrage automatique" if automatique else "")
        )
        self.message_equipe(incident, "retour")
        if incident.get("cause") not in SANS_USAGERS:
            self.message_usagers(incident, "usagers-retour")
        self.memoire.setdefault("a_envoyer", []).append(incident)
        self.memoire.setdefault("clos", []).append(incident)

    # -- les messages --

    def titre(self, incident: dict) -> str:
        env = "[%s] " % incident["env"].upper() if incident.get("env") else ""
        return "%s%s %s" % (env, incident["nom"], CAUSES.get(incident.get("cause", ""), "est en panne"))

    def message_equipe(self, incident: dict, quoi: str) -> None:
        debut = lu(incident["debut"]) or self.maintenant
        actions = ", ".join(
            "%s %s"
            % (
                {"restart": "redémarrage", "start": "démarrage", "compose": "docker compose up", "abandon": "plus de tentative"}.get(
                    a["quoi"], a["quoi"]
                ),
                "réussi" if a["ok"] else "en échec",
            )
            for a in incident["actions"]
        )
        if quoi == "retour":
            titre = (
                "[%s] %s de nouveau en service" % (incident["env"].upper(), incident["nom"])
                if incident.get("env")
                else "%s de nouveau en service" % incident["nom"]
            )
            texte = "Indisponible %s, du %s au %s%s." % (
                dit_duree(debut, self.maintenant),
                dit_le(debut),
                dit_le(self.maintenant),
                " : remis en route automatiquement" if any(a["ok"] and a["quoi"] != "abandon" for a in incident["actions"]) else "",
            )
            ton, gens = "good", []
        else:
            titre = self.titre(incident)
            texte = {
                "ouverture": "Depuis le %s." % dit_le(debut),
                "relance": "Toujours en panne, depuis %s." % dit_duree(debut, self.maintenant),
                "humain": "Les redémarrages automatiques n'ont pas suffi : une intervention est nécessaire.",
            }[quoi]
            if incident.get("cause") == "pas-demarre":
                texte += " Redémarrer n'y changera rien : sa configuration ou sa base l'en empêche (logs ci-dessous)."
            elif incident.get("sans_action"):
                texte += " Pas de redémarrage automatique : %s." % incident["sans_action"]
            ton, gens = "attention", EQUIPE
        faits = [
            ("Environnement", incident.get("env", "").upper()),
            ("Depuis", dit_le(debut)),
            ("Actions", actions),
            ("Détail", incident.get("detail", "")[:1500]),
        ]
        liens = []
        hub = self.reglages.hub.rstrip("/")
        if incident.get("nature") == "appli" and ":" in incident["cle"]:
            projet, env = incident["cle"].split(":", 1)
            liens.append(("Logs", "%s/admin/logs?appli=%s&env=%s" % (hub, projet, env)))
        if incident.get("nature") != "hub":
            liens.append(("Incidents", hub + "/admin/incidents"))
        self.envoyer_teams(self.reglages.teams_equipe, carte(titre, texte, faits, gens, liens, ton), incident, quoi)

    def message_usagers(self, incident: dict, quoi: str) -> None:
        """Pour les usagers, COPIE en copie : informatif, sans jargon."""
        debut = lu(incident["debut"]) or self.maintenant
        quoi_nom = (
            "Les applications du serveur %s" % incident["env"].upper()
            if incident.get("nature") == "serveur"
            else "L'application %s%s" % (incident["nom"], " (%s)" % incident["env"].upper() if incident.get("env") else "")
        )
        if quoi == "usagers-ouverture":
            titre = "%s indisponible" % incident["nom"]
            texte = (
                "%s %s indisponible%s depuis le %s. L'équipe est prévenue et intervient. Nous vous tiendrons informés "
                "de son retour. Désolés pour la gêne occasionnée."
                % (
                    quoi_nom,
                    "sont" if incident.get("nature") == "serveur" else "est",
                    "s" if incident.get("nature") == "serveur" else "",
                    dit_le(debut),
                )
            )
            ton = "attention"
        else:
            titre = "%s de nouveau disponible" % incident["nom"]
            texte = "%s %s indisponible%s du %s au %s (%s). Tout fonctionne de nouveau. Toutes nos excuses pour la gêne occasionnée." % (
                quoi_nom,
                "étaient" if incident.get("nature") == "serveur" else "était",
                "s" if incident.get("nature") == "serveur" else "",
                dit_le(debut),
                dit_le(self.maintenant),
                dit_duree(debut, self.maintenant),
            )
            ton = "good"
        self.envoyer_teams(self.reglages.teams_copie, carte(titre, texte, [], COPIE, (), ton), incident, quoi)

    def envoyer_teams(self, url: str, message: dict, incident: Optional[dict], quoi: str) -> None:
        if not url:
            return  # Teams pas encore réglé (25/11/2026, Bruno : « oublions la notification ») : l'écran Incidents suffit
        if self.reglages.essai:
            print("  [essai] Teams %s : %s" % (quoi, message["attachments"][0]["content"]["body"][0]["text"]))
            return
        reponse = self.http.appel(url, {"Content-Type": "application/json"}, json.dumps(message).encode(), 30)
        if reponse.code not in (200, 202):
            self.dire(
                "  Teams %s non envoyé : %s %s" % (quoi, reponse.erreur or reponse.code, reponse.corps[:200].decode("utf-8", "replace"))
            )
            return
        if incident is not None:
            incident["teams"].append({"le": iso(self.maintenant), "quoi": quoi})

    def recapitulatif(self) -> None:
        """Le lundi à partir de 8 h, une fois : ce qui est tombé depuis vendredi 20 h, ou « week-end calme »."""
        lundi = self.maintenant.date().isoformat()
        if self.maintenant.weekday() != 0 or not self.ouvre or self.memoire.get("recap_le") == lundi:
            return
        depuis = datetime.combine(self.maintenant.date() - timedelta(days=3), datetime.min.time()).replace(hour=20)
        clos = [i for i in self.memoire.get("clos", []) if (lu(i.get("fin")) or self.maintenant) >= depuis]
        ouverts = list(self.memoire["incidents"].values())
        if not clos and not ouverts:
            texte = "Week-end calme : aucune panne depuis vendredi 20 h."
        else:
            texte = "%d panne(s) depuis vendredi 20 h, %d encore en cours." % (len(clos) + len(ouverts), len(ouverts))
        faits = [
            (
                i["nom"] + (" " + i["env"].upper() if i.get("env") else ""),
                "%s, %s%s"
                % (
                    CAUSES.get(i.get("cause", ""), ""),
                    dit_le(lu(i["debut"]) or self.maintenant),
                    " (%s)" % dit_duree(lu(i["debut"]) or self.maintenant, lu(i["fin"]) or self.maintenant)
                    if i.get("fin")
                    else " (en cours)",
                ),
            )
            for i in clos + ouverts
        ]
        lien = (("Incidents", self.reglages.hub.rstrip("/") + "/admin/incidents"),)
        self.envoyer_teams(
            self.reglages.teams_equipe,
            carte("Récapitulatif du week-end", texte, faits[:30], [], lien, "good" if not ouverts else "attention"),
            None,
            "recapitulatif",
        )
        self.memoire["recap_le"] = lundi
        limite = self.maintenant - GARDER_JOURNAL
        self.memoire["clos"] = [i for i in self.memoire.get("clos", []) if (lu(i.get("fin")) or self.maintenant) >= limite]

    def envoyer_au_hub(self, controles: int) -> None:
        a_envoyer = self.memoire.get("a_envoyer", [])
        corps = {
            "passage": {"le": iso(self.maintenant), "controles": controles, "version": VERSION},
            "incidents": [
                {k: i.get(k) for k in ("cle", "nom", "env", "nature", "cause", "detail", "debut", "fin", "vu_le", "actions", "teams")}
                for i in a_envoyer + list(self.memoire["incidents"].values())
            ],
        }
        if self.reglages.essai:
            print("  [essai] au hub : %d incident(s)" % len(corps["incidents"]))
            return
        reponse = self.http.appel(
            self.reglages.hub.rstrip("/") + "/health/incidents",
            {"X-Monitoring-Token": self.reglages.jeton, "Content-Type": "application/json"},
            json.dumps(corps).encode(),
        )
        if reponse.code == 200:
            self.memoire["a_envoyer"] = []
        else:
            self.dire("Incidents gardés pour le prochain passage : hub %s." % (reponse.erreur or reponse.code))


# --- La mémoire entre deux passages -------------------------------------------------------------------------------------


def lire_memoire(chemin: Path) -> dict:
    try:
        trouve = json.loads(chemin.read_text(encoding="utf-8"))
        return trouve if isinstance(trouve, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_memoire(chemin: Path, memoire: dict) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    provisoire.write_text(json.dumps(memoire, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(provisoire, chemin)


def reglages(argv: Optional[Sequence[str]] = None, environ: Optional[Dict[str, str]] = None) -> Reglages:
    environ = dict(os.environ) if environ is None else environ
    lecteur = argparse.ArgumentParser(description="Le veilleur des applications (lancé par Jenkins).")
    lecteur.add_argument("--hub", required=True, help="l'adresse du hub, https://...")
    lecteur.add_argument("--hub-env", default="prod", help="l'environnement du hub (son serveur Docker)")
    lecteur.add_argument(
        "--serveur",
        action="append",
        default=[],
        metavar="ENV=UTILISATEUR@HÔTE",
        help="le serveur Docker d'un environnement, par SSH (plusieurs fois)",
    )
    lecteur.add_argument(
        "--etat",
        default=str(Path.home() / ".veilleur" / "etat.json"),
        help="la mémoire entre deux passages (à garder d'un build à l'autre)",
    )
    lecteur.add_argument("--cle-ssh", help="la clé SSH, si sshagent de Jenkins ne la donne pas")
    lecteur.add_argument("--ca", help="les autorités de certification de la banque (fichier PEM)")
    lecteur.add_argument("--essai", action="store_true", help="dire ce qu'il ferait, sans rien faire ni envoyer")
    lecteur.add_argument("--force", action="store_true", help="passer même hors heures ouvrées entre deux passages")
    args = lecteur.parse_args(argv)
    serveurs = {}
    for valeur in args.serveur:
        env, _, cible = valeur.partition("=")
        if not env or not cible:
            lecteur.error("--serveur attend ENV=utilisateur@hôte : %s" % valeur)
        serveurs[env.strip().lower()] = cible.strip()
    return Reglages(
        args.hub,
        args.hub_env.lower(),
        serveurs,
        Path(args.etat),
        environ.get("MONITORING_TOKEN", ""),
        environ.get("TEAMS_EQUIPE_URL", ""),
        environ.get("TEAMS_COPIE_URL", ""),
        args.essai,
        args.force,
        args.cle_ssh,
        args.ca,
    )


def essai_teams(argv: Sequence[str], environ: Optional[Dict[str, str]] = None, http: Optional[Http] = None) -> int:
    """`--teams-essai` : un message d'essai dans chaque conversation qui a une adresse, puis rien d'autre (ni hub, ni
    SSH, ni mémoire). Dit ce que Teams a répondu : 202 = le flux l'a pris."""
    environ = dict(os.environ) if environ is None else environ
    lecteur = argparse.ArgumentParser(add_help=False)
    lecteur.add_argument("--ca")
    args, _ = lecteur.parse_known_args(argv)
    http = http or Http(args.ca)
    adresses = [("équipe", environ.get("TEAMS_EQUIPE_URL", "")), ("copie", environ.get("TEAMS_COPIE_URL", ""))]
    code = 0
    for qui, url in adresses:
        if not url:
            print("Teams %s : pas d'adresse." % qui)
            continue
        message = carte(
            "Essai du veilleur",
            "Si ce message est arrivé, le veilleur sait écrire dans cette conversation.",
            [("Envoyé le", heure_de_paris().strftime("%d/%m/%Y %H:%M")), ("Depuis", socket.gethostname())],
            EQUIPE if qui == "équipe" else COPIE,
            ton="good",
        )
        reponse = http.appel(url, {"Content-Type": "application/json"}, json.dumps(message).encode(), 30)
        ok = reponse.code in (200, 202)
        print("Teams %s : %s %s" % (qui, "envoyé" if ok else "refusé", reponse.erreur or reponse.code))
        if not ok:
            print(reponse.corps[:500].decode("utf-8", "replace"))
            code = 2
    return code


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--teams-essai" in argv:
        return essai_teams(argv)
    try:
        r = reglages(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if not r.jeton:
        print("MONITORING_TOKEN manque : ni la liste du hub, ni les logs, ni l'envoi des incidents.", file=sys.stderr)
    if r.teams_equipe and not EQUIPE:
        print("EQUIPE est vide : personne n'est mentionné dans Teams.", file=sys.stderr)
    memoire = lire_memoire(r.etat)
    veilleur = Veilleur(r, heure_de_paris(), Http(r.ca), memoire)
    if not veilleur.a_passer():
        print("Hors heures ouvrées : prochain passage plus tard (dernier : %s)." % memoire.get("dernier_passage"))
        return 1 if memoire.get("incidents") else 0
    try:
        code = veilleur.passer()
    except Exception as exc:  # noqa: BLE001 - le veilleur dit pourquoi il n'a pas pu tourner, Jenkins le montre en rouge
        print("Le veilleur n'a pas pu tourner : %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 2
    finally:
        if not r.essai:
            ecrire_memoire(r.etat, memoire)
    return code


if __name__ == "__main__":
    sys.exit(main())
