"""Le veilleur lancé par Jenkins (deploy/veilleur/veilleur.py, 23/11/2026) : le hub d'abord, puis chaque application ;
rien pendant une maintenance ou une livraison ; une panne confirmée tout de suite en heures ouvrées, au second passage la
nuit et le week-end ; le conteneur redémarré par SSH, deux fois au plus en six heures, jamais pour une application qui
n'a pas démarré ; l'équipe prévenue dans Teams, les usagers à part, en copie ; ce qu'il a vu envoyé au hub, gardé quand
le hub ne répond pas. HTTP, SSH et Teams sont imités : rien ne part."""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytest

CHEMIN = Path(__file__).resolve().parents[1] / "deploy" / "veilleur" / "veilleur.py"
SPEC = importlib.util.spec_from_file_location("veilleur", CHEMIN)
assert SPEC is not None and SPEC.loader is not None
v = importlib.util.module_from_spec(SPEC)
sys.modules["veilleur"] = v
SPEC.loader.exec_module(v)

HUB = "https://hub.bank"
MARDI = datetime(2026, 11, 24, 10, 0)  # heures ouvrées
SAMEDI = datetime(2026, 11, 21, 3, 0)


class FauxHttp:
    """Les réponses par adresse ; chaque appel est noté."""

    def __init__(self, reponses: Dict[str, object]) -> None:
        self.reponses = reponses
        self.appels: List[Tuple[str, Optional[bytes]]] = []

    def appel(self, url: str, entetes=None, corps=None, delai=10):
        self.appels.append((url, corps))
        for debut, reponse in self.reponses.items():
            if url.startswith(debut):
                trouve = reponse(url) if callable(reponse) else reponse
                return trouve if isinstance(trouve, v.Reponse) else v.Reponse(200, json.dumps(trouve).encode())
        return v.Reponse(200, b"{}")

    def postes(self, debut: str) -> List[dict]:
        return [json.loads(c) for u, c in self.appels if u.startswith(debut) and c is not None]


class FauxDocker:
    def __init__(self, conteneurs: List[dict], running: bool = True, joignable: bool = True, demarre: str = "2026-11-20T00:00:00Z") -> None:
        self.liste, self.running, self.ok, self.demarre = conteneurs, running, joignable, demarre
        self.faites: List[str] = []

    def joignable(self):
        return self.ok, "" if self.ok else "Connection timed out"

    def conteneur_de(self, depot):
        return next((c for c in self.liste if c["Names"].split(".")[0] == depot), None)

    def etat(self, nom):
        return {"Running": self.running, "StartedAt": self.demarre, "OOMKilled": False}

    def disque(self):
        return ""

    def agir(self, commande):
        self.faites.append(commande)
        return True, ""


FLOTTE = {
    "applis": [
        {"cle": "tprm:prod", "nom": "TPRM", "env": "prod", "url": "https://tprm.bank", "depot": "tprm-platform"},
        {"cle": "govco:prod", "nom": "GovCo", "env": "prod", "url": "https://govco.bank", "depot": "govco"},
        {"cle": "hub:prod", "nom": "IA Project Hub", "env": "prod", "url": HUB + "/", "depot": "ia-project-hub"},
    ],
    "maintenances": [],
    "livraisons": [],
}
TOMBE = v.Reponse(0, b"", "URLError: [Errno 111] Connection refused")


def veilleur(
    tmp_path: Path,
    reponses: Dict[str, object],
    quand: datetime = MARDI,
    memoire: Optional[dict] = None,
    docker: Optional[FauxDocker] = None,
    essai: bool = False,
):
    r = v.Reglages(
        HUB, "prod", {"prod": "veille@srv"}, tmp_path / "etat.json", "jeton", "https://teams/equipe", "https://teams/copie", essai=essai
    )
    w = v.Veilleur(
        r,
        quand,
        FauxHttp({HUB + "/health/flotte": FLOTTE, **reponses}),
        memoire if memoire is not None else {},
        dormir=lambda _: None,
        maintenant_utc=quand - timedelta(hours=1),
    )
    if docker is not None:
        w.docker["prod"] = docker
    return w


def textes(w, debut: str) -> List[str]:
    return [m["attachments"][0]["content"]["body"][0]["text"] for m in w.http.postes(debut)]


@pytest.mark.exigence("EX-158")
def test_the_calendar_of_paris():
    assert v.heure_de_paris(datetime(2026, 7, 1, 10, 0)) == datetime(2026, 7, 1, 12, 0)  # été
    assert v.heure_de_paris(datetime(2026, 11, 23, 10, 0)) == datetime(2026, 11, 23, 11, 0)  # hiver
    assert v.heure_de_paris(datetime(2026, 3, 29, 0, 59)).hour == 1 and v.heure_de_paris(datetime(2026, 3, 29, 1, 0)).hour == 3
    assert v.ouvre(MARDI) and not v.ouvre(SAMEDI) and not v.ouvre(datetime(2026, 11, 24, 20, 0))
    assert not v.ouvre(datetime(2026, 11, 24, 7, 59)) and v.ouvre(datetime(2026, 11, 27, 19, 59))
    assert v.dit_le(MARDI) == "mardi 24/11 à 10h00" and v.dit_duree(MARDI, MARDI + timedelta(minutes=83)) == "1 h 23"


@pytest.mark.exigence("EX-158")
def test_nights_and_weekends_a_pass_every_half_hour_more_often_when_something_is_wrong(tmp_path: Path):
    assert veilleur(tmp_path, {}, MARDI, {"dernier_passage": v.iso(MARDI - timedelta(minutes=5))}).a_passer()
    calme = {"dernier_passage": v.iso(SAMEDI - timedelta(minutes=10))}
    assert not veilleur(tmp_path, {}, SAMEDI, calme).a_passer()
    assert veilleur(tmp_path, {}, SAMEDI, {"dernier_passage": v.iso(SAMEDI - timedelta(minutes=29))}).a_passer()
    suspect = {"dernier_passage": v.iso(SAMEDI - timedelta(minutes=14)), "suspects": {"tprm:prod": {"fois": 1}}}
    assert veilleur(tmp_path, {}, SAMEDI, suspect).a_passer()
    assert veilleur(tmp_path, {}, SAMEDI, {}).a_passer()


@pytest.mark.exigence("EX-158")
def test_all_is_well_nothing_said_and_the_pass_sent_to_the_hub(tmp_path: Path):
    w = veilleur(tmp_path, {})
    assert w.passer() == 0
    envoye = w.http.postes(HUB + "/health/incidents")
    assert envoye[0]["incidents"] == [] and envoye[0]["passage"]["controles"] == 3  # the hub once, not twice
    assert textes(w, "https://teams/") == [] and w.memoire["flotte"] == FLOTTE


@pytest.mark.exigence("EX-158")
def test_in_working_hours_a_fall_is_restarted_at_once_and_said_back(tmp_path: Path):
    etat = {"n": 0}

    def tprm(url):
        etat["n"] += 1
        return TOMBE if etat["n"] <= 3 else {}  # trois essais en échec, puis de nouveau là après le redémarrage

    docker = FauxDocker([{"Names": "tprm-platform.bnp", "Image": "reg/tprm-platform:0.9.0", "Labels": ""}])
    w = veilleur(tmp_path, {"https://tprm.bank/health": tprm}, docker=docker)
    assert w.passer() == 0
    assert docker.faites == ["docker restart -t 30 tprm-platform.bnp"]
    assert textes(w, "https://teams/equipe") == ["[PROD] TPRM de nouveau en service"]
    assert textes(w, "https://teams/copie") == ["TPRM de nouveau disponible"]
    copie = w.http.postes("https://teams/copie")[0]["attachments"][0]["content"]["body"][1]["text"]
    assert "était indisponible" in copie and "Toutes nos excuses" in copie
    sent = w.http.postes(HUB + "/health/incidents")[0]["incidents"]
    assert [(i["cle"], i["cause"], i["fin"] is not None, [a["quoi"] for a in i["actions"]]) for i in sent] == [
        ("tprm:prod", "injoignable", True, ["restart"])
    ]
    assert w.memoire["a_envoyer"] == [] and w.memoire["incidents"] == {}


@pytest.mark.exigence("EX-158")
def test_still_down_the_team_and_the_users_are_told_once_then_reminded_every_two_hours(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(v, "EQUIPE", [("Alice Martin", "alice@bank")])
    monkeypatch.setattr(v, "COPIE", [("Bruno", "bruno@bank")])
    docker = FauxDocker(
        [
            {
                "Names": "tprm-platform.bnp",
                "Image": "x",
                "Labels": "com.docker.compose.project.working_dir=/srv/tprm,com.docker.compose.service=tprm-platform",
            }
        ],
        running=False,
    )
    w = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, docker=docker)
    w.attendre = lambda appli: False  # ne revient pas
    assert w.passer() == 1
    assert docker.faites == ["docker start tprm-platform.bnp", "cd /srv/tprm && docker compose up -d tprm-platform"]
    message = w.http.postes("https://teams/equipe")[0]["attachments"][0]["content"]
    assert message["body"][0]["text"] == "[PROD] TPRM ne répond plus" and "<at>Alice Martin</at>" in message["body"][-1]["text"]
    assert message["msteams"]["entities"][0]["mentioned"] == {"id": "alice@bank", "name": "Alice Martin"}
    assert [a["url"] for a in message["actions"]] == [HUB + "/admin/logs?appli=tprm&env=prod", HUB + "/admin/incidents"]
    assert textes(w, "https://teams/copie") == ["TPRM indisponible"]
    memoire = w.memoire
    # 30 minutes après : ni nouveau message ni redémarrage (20 minutes entre deux tentatives, puis la deuxième)
    w2 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, MARDI + timedelta(minutes=10), memoire, docker)
    w2.attendre = lambda appli: False
    w2.passer()
    assert textes(w2, "https://teams/") == [] and len(docker.faites) == 2
    w3 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, MARDI + timedelta(minutes=40), memoire, docker)
    w3.attendre = lambda appli: False
    w3.passer()
    assert len(docker.faites) == 4 and textes(w3, "https://teams/") == []
    # la troisième fois : plus de tentative, on demande quelqu'un
    w4 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, MARDI + timedelta(hours=1, minutes=10), memoire, docker)
    w4.passer()
    assert len(docker.faites) == 4 and textes(w4, "https://teams/equipe") == ["[PROD] TPRM ne répond plus"]
    assert "intervention est nécessaire" in w4.http.postes("https://teams/equipe")[0]["attachments"][0]["content"]["body"][1]["text"]
    w5 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, MARDI + timedelta(hours=3, minutes=15), memoire, docker)
    w5.passer()
    assert textes(w5, "https://teams/equipe") == ["[PROD] TPRM ne répond plus"]  # la relance des deux heures
    assert "Toujours en panne" in w5.http.postes("https://teams/equipe")[0]["attachments"][0]["content"]["body"][1]["text"]


@pytest.mark.exigence("EX-158")
def test_an_application_that_did_not_start_is_never_restarted_and_its_logs_are_told(tmp_path: Path):
    logs = {"running": False, "exit": 3, "startup": ["Traceback", "ValueError: AUTH_MODE=sso needs OIDC_CLIENT_ID"]}
    docker = FauxDocker([{"Names": "tprm-platform.bnp", "Image": "x", "Labels": ""}])
    w = veilleur(tmp_path, {"https://tprm.bank/health/logs": logs, "https://tprm.bank/health": v.Reponse(503)}, docker=docker)
    assert w.passer() == 1 and docker.faites == []
    corps = w.http.postes("https://teams/equipe")[0]["attachments"][0]["content"]["body"]
    assert corps[0]["text"] == "[PROD] TPRM n'a pas démarré" and "Redémarrer n'y changera rien" in corps[1]["text"]
    assert "OIDC_CLIENT_ID" in json.dumps(corps)


@pytest.mark.exigence("EX-158")
def test_a_degraded_one_or_one_in_the_wrong_environment_is_told_to_the_team_only(tmp_path: Path):
    details = {"status": "error", "checks": [{"name": "Database", "status": "error"}, {"name": "SSO", "status": "ok"}]}
    w = veilleur(
        tmp_path, {"https://tprm.bank/health/details": details, "https://govco.bank/health/info": {"env": "DEV"}}, docker=FauxDocker([])
    )
    assert w.passer() == 1
    assert sorted(textes(w, "https://teams/equipe")) == [
        "[PROD] GovCo tourne avec le mauvais ENVIRONMENT",
        "[PROD] TPRM a une vérification en erreur",
    ]
    assert textes(w, "https://teams/copie") == []
    assert w.memoire["incidents"]["tprm:prod"]["detail"] == "Database"


@pytest.mark.exigence("EX-158")
def test_at_night_a_fall_waits_for_a_second_pass(tmp_path: Path):
    w = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, SAMEDI, docker=FauxDocker([]))
    assert w.passer() == 0 and textes(w, "https://teams/") == [] and w.memoire["suspects"]["tprm:prod"]["fois"] == 1
    w2 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, SAMEDI + timedelta(minutes=15), w.memoire, FauxDocker([]))
    assert w2.passer() == 1
    assert textes(w2, "https://teams/equipe") == ["[PROD] TPRM ne répond plus"]
    assert w2.memoire["incidents"]["tprm:prod"]["debut"] == v.iso(SAMEDI)  # depuis le premier passage
    assert "conteneur de tprm-platform introuvable" in json.dumps(w2.http.postes("https://teams/equipe"))
    # revenu entre-temps : un suspect est oublié sans rien dire
    w3 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, SAMEDI, docker=FauxDocker([]))
    w3.passer()
    w4 = veilleur(tmp_path, {}, SAMEDI + timedelta(minutes=15), w3.memoire)
    w4.passer()
    assert w4.memoire["suspects"] == {} and textes(w4, "https://teams/") == []


@pytest.mark.exigence("EX-158")
def test_quiet_during_a_maintenance_a_delivery_or_a_container_that_starts(tmp_path: Path):
    flotte = dict(
        FLOTTE,
        maintenances=[
            {
                "cle": "tprm",
                "env": "",
                "debut": v.iso(MARDI - timedelta(hours=1)),
                "fin": v.iso(MARDI + timedelta(hours=1)),
                "raison": "patch",
            }
        ],
        livraisons=[{"depot": "govco", "env": "prod", "demandee_le": v.iso(MARDI), "livree_le": None}],
    )
    w = veilleur(
        tmp_path,
        {HUB + "/health/flotte": flotte, "https://tprm.bank/health": TOMBE, "https://govco.bank/health": TOMBE},
        docker=FauxDocker([]),
    )
    assert w.passer() == 0 and textes(w, "https://teams/") == []
    assert any("maintenance" in x for x in w.journal) and any("livraison en cours" in x for x in w.journal)
    jeune = FauxDocker([{"Names": "tprm-platform.bnp", "Image": "x", "Labels": ""}], demarre="2026-11-24T08:59:00Z")
    w2 = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, docker=jeune)
    assert w2.passer() == 0 and jeune.faites == [] and any("on attend" in x for x in w2.journal)


@pytest.mark.exigence("EX-158")
def test_the_hub_down_the_last_list_serves_and_the_incidents_wait_for_it(tmp_path: Path):
    memoire = {"flotte": FLOTTE}
    w = veilleur(tmp_path, {HUB + "/": TOMBE}, memoire=memoire, docker=FauxDocker([]))
    w.attendre = lambda appli: False
    assert w.passer() == 1
    assert "hub" in w.memoire["incidents"] and textes(w, "https://teams/equipe") == ["[PROD] IA Hub ne répond plus"]
    assert any(u == "https://tprm.bank/health" for u, _ in w.http.appels)  # the others still checked
    w2 = veilleur(tmp_path, {}, MARDI + timedelta(minutes=5), w.memoire, FauxDocker([]))
    w2.passer()
    sent = w2.http.postes(HUB + "/health/incidents")[0]["incidents"]
    assert [(i["cle"], i["fin"] is not None) for i in sent] == [("hub", True)] and w2.memoire["a_envoyer"] == []


@pytest.mark.exigence("EX-158")
def test_a_whole_server_down_is_one_incident(tmp_path: Path):
    tout = {HUB + "/": TOMBE, "https://tprm.bank": TOMBE, "https://govco.bank": TOMBE}
    w = veilleur(tmp_path, tout, memoire={"flotte": FLOTTE}, docker=FauxDocker([], joignable=False))
    assert w.passer() == 1 and list(w.memoire["incidents"]) == ["serveur:prod"]
    assert textes(w, "https://teams/equipe") == ["[PROD] Serveur PROD ne répond plus"]
    assert "Les applications du serveur PROD sont indisponibles" in json.dumps(w.http.postes("https://teams/copie"), ensure_ascii=False)


@pytest.mark.exigence("EX-158")
def test_monday_morning_the_weekend_in_one_message(tmp_path: Path):
    clos = [
        {
            "cle": "tprm:prod",
            "nom": "TPRM",
            "env": "prod",
            "cause": "injoignable",
            "debut": "2026-11-21T03:00:00",
            "fin": "2026-11-21T03:40:00",
        }
    ]
    w = veilleur(tmp_path, {}, datetime(2026, 11, 23, 8, 5), {"clos": clos})
    w.passer()
    assert textes(w, "https://teams/equipe") == ["Récapitulatif du week-end"]
    assert "1 panne(s) depuis vendredi 20 h" in json.dumps(w.http.postes("https://teams/equipe"), ensure_ascii=False)
    w2 = veilleur(tmp_path, {}, datetime(2026, 11, 23, 8, 10), w.memoire)
    w2.passer()
    assert textes(w2, "https://teams/") == []  # une seule fois
    calme = veilleur(tmp_path, {}, datetime(2026, 11, 30, 8, 5), {})
    calme.passer()
    assert "Week-end calme" in json.dumps(calme.http.postes("https://teams/equipe"), ensure_ascii=False)


@pytest.mark.exigence("EX-158")
def test_a_trial_does_nothing_and_says_what_it_would_do(tmp_path: Path, capsys):
    docker = v.Docker("veille@srv", essai=True)
    assert docker.agir("docker restart x") == (True, "essai")
    w = veilleur(tmp_path, {"https://tprm.bank/health": TOMBE}, essai=True, docker=FauxDocker([]))
    w.passer()
    assert w.http.postes("https://teams/") == [] and w.http.postes(HUB + "/health/incidents") == []
    assert "[essai] Teams ouverture" in capsys.readouterr().out


def test_the_settings_the_memory_and_the_docker_parts(tmp_path: Path, monkeypatch):
    r = v.reglages(
        ["--hub", HUB, "--serveur", "PROD=veille@srv", "--etat", str(tmp_path / "e.json")],
        {"MONITORING_TOKEN": "j", "TEAMS_EQUIPE_URL": "https://t"},
    )
    assert r.serveurs == {"prod": "veille@srv"} and r.jeton == "j" and r.teams_copie == "" and r.hub_env == "prod"
    with pytest.raises(SystemExit):
        v.reglages(["--hub", HUB, "--serveur", "prod"], {})
    assert v.lire_memoire(tmp_path / "absente.json") == {}
    v.ecrire_memoire(tmp_path / "d" / "e.json", {"a": 1})
    assert v.lire_memoire(tmp_path / "d" / "e.json") == {"a": 1}
    docker = v.Docker("veille@srv")
    sorties = {
        "docker ps": (0, '{"Names": "govco.bnp", "Image": "r/govco:1"}\n{"Names": "autre", "Image": "r/tprm-platform:2"}\nnon'),
        "docker inspect": (0, '{"Running": true}'),
        "df": (0, "/dev/a 100 95 5 95% /\n/dev/b 100 10 90 10% /var"),
    }
    monkeypatch.setattr(docker, "ssh", lambda c, d=60: next((x for k, x in sorties.items() if c.startswith(k)), (0, "27.1")))
    assert docker.conteneur_de("govco")["Names"] == "govco.bnp" and docker.conteneur_de("tprm-platform")["Names"] == "autre"
    assert docker.conteneur_de("x") is None and docker.etat("govco.bnp") == {"Running": True}
    assert docker.disque() == "/ plein à 95%" and docker.joignable() == (True, "27.1")
    assert v.demarre_depuis({"StartedAt": "2026-11-24T09:58:00.1Z"}, datetime(2026, 11, 24, 10, 0)) == timedelta(minutes=2)
    assert v.demarre_depuis({}, MARDI) is None
    assert v.Http().appel("file:///etc/passwd").erreur.startswith("adresse refusée")
    assert v.Http().appel("http://127.0.0.1:9/").code == 0


def test_a_teams_trial_sends_one_card_to_each_conversation_and_says_what_teams_answered(capsys):
    http = FauxHttp({"https://equipe": v.Reponse(202, b""), "https://copie": v.Reponse(401, b"no sig")})
    assert v.essai_teams(["--teams-essai"], {"TEAMS_EQUIPE_URL": "https://equipe", "TEAMS_COPIE_URL": "https://copie"}, http) == 2
    said = capsys.readouterr().out
    assert "Teams équipe : envoyé 202" in said and "Teams copie : refusé 401" in said and "no sig" in said
    assert http.postes("https://equipe")[0]["attachments"][0]["content"]["body"][0]["text"] == "Essai du veilleur"
    # without the Jenkins secrets, nothing is sent
    http = FauxHttp({})
    assert v.essai_teams([], {}, http) == 0
    assert http.appels == [] and "Teams équipe : pas d'adresse" in capsys.readouterr().out
