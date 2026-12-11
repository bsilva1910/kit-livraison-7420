"""Le nombre de requêtes des pages principales ne grandit pas avec les données (26/11/2026, bnp_shared.queries 0.24.0).

À la banque, les pages de TPRM Platform prenaient sept à dix secondes : environ 6 800 requêtes pour une page, une
lecture par contrat dans une boucle, que les quelques lignes fictives des tests ne montraient pas. Chaque page est
ouverte avec peu de lignes dans chaque table qu'elle lit, puis avec dix fois plus : le nombre de requêtes doit rester
le même, à queries.SLACK près. Un échec nomme la requête qui a grandi : une lecture dans une boucle, à faire une fois
pour toutes les lignes. Une nouvelle page principale s'ajoute à PAGES ; jamais de marge relevée."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from bnp_shared import queries
from bnp_shared.monitoring import Remote, RemoteLogs
from ia_project_hub import jobs, langue, passerelle
from ia_project_hub.models import (
    AccessRefusal,
    AccessRequest,
    AdventAnswer,
    AdventCharacter,
    AdventDoor,
    AdventHeart,
    AiNote,
    AiTool,
    BankTransfer,
    Bauble,
    Feedback,
    Idea,
    IdeaSupport,
    Incident,
    IncidentNote,
    LlmEvent,
    LlmModel,
    LlmSample,
    Maintenance,
    NewProject,
    NewProjectTranscript,
    Person,
    PersonalToken,
    PoProject,
    ProjectFollow,
    ProjectNote,
    Question,
    Release,
    ReleaseEvent,
    RequirementChange,
    RequirementSync,
    RequirementVersion,
    RightsRequestIgnored,
    SurveyAnswer,
    TourScore,
    UnknownSignIn,
)
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

FEW, COPIES = 2, 10
PROJECTS = ("tprm", "govco", "hub")
DEPOTS = {"tprm": "tprm-platform", "govco": "govco", "hub": "ia-project-hub"}
AT = datetime(2026, 11, 20, 9, 30)
REPORT = {"version": "0.30.0", "shared": "0.24.0", "env": "DEV", "at": "2026-11-20T09:00:00", "connectors": [], "sources": []}

PAGES = (
    "/index.html",
    "/portal",
    "/portal/idees",  # la boîte à idées (porte 7)
    "/portal/idees?tri=date&etat=attente",
    "/projets/tprm.html",
    "/projets/tprm-exigences.html",
    "/projets/tprm-livraisons.html",
    "/projets/tprm-architecture.html",
    "/projets/tprm-release.html",
    "/exigences/a-valider",
    "/exigences/tprm/EX-001",
    "/exigences/tprm/EXPO-901",
    "/cadrage/projet-1",
    "/admin/acces",
    "/admin/droits",  # les droits des applications (07/12/2026) : la recherche d’une personne
    "/admin/droits?vue=demandes",  # les demandes à vérifier : refus, demandes du portail, ignorées (tâche 10)
    "/admin/releases",
    "/admin/planning",
    "/admin/planning/tprm",
    "/admin/incidents",
    "/admin/incidents/1",  # la fiche d'un incident, ses notes de travail
    "/admin",  # le tableau de bord du tech admin (07/12/2026)
    "/admin/jetons",
    "/admin/demandes",
    "/admin/avis",
    "/demandes",  # les questions au PO (porte 10) et les demandes d'accès (porte 19)
    "/demandes?vue=acces",
    "/admin/ia",
    "/portal/nouveautes",  # en aperçu : le tech admin
    "/portal/ia",
    "/admin/synchro",
    "/admin/logs?appli=tprm&env=dev",
    "/monitoring.html",
    "/adventcalendar/tournee",  # le classement du jeu (porte 12-13)
    "/adventcalendar/sapin?apercu=1",  # le sapin et ses boules (porte 5), sur sa page depuis le 07/12/2026
    "/adventcalendar/personnage",  # la répartition de l'équipe (porte 9)
    "/adventcalendar",  # les portes que la personne a ouvertes
    "/adventcalendar/vrai-ou-faux",  # ses réponses et celles des collègues (porte 23)
    "/portal/meteo",  # la météo lit aussi les modèles de la passerelle (07/12/2026)
    "/passerelle",  # la page Modèles IA
)


def read(name: str, url: str, token: str) -> Remote:
    return Remote(name, url, "ok", REPORT, "")


def read_logs(url: str, token: str) -> RemoteLogs:
    return RemoteLogs(url, True, (), ("20/11/2026 09:00:00 INFO app Application started",))


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo", "--if-empty"]) == 0
    return Settings(
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        tech_admins_raw="TECH",
        release_asked=True,
        monitoring_token="k" * 32,
    )


def fill(db: Session, start: int, stop: int) -> None:
    """Lines start to stop - 1 of every table the pages read, under keys of their own."""
    for i in range(start, stop):
        login = "PO%03d" % i
        db.add(Person(login=login, name="Personne %d" % i, role="po", created_at=AT, email="p%d@example.org" % i))
        db.add(PoProject(login=login, project=PROJECTS[i % len(PROJECTS)]))
        db.add(Bauble(login=login, first_name="Prénom %d" % i, colour="or", wish="Vœu %d" % i, hung_at=AT, changed_at=AT, removed_by=""))
        for trial in (True, False):  # TECH a fait le quiz : la page montre la répartition
            taker = "TECH" if i == 1 else login
            db.add(AdventCharacter(login=taker, name=taker, character="lutin", head="lutin", trial=trial, answered_at=AT))
        db.add(AdventDoor(login="TECH", day=i % 24 + 1, opened_at=AT))
        db.add(AdventHeart(login=login, slot=1, door=i % 18 + 1, trial=False, changed_at=AT))
        db.add(AdventAnswer(login=login, statement="mots", said=True, trial=False, answered_at=AT))
        for essai in (True, False):
            db.add(TourScore(login=login, name=login, score=i, deliveries=i, trial=essai, reached_at=AT, played_at=AT))
        for project in PROJECTS:
            db.add(Feedback(project=project, login=login, name=login, up=True, word="Bien", trial=False, given_at=AT, changed_at=AT))
            db.add(Feedback(project=project, login=login, name=login, up=True, word="Bien", trial=True, given_at=AT, changed_at=AT))
        for trial in (True, False):
            for done in (None, AT):
                asked = Question(project=PROJECTS[0], login=login, name=login, text="Question %d" % i, trial=trial, asked_at=AT)
                asked.answered_at, asked.published_at = done, done
                db.add(asked)
                state = "refusee" if done else "attente"
                held = AccessRequest(project=PROJECTS[0], login=login, name=login, reason="Essai", trial=trial, asked_at=AT, state=state)
                held.decided_at = done
                db.add(held)
        for trial in (False, True):  # avant le 7 décembre, les essais du tech admin
            idea = Idea(
                project=PROJECTS[i % 3], login=login, name=login, sentence="Idée %d" % i, why="Pourquoi", dropped_at=AT, trial=trial
            )
            idea.removed_by = idea.answered_by = idea.answer = idea.state = ""
            db.add(idea)
            db.flush()
            db.add(IdeaSupport(idea_id=idea.id, login="TECH", name="Tech", given_at=AT))
        answer = SurveyAnswer(month="2026-12", login=login, name=login, overall=4, easy=3, useful=5, word="Bien", answered_at=AT)
        db.add(answer)
        db.add(AccessRefusal(project=PROJECTS[i % 3], env="dev", at=datetime.now(), rank=i, uid="R%05d" % i, login="", name="R", why=""))
        db.add(RightsRequestIgnored(uid="R%05d" % i, project=PROJECTS[0], word="Parti", by="Tech", at=AT))
        db.add(UnknownSignIn(key="U%05d" % i, uid="U%05d" % i, name="Inconnu %d" % i, first_at=AT, last_at=AT))
        db.add(PersonalToken(login="TECH", name="Tech", label="Outil %d" % i, digest="%064d" % i, hint="hub_%d" % i, created_at=AT))
        db.add(Incident(key="app%d:dev" % i, name="Appli %d" % i, env="dev", kind="appli", cause="injoignable", started_at=AT, seen_at=AT))
        db.add(IncidentNote(incident_id=1, at=AT, by="Tech", kind="note", text="Note %d" % i))
        db.add(AiTool(name="Outil %d" % i, needs="coder", purpose="Coder", purpose_en="Code", changed_by="Tech", changed_at=AT))
        db.add(AiNote(kind="regle", text="Relire", text_en="Read", changed_by="Tech", changed_at=AT))
        db.add(LlmModel(name="modele-%d-8b" % i, first_seen=AT, last_seen=AT, uses='["code"]', kind="conversation"))
        db.add(LlmModel(name="retire-%d" % i, first_seen=AT, last_seen=AT, gone_at=AT, uses="[]"))
        db.add(LlmSample(taken_at=datetime.now() - timedelta(minutes=i), model="modele-%d-8b" % i, ok=True, ms=100 + i, reason=""))
        db.add(LlmSample(taken_at=datetime.now() - timedelta(minutes=i), model="", ok=True, ms=200, reason=""))
        db.add(LlmEvent(model="modele-%d-8b" % i, what="arrive", at=AT))
        db.add(
            Incident(
                key="tprm:prod",
                name="TPRM",
                env="prod",
                kind="appli",
                cause="http",
                started_at=AT - timedelta(days=i),
                ended_at=AT,
                seen_at=AT,
            )
        )
        db.add(Maintenance(key="app%d" % i, starts_at=AT, ends_at=AT + timedelta(days=30), reason="Essai", by="Tech", at=AT))
        db.add(
            RequirementSync(
                direction="import", source="DEV", exported_at=AT, exported_by="Tech", by="Tech", at=AT, projects="tprm", sha256="%064d" % i
            )
        )
        new = NewProject(
            key="projet-%d" % i, state="cadrage", name="Projet %d" % i, need="Un besoin.", created_by="Tech", created_login="TECH"
        )
        new.created_at = new.changed_at = AT
        db.add(new)
        asked = NewProject(
            key="demande-%d" % i, state="demande", name="Demande %d" % i, need="Un besoin.", created_by="Tech", created_login="TECH"
        )
        asked.created_at = asked.changed_at = AT
        db.add(asked)
        db.flush()
        db.add(NewProjectTranscript(project_id=new.id, name="atelier-%d.txt" % i, text="Bonjour.", by="Tech", at=AT))
        for project in PROJECTS:
            number = "EXPO-%03d" % (900 + i)
            db.add(
                RequirementChange(
                    project=project,
                    number=number,
                    added=True,
                    persona="Tous les utilisateurs",
                    function="Accès",
                    want="voir la ligne %d" % i,
                    so_that="la retrouver",
                    changed_by="Tech",
                    changed_at=AT,
                    lang="fr",
                )
            )
            db.add(RequirementVersion(project=project, number=number, action="ajoutee", by="Tech", at=AT, want="voir la ligne %d" % i))
            existing = "EX-%03d" % i
            db.add(
                RequirementChange(project=project, number=existing, validated_by="Tech", validated_at=AT, changed_by="Tech", changed_at=AT)
            )
            db.add(RequirementVersion(project=project, number=existing, action="validee", by="Tech", at=AT))
            release = Release(
                project=project,
                depot=DEPOTS[project],
                version="0.%d.0" % i,
                filename="%s-0.%d.0.zip" % (DEPOTS[project], i),
                size=10,
                sha256="%064d" % i,
                uploaded_by="Tech",
                uploaded_at=AT + timedelta(minutes=i),
                dev_asked_at=AT + timedelta(minutes=i),
                purged_at=AT + timedelta(minutes=i),
            )
            db.add(release)
            db.flush()
            db.add(ReleaseEvent(release_id=release.id, action="depose", by="Tech", at=AT, detail=""))
            db.add(ReleaseEvent(release_id=release.id, action="dev", by="Tech", at=AT, detail=""))
            db.add(ProjectNote(project=project, kind="note", text="Note %d" % i, by="Tech", at=AT))
            db.add(BankTransfer(project=project, depot=DEPOTS[project], delivery=i, day=date(2026, 11, 1), by="Tech", at=AT))
    db.commit()


def count(client: TestClient) -> Dict[str, queries.Count]:
    for page in PAGES:  # the first opening writes what the hub does once (harvest, sweep of the releases)
        assert client.get(page).status_code == 200, page
    out = {}
    for page in PAGES:
        with queries.counted() as found:
            client.get(page)
        out[page] = found
    return out


@pytest.mark.exigence("EX-163")
def test_the_statements_of_a_page_do_not_grow_with_the_data(settings: Settings) -> None:
    db = Session(create_engine(settings.database_url))
    for project in PROJECTS:
        db.add(ProjectFollow(project=project, state="en-cours", next_step="Atelier", changed_by="Tech", changed_at=AT))
    fill(db, 1, 1 + FEW)
    client = TestClient(create_app(settings, monitor=read, logs_reader=read_logs))
    client.app.state.gateway_reading = passerelle.Reading(datetime.now().replace(microsecond=0), True)  # type: ignore[attr-defined]
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    few = count(client)
    fill(db, 1 + FEW, 1 + FEW * COPIES)
    many = count(client)
    db.close()
    failures: List[str] = []
    for page in PAGES:
        assert many[page].total > 0, page
        try:
            queries.assert_flat(few[page], many[page], what=page)
        except AssertionError as exc:
            failures.append(str(exc))
    assert not failures, "\n\n".join(failures)
