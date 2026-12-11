"""Le suivi des incidents (07/12/2026, Bruno : « avoir une gestion pour la création d'incidents pour avoir un suivi propre ;
in fine ils devront aller dans ServiceNow ») : catégories, états, priorités, propositions, « pas un incident »."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from bnp_shared.db import make_engine
from ia_project_hub import incidents, jobs
from ia_project_hub.models import Incident


@pytest.mark.exigence("EX-285")
def test_la_priorite_suit_la_matrice_servicenow():
    pairs = ((1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (2, 3), (3, 3))
    assert [incidents.priority(i, u) for i, u in pairs] == [1, 2, 2, 3, 3, 4, 5]


@pytest.mark.exigence("EX-285")
def test_la_categorie_se_deduit_de_la_cause():
    assert incidents.category_of("appli", "injoignable") == "disponibilite"
    assert incidents.category_of("modele", "injoignable") == "modele_ia"
    assert incidents.category_of("appli", "lente") == "performance"
    assert incidents.category_of("appli", "environnement") == "deploiement"
    assert incidents.category_of("appli", "degradee") == "erreur"
    assert incidents.category_of("appli", "") == "autre"


@pytest.mark.exigence("EX-285")
def test_la_migration_range_le_stock(tmp_path: Path, monkeypatch):
    from alembic import command
    from alembic.config import Config

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(jobs.ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(jobs.ROOT / "migrations"))
    command.upgrade(config, "0043")
    engine = make_engine(url)
    insert = (
        "INSERT INTO hub_incidents (key, name, env, kind, cause, detail, started_at, ended_at, seen_at, actions, told,"
        " closed_by, note) VALUES (:k, :n, :e, :kind, :c, '', '2026-12-01 10:00', :end, '2026-12-01 10:05', '[]', '[]',"
        " :by, '')"
    )
    with engine.begin() as con:
        con.execute(
            text(insert),
            {"k": "tprm:prod", "n": "TPRM", "e": "prod", "kind": "appli", "c": "injoignable", "end": "2026-12-01 10:30", "by": "veilleur"},
        )
        con.execute(
            text(insert), {"k": "govco:prod", "n": "GovCo", "e": "prod", "kind": "appli", "c": "pas-demarre", "end": None, "by": ""}
        )
        con.execute(
            text(insert), {"k": "modele:qwen", "n": "qwen", "e": "prod", "kind": "modele", "c": "injoignable", "end": None, "by": ""}
        )
        con.execute(
            text(insert),
            {"k": "tprm:dev", "n": "TPRM", "e": "dev", "kind": "appli", "c": "lente", "end": "2026-12-01 11:00", "by": "Morgan"},
        )
    command.upgrade(config, "0044")
    with Session(engine) as db:
        rows = {x.key: x for x in db.query(Incident)}
    clos, ouvert, modele, dev = rows["tprm:prod"], rows["govco:prod"], rows["modele:qwen"], rows["tprm:dev"]
    assert (clos.state, clos.category, clos.origin, clos.resolution_code) == ("resolu", "disponibilite", "veilleur", "revenu_seul")
    assert (ouvert.state, ouvert.priority, ouvert.title) == ("nouveau", 1, "GovCo")
    assert (modele.origin, modele.category) == ("passerelle", "modele_ia")
    assert (dev.priority, dev.category, dev.resolution_code, dev.resolved_by) == (3, "performance", "corrige", "Morgan")
    assert clos.resolved_at == datetime(2026, 12, 1, 10, 30)


# Ce qui compte comme incident --------------------------------------------------------------------------------------------

NOW = datetime(2026, 12, 7, 12, 0)


@pytest.fixture()
def db(tmp_path: Path, monkeypatch):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    with Session(make_engine(url)) as found:
        yield found


def ajoute(db: Session, **fields) -> Incident:
    values = {
        "key": "tprm:prod",
        "name": "TPRM",
        "env": "prod",
        "kind": "appli",
        "cause": "injoignable",
        "started_at": NOW - timedelta(hours=1),
        "seen_at": NOW,
        "state": "nouveau",
        "category": "disponibilite",
    }
    values.update(fields)
    row = Incident(**values)
    db.add(row)
    db.flush()
    return row


@pytest.mark.exigence("EX-285")
def test_une_proposition_et_un_pas_un_incident_ne_comptent_nulle_part(db: Session):
    ajoute(db, state="propose")
    ajoute(db, state="pas_un_incident", ended_at=NOW)
    assert incidents.under_way(db) == []
    assert incidents.lived_since(db, NOW - timedelta(days=7)) == []
    counted = incidents.tiles(incidents.history(db, NOW), NOW)
    assert (counted["ouverts"], counted["mois"], counted["retablissement"]) == (0, 0, None)
    assert incidents.proposals_count(db) == 1


@pytest.mark.exigence("EX-285")
def test_la_meteo_ignore_un_incident_d_acces(db: Session):
    ajoute(db, category="acces", key="hc:prod", cause="")
    assert incidents.under_way(db, technical_only=True) == []
    assert incidents.lived_since(db, NOW - timedelta(days=7), technical_only=True) == []
    assert len(incidents.under_way(db)) == 1


@pytest.mark.exigence("EX-285")
def test_le_stock_clos_du_veilleur_compte_toujours(db: Session):
    ajoute(db, state="resolu", ended_at=NOW - timedelta(minutes=30))
    assert len(incidents.lived_since(db, NOW - timedelta(days=7), technical_only=True)) == 1
    assert incidents.tiles(incidents.history(db, NOW), NOW)["retablissement"] == 30


@pytest.mark.exigence("EX-285")
def test_quoi_de_neuf_lit_la_fin_d_impact_pas_l_etat_clos(db: Session):
    from ia_project_hub import journal

    ajoute(db, state="resolu", ended_at=NOW - timedelta(minutes=30))
    ajoute(db, state="pas_un_incident", ended_at=NOW - timedelta(minutes=20), started_at=NOW - timedelta(hours=30))
    found = journal._incidents(db, ["tprm"], "fr")
    assert [len(x.lived) for x in found] == [1]


# Le cycle de vie, géré par le tech admin ----------------------------------------------------------------------------------

from ia_project_hub import access  # noqa: E402
from ia_project_hub import incidents_suivi as suivi  # noqa: E402
from ia_project_hub.access import AdminError  # noqa: E402

TECH = access.User(login="TECH", name="Morgan Petit", role=access.TECH_ADMIN)
ADMINS = {"TECH": "Morgan Petit", "T2": "Alex Roy"}


@pytest.mark.exigence("EX-287")
def test_ouvrir_un_incident_a_la_main(db: Session):
    row = suivi.open_incident(
        db, key="hc:prod", project="hc", env="prod", category="acces", impact=2, urgency=1, title=" Vanessa n'entre pas ",
        detail="OK en dev", starts="", user=TECH, now=NOW,
    )  # fmt: skip
    assert (row.origin, row.state, row.priority, row.title, row.started_at) == ("tech_admin", "nouveau", 2, "Vanessa n'entre pas", NOW)
    assert (row.assigned_to, row.assigned_name, row.opened_by, row.kind, row.cause) == ("TECH", "Morgan Petit", "TECH", "appli", "")
    for wrong in ({"title": " "}, {"category": "x"}, {"impact": 4}, {"starts": "2099-01-01T10:00"}, {"starts": "hier"}):
        values = dict(key="hc:prod", project="hc", env="prod", category="acces", impact=2, urgency=1, title="t", detail="",
                      starts="", user=TECH, now=NOW)  # fmt: skip
        values.update(wrong)
        with pytest.raises(AdminError):
            suivi.open_incident(db, **values)


@pytest.mark.exigence("EX-287")
def test_valider_une_proposition_la_fait_compter(db: Session):
    n = ajoute(db, state="propose").id
    row = suivi.validate(db, n, "acces", TECH, NOW)
    assert (row.state, row.category, row.validated_by, row.validated_at) == ("nouveau", "acces", "Morgan Petit", NOW)
    with pytest.raises(AdminError):
        suivi.validate(db, n, "acces", TECH, NOW)  # plus une proposition


@pytest.mark.exigence("EX-287")
def test_pas_un_incident_demande_une_raison(db: Session):
    n = ajoute(db, state="propose", origin="hub").id
    with pytest.raises(AdminError):
        suivi.not_an_incident(db, n, "fausse_alerte", "  ", TECH, NOW)
    with pytest.raises(AdminError):
        suivi.not_an_incident(db, n, "corrige", "raison", TECH, NOW)
    row = suivi.not_an_incident(db, n, "demande_acces", "Ses droits manquaient", TECH, NOW)
    assert (row.state, row.resolution_code, row.resolution_note, row.ended_at) == (
        "pas_un_incident",
        "demande_acces",
        "Ses droits manquaient",
        NOW,
    )


@pytest.mark.exigence("EX-287")
def test_resoudre_et_rouvrir(db: Session):
    n = ajoute(db, origin="tech_admin").id
    suivi.move(db, n, "en_cours", TECH, NOW)
    suivi.move(db, n, "en_attente", TECH, NOW)
    row = suivi.resolve(db, n, "corrige", "Redémarré", TECH, NOW)
    assert (row.state, row.resolved_at, row.ended_at, row.resolved_by) == ("resolu", NOW, NOW, "Morgan Petit")
    row = suivi.move(db, n, "en_cours", TECH, NOW)
    assert (row.state, row.resolved_at, row.ended_at, row.resolution_code) == ("en_cours", None, None, "")
    with pytest.raises(AdminError):
        suivi.move(db, n, "clos", TECH, NOW)


@pytest.mark.exigence("EX-287")
def test_un_incident_clos_ne_bouge_plus(db: Session):
    n = ajoute(db, state="clos", ended_at=NOW).id
    for geste in (
        lambda: suivi.reclassify(db, n, "acces", TECH, NOW),
        lambda: suivi.move(db, n, "en_cours", TECH, NOW),
        lambda: suivi.not_an_incident(db, n, "fausse_alerte", "x", TECH, NOW),
        lambda: suivi.resolve(db, n, "corrige", "", TECH, NOW),
    ):
        with pytest.raises(AdminError):
            geste()


@pytest.mark.exigence("EX-287")
def test_assigner_un_tech_admin_et_la_priorite(db: Session):
    n = ajoute(db).id
    row = suivi.set_fields(db, n, impact=1, urgency=3, assigned_to="T2", user=TECH, now=NOW, tech_admins=ADMINS)
    assert (row.priority, row.assigned_to, row.assigned_name) == (3, "T2", "Alex Roy")
    with pytest.raises(AdminError):
        suivi.set_fields(db, n, impact=1, urgency=3, assigned_to="VANESSA", user=TECH, now=NOW, tech_admins=ADMINS)


@pytest.mark.exigence("EX-287")
def test_chaque_geste_laisse_une_note(db: Session):
    n = ajoute(db, state="propose").id
    suivi.validate(db, n, "disponibilite", TECH, NOW)
    suivi.reclassify(db, n, "acces", TECH, NOW)
    suivi.add_note(db, n, "Appelé Vanessa", TECH, NOW + timedelta(minutes=1))
    with pytest.raises(AdminError):
        suivi.add_note(db, n, " ", TECH, NOW)
    notes = suivi.notes_of(db, n)
    assert [x.kind for x in notes] == ["note", "categorie", "etat"]  # la plus récente d'abord
    assert notes[0].text == "Appelé Vanessa" and notes[0].by == "Morgan Petit"


@pytest.mark.exigence("EX-287")
def test_resolu_depuis_sept_jours_est_clos(db: Session):
    ancien = ajoute(db, state="resolu", ended_at=NOW - timedelta(days=8), resolved_at=NOW - timedelta(days=8)).id
    ajoute(db, state="resolu", ended_at=NOW - timedelta(days=2), resolved_at=NOW - timedelta(days=2))
    assert suivi.close_old(db, NOW) == 1
    assert db.get(Incident, ancien).state == "clos"


@pytest.mark.exigence("EX-287")
def test_la_veille_clot_ce_qui_est_resolu_depuis_une_semaine(tmp_path: Path, monkeypatch):
    from ia_project_hub.settings import Settings
    from ia_project_hub.ui_web.app import create_app

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    with Session(make_engine(url)) as found:
        ajoute(found, state="resolu", ended_at=NOW - timedelta(days=30), resolved_at=NOW - timedelta(days=30))
        found.commit()
    app = create_app(Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path)))
    app.state.follow_incidents()
    with Session(make_engine(url)) as found:
        assert found.query(Incident).one().state == "clos"


# Les propositions du hub ------------------------------------------------------------------------------------------------

from ia_project_hub.models import AccessRefusal, WeatherSample  # noqa: E402

NAMES = {"hc": "HC Monitoring", "tprm": "TPRM Platform"}


def refus(db: Session, at: datetime, env: str = "prod", uid: str = "123456", project: str = "hc") -> None:
    db.add(AccessRefusal(project=project, env=env, at=at, rank=0, uid=uid, login="vanessa.x", name="Vanessa X", why="no role"))
    db.flush()


def propositions(db: Session) -> list:
    return list(db.query(Incident).filter(Incident.origin == "hub").order_by(Incident.id))


@pytest.mark.exigence("EX-288")
def test_un_acces_refuse_en_prod_n_est_jamais_propose(db: Session):
    """07/12/2026, Bruno : un accès refusé n'est pas un incident, c'est une demande suivie dans les droits d'accès."""
    for minutes in (50, 30, 10):
        refus(db, NOW - timedelta(minutes=minutes))
    refus(db, NOW - timedelta(days=3), env="dev")
    assert suivi.propose(db, NOW, NAMES) == 0
    assert propositions(db) == []
    assert db.query(AccessRefusal).count() == 4  # les refus restent tracés


def stock_acces(url: str) -> dict:
    with Session(make_engine(url)) as found:
        a = ajoute(found, key="acces:hc:123456", project="hc", origin="hub", category="acces", state="propose", title="Accès refusé")
        b = ajoute(found, key="acces:tprm:654321", origin="hub", category="acces", state="nouveau", title="Validé avant")
        c = ajoute(found, key="lent:tprm:prod", origin="hub", category="performance", state="propose", title="Lenteur")
        found.commit()
        return {"propose": a.id, "valide": b.id, "lent": c.id}


@pytest.mark.exigence("EX-293")
def test_au_demarrage_les_propositions_d_acces_deviennent_pas_un_incident(tmp_path: Path, monkeypatch):
    from ia_project_hub.models import IncidentNote

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    ids = stock_acces(url)
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["init-db"]) == 0  # une seule fois : rien de plus au second démarrage
    with Session(make_engine(url)) as found:
        a, b, c = (found.get(Incident, ids[k]) for k in ("propose", "valide", "lent"))
        assert (a.state, a.resolution_code, a.resolved_by) == ("pas_un_incident", "demande_acces", "IA Hub")
        assert a.resolution_note == "Accès refusé : suivi dans les droits d'accès"
        assert a.ended_at is not None and a.resolved_at is not None
        assert (b.state, c.state) == ("nouveau", "propose")  # ce qu'un tech admin a validé, et le reste, intouchés
        notes = found.query(IncidentNote).filter(IncidentNote.incident_id == a.id).all()
        assert [x.kind for x in notes] == ["etat"] and found.query(Incident).count() == 3


def releve(db: Session, at: datetime, project: str = "tprm", ms: int = 200, errors: int = 0) -> None:
    db.add(WeatherSample(taken_at=at, project=project, state="soleil", ms=ms, errors=errors))
    db.flush()


@pytest.mark.exigence("EX-288")
def test_erreurs_et_lenteur_se_proposent_puis_se_ferment_seules(db: Session):
    for minutes in (10, 5, 0):
        releve(db, NOW - timedelta(minutes=minutes), ms=1500, errors=12)
    releve(db, NOW, project="hc", ms=1500, errors=0)  # un seul relevé lent : rien
    assert suivi.propose(db, NOW, NAMES) == 2
    rows = {x.key: x for x in propositions(db)}
    assert sorted(rows) == ["erreurs:tprm:prod", "lent:tprm:prod"]
    assert (rows["erreurs:tprm:prod"].category, rows["lent:tprm:prod"].category) == ("erreur", "performance")
    assert rows["lent:tprm:prod"].title == "Lenteur en prod : TPRM Platform"
    releve(db, NOW + timedelta(minutes=5))
    assert suivi.propose(db, NOW + timedelta(minutes=5), NAMES) == 0
    assert {x.state for x in propositions(db)} == {"pas_un_incident"}


@pytest.mark.exigence("EX-288")
def test_une_erreur_ecartee_revient_si_le_signal_s_est_interrompu(db: Session):
    releve(db, NOW, errors=12)
    suivi.propose(db, NOW, NAMES)
    suivi.not_an_incident(db, propositions(db)[0].id, "fausse_alerte", "Erreurs connues", TECH, NOW)
    releve(db, NOW + timedelta(minutes=5), errors=12)
    assert suivi.propose(db, NOW + timedelta(minutes=5), NAMES) == 0  # toujours là : muette
    releve(db, NOW + timedelta(minutes=10), errors=0)
    suivi.propose(db, NOW + timedelta(minutes=10), NAMES)
    releve(db, NOW + timedelta(minutes=15), errors=12)
    assert suivi.propose(db, NOW + timedelta(minutes=15), NAMES) == 1


@pytest.mark.exigence("EX-288")
def test_la_veille_fait_les_propositions(tmp_path: Path, monkeypatch):
    from ia_project_hub.settings import Settings
    from ia_project_hub.ui_web.app import create_app

    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    with Session(make_engine(url)) as found:
        releve(found, datetime.now() - timedelta(minutes=1), errors=12)
        found.commit()
    app = create_app(Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path)))
    app.state.propose_incidents()
    with Session(make_engine(url)) as found:
        assert found.query(Incident).one().state == "propose"


# Relecture finale (07/12/2026) ----------------------------------------------------------------------------------------


@pytest.mark.exigence("EX-288")
def test_une_proposition_jamais_validee_qui_se_ferme_seule_ne_compte_pas(db: Session):
    for minutes in (10, 5, 0):
        releve(db, NOW - timedelta(minutes=minutes), ms=1500, errors=12)
    suivi.propose(db, NOW, NAMES)
    releve(db, NOW + timedelta(minutes=5))
    suivi.propose(db, NOW + timedelta(minutes=5), NAMES)
    assert {(x.state, x.resolution_code) for x in propositions(db)} == {("pas_un_incident", "revenu_seul")}
    assert incidents.lived_since(db, NOW - timedelta(days=7)) == []
    assert suivi.of_project(db, "tprm") == ([], [])


@pytest.mark.exigence("EX-287")
def test_une_proposition_ne_se_resout_pas_elle_se_valide_ou_s_ecarte(db: Session):
    row = ajoute(db, state="propose")
    with pytest.raises(AdminError):
        suivi.resolve(db, row.id, "corrige", "", TECH, NOW)


@pytest.mark.exigence("EX-288")
def test_une_erreur_ecartee_reste_muette_meme_si_les_tours_sont_longs(db: Session):
    releve(db, NOW, errors=12)
    suivi.propose(db, NOW, NAMES)
    suivi.not_an_incident(db, propositions(db)[0].id, "fausse_alerte", "Erreurs connues", TECH, NOW)
    for minutes in (7, 14, 21):  # un tour de veille dure 5 minutes et ses lectures
        releve(db, NOW + timedelta(minutes=minutes), errors=12)
        assert suivi.propose(db, NOW + timedelta(minutes=minutes), NAMES) == 0


@pytest.mark.exigence("EX-286")
def test_un_geste_du_tech_admin_laisse_au_veilleur_la_fin_de_la_panne(db: Session):
    row = ajoute(db, origin="veilleur")
    suivi.resolve(db, row.id, "corrige", "Redémarré", TECH, NOW)
    assert row.ended_at is None  # la panne court encore : le veilleur dira sa fin
    fin = (NOW + timedelta(minutes=20)).isoformat()
    item = {"cle": "tprm:prod", "nature": "appli", "cause": "injoignable", "debut": row.started_at.isoformat(), "fin": fin, "env": "prod"}
    body = {"incidents": [item]}
    incidents.record(db, body, NOW + timedelta(minutes=25), ["tprm"])
    assert (row.ended_at, row.state, row.resolution_code) == (NOW + timedelta(minutes=20), "resolu", "corrige")
