"""Monitoring of the gateway of the language model (07/12/2026): the hub says its own model in its details."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from bnp_shared import monitoring, queries
from ia_project_hub import jobs, langue, llm, passerelle, vitrine
from ia_project_hub.models import Incident, IncidentNote, LlmEvent, LlmModel, LlmSample
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

TOKEN = "k" * 32


def _details(tmp_path: Path, monkeypatch, llm_enabled: bool) -> dict:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_CIB_MODEL", "llama3.3-70b")
    assert jobs.main(["init-db"]) == 0
    settings = Settings(
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        monitoring_token=TOKEN,
        llm_enabled=llm_enabled,
    )
    found = TestClient(create_app(settings)).get("/health/details", headers={monitoring.TOKEN_HEADER: TOKEN})
    assert found.status_code == 200
    return found.json()


@pytest.mark.exigence("EX-271")
def test_le_hub_dit_son_modele_dans_ses_details(tmp_path: Path, monkeypatch):
    assert _details(tmp_path, monkeypatch, True)["models"] == [{"name": "llama3.3-70b", "usage": "default"}]


@pytest.mark.exigence("EX-271")
def test_le_hub_sans_modele_allume_ne_dit_aucun_modele(tmp_path: Path, monkeypatch):
    assert "models" not in _details(tmp_path, monkeypatch, False)


# La lecture de la passerelle toutes les 5 minutes (EX-272) ------------------------------------------------------------

ICI = datetime(2026, 12, 7, 10, 0, 0)


def base(tmp_path: Path) -> Session:
    moteur = create_engine("sqlite:///%s" % (tmp_path / "passerelle.db"))
    for table in (LlmModel, LlmSample, LlmEvent, Incident, IncidentNote):
        table.__table__.create(moteur)  # type: ignore[attr-defined]
    return Session(moteur)


class Passerelle:
    """La passerelle imitée : la liste qu'elle donne, ce que chaque appel répond, et qui a été appelé."""

    def __init__(self, liste: list[str], echecs: dict[str, BaseException] | None = None, muette: bool = False) -> None:
        self.liste, self.echecs, self.muette = liste, echecs or {}, muette
        self.appels: list[str] = []

    async def lister(self) -> list[str]:
        if self.muette:
            raise ConnectionError("gateway down")
        return list(self.liste)

    async def sonder(self, modele: str) -> None:
        self.appels.append(modele)
        if modele in self.echecs:
            raise self.echecs[modele]

    @property
    def gateway(self) -> passerelle.Gateway:
        return (self.lister, self.sonder)


def lire(db: Session, utilises: dict[str, list[str]], p: Passerelle, quand: datetime = ICI) -> passerelle.Reading:
    return asyncio.run(passerelle.read(db, utilises, quand, p.gateway))


@pytest.mark.exigence("EX-272")
def test_taille_lue_dans_le_nom():
    assert passerelle.size_of("gemma-4-31b-ITG") == 31.0
    assert passerelle.size_of("llama3.1-8b") == 8.0
    assert passerelle.size_of("bge-m3") is None
    assert passerelle.size_of("gpt-oss-120B") == 120.0


@pytest.mark.exigence("EX-272")
def test_un_modele_absent_une_fois_n_est_pas_en_panne(tmp_path: Path):
    with base(tmp_path) as db:
        p = Passerelle(["autre"])
        lu = lire(db, {"gemma-4-31b-ITG": ["tprm"]}, p)
        assert lu.listed_ok and lu.models == ["autre"] and lu.down == {}
        assert p.appels == []  # absent : pas appelé
        echantillon = db.scalars(select(LlmSample).where(LlmSample.model == "gemma-4-31b-ITG")).one()
        assert not echantillon.ok and echantillon.reason == "absent"


@pytest.mark.exigence("EX-272")
def test_un_modele_absent_deux_fois_l_est(tmp_path: Path):
    with base(tmp_path) as db:
        p = Passerelle(["autre"])
        lire(db, {"gemma-4-31b-ITG": ["tprm"]}, p)
        assert lire(db, {"gemma-4-31b-ITG": ["tprm"]}, p, ICI + timedelta(minutes=5)).down == {"gemma-4-31b-ITG": "absent"}
        p.liste.append("gemma-4-31b-ITG")  # revenu : rétabli à la première lecture réussie
        assert lire(db, {"gemma-4-31b-ITG": ["tprm"]}, p, ICI + timedelta(minutes=10)).down == {}


@pytest.mark.exigence("EX-272")
def test_un_meme_modele_de_deux_applis_est_appele_une_fois(tmp_path: Path):
    rapports = {
        "tprm": {"models": [{"name": "m", "usage": "default"}, {"name": "m", "usage": "Contract reading"}]},
        "govco": {"models": [{"name": " m ", "usage": "default"}, {"name": "", "usage": "x"}]},
        "hc": {"errors_24h": 0},  # sans modèle : ignoré
    }
    utilises = passerelle.used(rapports)
    assert utilises == {"m": ["govco", "tprm"]}
    with base(tmp_path) as db:
        p = Passerelle(["m"])
        lu = lire(db, utilises, p)
        assert p.appels == ["m"] and lu.down == {}
        assert {(e.model, e.ok) for e in db.scalars(select(LlmSample))} == {("", True), ("m", True)}


@pytest.mark.exigence("EX-272")
def test_embedding_jamais_appele(tmp_path: Path):
    assert passerelle.silent("bge-m3", "") and passerelle.silent("multilingual-e5-large", "")
    assert passerelle.silent("x", "rerank") and not passerelle.silent("bge-m3", "conversation")
    with base(tmp_path) as db:
        db.add(LlmModel(name="x", first_seen=ICI, last_seen=ICI, kind="embedding"))
        db.commit()
        p = Passerelle(["bge-m3", "x", "chat"])
        lu = lire(db, {"bge-m3": ["tprm"], "x": ["tprm"], "chat": ["govco"]}, p)
        assert p.appels == ["chat"] and lu.down == {}
        # un modèle d'embedding utilisé reste jugé sur sa présence dans /models
        p.liste = ["chat"]
        lire(db, {"bge-m3": ["tprm"]}, p, ICI + timedelta(minutes=5))
        assert lire(db, {"bge-m3": ["tprm"]}, p, ICI + timedelta(minutes=10)).down == {"bge-m3": "absent"}
        assert p.appels == ["chat"]


@pytest.mark.exigence("EX-272")
def test_arrivee_retrait_et_retour_sont_journalises(tmp_path: Path):
    with base(tmp_path) as db:
        p = Passerelle(["a", "b"])
        lire(db, {}, p)
        p.liste = ["a"]
        lire(db, {}, p, ICI + timedelta(minutes=5))
        p.muette = True  # passerelle muette : rien n'est retiré
        lire(db, {}, p, ICI + timedelta(minutes=10))
        p.muette, p.liste = False, ["a", "b"]
        lire(db, {}, p, ICI + timedelta(minutes=15))
        journal = [(e.model, e.what, e.at) for e in db.scalars(select(LlmEvent).order_by(LlmEvent.id))]
        assert journal == [
            ("a", "arrive", ICI),
            ("b", "arrive", ICI),
            ("b", "retire", ICI + timedelta(minutes=5)),
            ("b", "revient", ICI + timedelta(minutes=15)),
        ]
        b = db.get(LlmModel, "b")
        assert b is not None and b.gone_at is None and b.first_seen == ICI and b.last_seen == ICI + timedelta(minutes=15)


@pytest.mark.exigence("EX-272")
def test_incident_ouvert_puis_clos(tmp_path: Path):
    utilises = {"m": ["govco", "tprm"]}
    with base(tmp_path) as db:
        p = Passerelle(["m"], {"m": PermissionError("HTTP 403 Forbidden")})
        for minutes in (0, 5):
            lu = lire(db, utilises, p, ICI + timedelta(minutes=minutes))
            passerelle.incidents_of(db, lu, utilises, ICI + timedelta(minutes=minutes))
        assert lu.down == {"m": "refus"}
        ouvert = db.scalars(select(Incident)).one()
        assert (ouvert.key, ouvert.kind, ouvert.env, ouvert.cause, ouvert.detail) == (
            "modele:m",
            "modele",
            "prod",
            "injoignable",
            "govco, tprm",
        )
        assert ouvert.started_at == ICI + timedelta(minutes=5) and ouvert.ended_at is None
        assert (ouvert.origin, ouvert.category, ouvert.state, ouvert.priority, ouvert.title) == (
            "passerelle",
            "modele_ia",
            "nouveau",
            2,
            "m",
        )
        assert "403" not in "".join(str(e.reason) for e in db.scalars(select(LlmSample)))  # jamais le texte de l'erreur
        p.echecs = {}
        lu = lire(db, utilises, p, ICI + timedelta(minutes=10))
        passerelle.incidents_of(db, lu, utilises, ICI + timedelta(minutes=10))
        clos = db.scalars(select(Incident)).one()
        assert clos.ended_at == ICI + timedelta(minutes=10) and clos.closed_by == "IA Hub"
        assert (clos.state, clos.resolution_code, clos.resolved_by) == ("resolu", "revenu_seul", "IA Hub")
        # la passerelle entière muette deux fois : un incident « modele:* »
        p.muette = True
        for minutes in (15, 20):
            lu = lire(db, utilises, p, ICI + timedelta(minutes=minutes))
            passerelle.incidents_of(db, lu, utilises, ICI + timedelta(minutes=minutes))
        assert not lu.listed_ok and lu.down == {"*": "erreur"}
        tous = db.scalars(select(Incident).where(Incident.ended_at.is_(None))).one()
        assert tous.key == "modele:*" and tous.detail == "govco, tprm"


@pytest.mark.exigence("EX-272")
def test_lent_erreur_et_delai_depasse(tmp_path: Path, monkeypatch):
    async def bloque(modele: str) -> None:
        await asyncio.sleep(1)

    with base(tmp_path) as db:
        monkeypatch.setattr(passerelle, "PROBE_SECONDS", 0.01)
        p = Passerelle(["m"])
        lu = asyncio.run(passerelle.read(db, {"m": ["tprm"]}, ICI, (p.lister, bloque)))
        assert lu.down == {}
        assert db.scalars(select(LlmSample).where(LlmSample.model == "m")).one().reason == "erreur"
        monkeypatch.setattr(passerelle, "MODEL_SLOW_MS", -1)
        lire(db, {"m": ["tprm"]}, p, ICI + timedelta(minutes=5))
        dernier = db.scalars(select(LlmSample).where(LlmSample.model == "m").order_by(LlmSample.id.desc())).first()
        assert dernier is not None and dernier.ok and dernier.reason == "lent" and dernier.ms is not None


@pytest.mark.exigence("EX-272")
def test_echantillons_de_plus_de_30_jours_retires(tmp_path: Path):
    with base(tmp_path) as db:
        db.add(LlmSample(taken_at=ICI - timedelta(days=31), model="", ok=True))
        db.add(LlmSample(taken_at=ICI - timedelta(days=29), model="", ok=True))
        db.commit()
        lire(db, {}, Passerelle([]))
        assert sorted(e.taken_at for e in db.scalars(select(LlmSample))) == [ICI - timedelta(days=29), ICI]


@pytest.mark.exigence("EX-272")
def test_nom_de_modele_coupe_a_200(tmp_path: Path):
    long = "x" * 300
    assert passerelle.used({"tprm": {"models": [{"name": long}]}}) == {"x" * 200: ["tprm"]}
    with base(tmp_path) as db:
        lire(db, {}, Passerelle([long]))
        assert [m.name for m in db.scalars(select(LlmModel))] == ["x" * 200]


@pytest.mark.exigence("EX-272")
def test_la_lecture_ne_grandit_pas_avec_le_nombre_de_modeles(tmp_path: Path):
    def compte(n: int) -> queries.Count:
        dossier = tmp_path / str(n)
        dossier.mkdir()
        noms = ["m%d" % i for i in range(n)]
        with base(dossier) as db:
            lire(db, dict.fromkeys(noms, ["tprm"]), Passerelle(noms))
            with queries.counted() as vu:
                lire(db, dict.fromkeys(noms, ["tprm"]), Passerelle(noms[1:]), ICI + timedelta(minutes=5))
        return vu

    queries.assert_flat(compte(2), compte(20), slack=0)


def application(tmp_path: Path, monkeypatch, llm_enabled: bool, p: Passerelle):
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_CIB_MODEL", "llama3.3-70b")
    assert jobs.main(["init-db"]) == 0
    settings = Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), llm_enabled=llm_enabled)
    return create_app(settings, gateway=p.gateway), url


@pytest.mark.exigence("EX-272")
def test_sans_llm_rien_n_est_lu(tmp_path: Path, monkeypatch):
    p = Passerelle(["llama3.3-70b"])
    app, url = application(tmp_path, monkeypatch, False, p)
    app.state.read_healths()
    assert asyncio.run(app.state.read_gateway()) is None and app.state.gateway_reading is None
    assert p.appels == []
    with Session(create_engine(url)) as db:
        assert db.scalars(select(LlmSample)).first() is None and db.scalars(select(LlmModel)).first() is None


@pytest.mark.exigence("EX-272")
def test_le_hub_lit_la_passerelle_avec_son_propre_modele(tmp_path: Path, monkeypatch):
    p = Passerelle(["llama3.3-70b", "bge-m3"])
    app, url = application(tmp_path, monkeypatch, True, p)
    app.state.read_healths()  # le modèle du hub, pris comme celui de chaque application
    lu = asyncio.run(app.state.read_gateway())
    assert lu is app.state.gateway_reading and lu.listed_ok and lu.down == {}
    assert p.appels == ["llama3.3-70b"]
    with Session(create_engine(url)) as db:
        assert {m.name for m in db.scalars(select(LlmModel))} == {"llama3.3-70b", "bge-m3"}


def test_la_sonde_passe_par_cto_office():
    from cto_office.utils.llm import StandInError

    with pytest.raises(StandInError):  # la doublure du poste ne répond jamais
        asyncio.run(llm.probe("llama3.3-70b"))


def test_les_cas_d_usage_ont_leur_anglais():
    assert set(passerelle.USE_LABELS) == set(passerelle.USES)
    assert all(label in langue.EN_TEXTES for label in passerelle.USE_LABELS.values())
    assert passerelle.GATEWAY_NAME in langue.EN_TEXTES


@pytest.mark.exigence("EX-272")
def test_une_erreur_inattendue_de_la_passerelle_n_arrete_pas_la_veille(tmp_path: Path, monkeypatch, caplog):
    class Bizarre(Exception):
        pass

    async def casse() -> list[str]:
        raise Bizarre("SECRET")

    p = Passerelle([])
    app, _ = application(tmp_path, monkeypatch, True, p)
    app = create_app(app.state.settings, gateway=(casse, p.sonder))
    monkeypatch.setattr(passerelle, "read", lambda *a, **k: (_ for _ in ()).throw(Bizarre("SECRET")))
    assert asyncio.run(app.state.read_gateway()) is None
    assert "SECRET" not in caplog.text


@pytest.mark.exigence("EX-272")
def test_refus_et_liste_vide(tmp_path: Path):
    assert passerelle._reason(PermissionError("HTTP 403")) == "refus"
    assert passerelle._reason(RuntimeError("took 14030 ms")) == "erreur"
    with base(tmp_path) as db:
        p = Passerelle([])  # une liste vide : la passerelle ne sert rien
        lire(db, {"m": ["tprm"]}, p)
        lu = lire(db, {"m": ["tprm"]}, p, ICI + timedelta(minutes=5))
        assert not lu.listed_ok and lu.down == {"*": "erreur"}
        assert db.scalars(select(LlmSample).where(LlmSample.model == "")).first().ok is False  # type: ignore[union-attr]


# Revue finale de la branche (07/12/2026) -------------------------------------------------------------------------------


@pytest.mark.exigence("EX-272")
def test_une_ecriture_passe_pendant_une_sonde_lente(tmp_path: Path):
    """Aucune transaction ouverte pendant les appels à la passerelle : une autre écriture (la fiche d'un modèle) passe."""
    with base(tmp_path) as db:
        lire(db, {"m": ["tprm"]}, Passerelle(["m"]))  # m connu : la lecture suivante mettrait à jour sa ligne
        autre = create_engine("sqlite:///%s" % (tmp_path / "passerelle.db"), connect_args={"timeout": 0.2})
        ecrit: list[bool] = []

        async def sonde_lente(modele: str) -> None:
            with Session(autre) as ailleurs:
                ligne = ailleurs.get(LlmModel, "m")
                assert ligne is not None
                ligne.note = "écrite pendant la sonde"
                ailleurs.commit()
            ecrit.append(True)
            await asyncio.sleep(0)

        lu = asyncio.run(passerelle.read(db, {"m": ["tprm"]}, ICI + timedelta(minutes=5), (Passerelle(["m"]).lister, sonde_lente)))
        assert ecrit == [True] and lu.down == {}
        db.expire_all()
        assert db.get(LlmModel, "m").note == "écrite pendant la sonde"  # type: ignore[union-attr]
        assert db.get(LlmModel, "m").last_seen == ICI + timedelta(minutes=5)  # type: ignore[union-attr]


@pytest.mark.exigence("EX-272")
@pytest.mark.parametrize("erreur", [AttributeError("no set_model SECRET"), TypeError("SECRET"), ImportError("SECRET")])
def test_une_erreur_de_programmation_de_la_sonde_ne_compte_pas(tmp_path: Path, caplog, erreur: BaseException):
    with base(tmp_path) as db:
        p = Passerelle(["m", "n"], {"m": erreur, "n": erreur})
        for minutes in (0, 5):
            caplog.clear()
            lu = lire(db, {"m": ["tprm"], "n": ["govco"]}, p, ICI + timedelta(minutes=minutes))
            assert lu.down == {}
            avertis = [r for r in caplog.records if r.levelname == "WARNING"]
            assert len(avertis) == 1 and type(erreur).__name__ in avertis[0].getMessage()
        assert "SECRET" not in caplog.text
        assert db.scalars(select(LlmSample).where(LlmSample.model.in_(["m", "n"]))).first() is None


def test_noms_des_modeles_lus_dans_un_dict_ou_un_objet(monkeypatch):
    class Objet:
        def __init__(self, **champs: str) -> None:
            self.__dict__.update(champs)

    assert llm.model_name({"id": "a", "object": "model"}) == "a"
    assert llm.model_name({"name": "b"}) == "b"
    assert llm.model_name(Objet(id="c")) == "c"
    assert llm.model_name(Objet(name="d")) == "d"
    assert llm.model_name("e") == "e"

    from cto_office.utils import llm as cto

    class Gestionnaire:
        def __init__(self, settings: object, session: object) -> None:
            pass

        async def fetch_available_models(self) -> list:
            return [{"id": "gemma", "object": "model"}, Objet(id="llama"), "bge-m3"]

    monkeypatch.setattr(cto, "ModelManager", Gestionnaire)
    assert asyncio.run(llm.available_models()) == ["gemma", "llama", "bge-m3"]


@pytest.mark.exigence("EX-272")
@pytest.mark.exigence("EX-273")
def test_un_modele_n_est_lent_qu_au_dela_de_cinq_secondes():
    assert passerelle.MODEL_SLOW_MS == 5000
    vite = LlmSample(taken_at=ICI, model="m", ok=True, ms=1500, reason="")
    lent = LlmSample(taken_at=ICI, model="m", ok=True, ms=5001, reason="")
    assert passerelle._state(vite, False) == vitrine.AVAILABLE
    assert passerelle._state(lent, False) == vitrine.LIGHT


@pytest.mark.exigence("EX-272")
def test_une_liste_ratee_une_fois_garde_les_modeles_en_panne(tmp_path: Path):
    utilises = {"m": ["tprm"]}
    with base(tmp_path) as db:
        p = Passerelle(["m"], {"m": PermissionError("403")})
        lire(db, utilises, p)
        avant = lire(db, utilises, p, ICI + timedelta(minutes=5))
        assert avant.down == {"m": "refus"}
        p.muette = True  # /models rate une fois : on ne sait rien de neuf, m reste en panne
        lu = asyncio.run(passerelle.read(db, utilises, ICI + timedelta(minutes=10), p.gateway, avant))
        assert not lu.listed_ok and lu.down == {"m": "refus"}
        assert passerelle.down_by_app(lu, utilises) == {"tprm": ("m",)}
        lu = asyncio.run(passerelle.read(db, utilises, ICI + timedelta(minutes=15), p.gateway, lu))
        assert lu.down == {"*": "erreur"}  # deux fois : la passerelle entière


@pytest.mark.exigence("EX-272")
def test_une_lecture_en_echec_oublie_la_lecture_d_avant(tmp_path: Path, monkeypatch):
    p = Passerelle(["llama3.3-70b"])
    app, _ = application(tmp_path, monkeypatch, True, p)
    app.state.gateway_reading = passerelle.Reading(ICI, False, down={"*": "erreur"})
    monkeypatch.setattr(passerelle, "read", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert asyncio.run(app.state.read_gateway()) is None
    assert app.state.gateway_reading is None


@pytest.mark.exigence("EX-272")
def test_index_des_echantillons_par_modele(tmp_path: Path, monkeypatch):
    from sqlalchemy import inspect

    _, url = application(tmp_path, monkeypatch, True, Passerelle([]))
    index = {tuple(i["column_names"]) for i in inspect(create_engine(url)).get_indexes("hub_llm_samples")}
    assert ("model", "id") in index
    assert any(tuple(c.name for c in i.columns) == ("model", "id") for i in LlmSample.__table__.indexes)  # type: ignore[attr-defined]


@pytest.mark.exigence("EX-272")
def test_une_erreur_du_hub_sur_la_liste_n_ecrit_rien_et_garde_les_pannes(tmp_path: Path, caplog):
    utilises = {"m": ["tprm"]}
    with base(tmp_path) as db:
        p = Passerelle(["m"], {"m": PermissionError("403")})
        lire(db, utilises, p)
        avant = lire(db, utilises, p, ICI + timedelta(minutes=5))
        passerelle.incidents_of(db, avant, utilises, ICI + timedelta(minutes=5))
        echantillons = db.scalars(select(LlmSample)).all()

        async def liste_cassee() -> list[str]:
            raise ModuleNotFoundError("no module SECRET")

        quand = ICI + timedelta(minutes=10)
        lu = asyncio.run(passerelle.read(db, utilises, quand, (liste_cassee, p.sonder), avant))
        assert lu.down == {"m": "refus"}
        assert db.scalars(select(LlmSample)).all() == echantillons  # rien d'écrit, rien de trop long pour la colonne
        passerelle.incidents_of(db, lu, utilises, quand)
        ouvert = db.scalars(select(Incident).where(Incident.key == "modele:m")).one()
        assert ouvert.ended_at is None
        assert "ModuleNotFoundError" in caplog.text and "SECRET" not in caplog.text


@pytest.mark.exigence("EX-272")
def test_une_erreur_du_hub_sur_la_sonde_ne_clot_pas_l_incident(tmp_path: Path):
    utilises = {"m": ["tprm"]}
    with base(tmp_path) as db:
        p = Passerelle(["m"], {"m": PermissionError("403")})
        lire(db, utilises, p)
        avant = lire(db, utilises, p, ICI + timedelta(minutes=5))
        passerelle.incidents_of(db, avant, utilises, ICI + timedelta(minutes=5))
        p.echecs["m"] = AttributeError("no set_model")
        quand = ICI + timedelta(minutes=10)
        for precedente in (avant, None):  # même après un redémarrage, sans lecture d'avant
            lu = asyncio.run(passerelle.read(db, utilises, quand, p.gateway, precedente))
            passerelle.incidents_of(db, lu, utilises, quand)
            ouvert = db.scalars(select(Incident).where(Incident.key == "modele:m")).one()
            assert ouvert.ended_at is None


@pytest.mark.exigence("EX-272")
def test_la_sonde_demande_un_mot_en_json_et_le_relit(monkeypatch):
    from cto_office.utils import llm as cto

    vus: list[tuple[str, str]] = []

    class Gestionnaire:
        def __init__(self, settings: object, session: object) -> None:
            pass

        def set_model(self, modele: str) -> None:
            vus.append(("modele", modele))

    def client(reponse):
        class Client:
            def __init__(self, settings: object, session: object) -> None:
                pass

            async def call_llm(self, system_msg: str, prompt: str, timeout: int = 30):
                vus.append(("prompt", prompt))
                return reponse(prompt)

        return Client

    monkeypatch.setattr(cto, "ModelManager", Gestionnaire)
    monkeypatch.setattr(cto, "LLMClient", client(lambda prompt: {"echo": prompt.rsplit('"', 2)[1]}))
    asyncio.run(llm.probe("gemma-4-31b-ITG"))
    assert vus[0] == ("modele", "gemma-4-31b-ITG") and '{"echo": "' in vus[1][1] and "JSON" in vus[1][1]
    for sans_mot in (None, {"echo": "autre"}):
        monkeypatch.setattr(cto, "LLMClient", client(lambda prompt, r=sans_mot: r))
        with pytest.raises(llm.NoEcho):
            asyncio.run(llm.probe("gemma-4-31b-ITG"))
    assert passerelle._reason(llm.NoEcho("x")) == passerelle.ERROR


@pytest.mark.exigence("EX-287")
def test_pas_un_incident_sur_un_modele_tient_tant_qu_il_reste_en_panne(tmp_path: Path):
    from ia_project_hub import access, incidents_suivi

    utilises = {"m": ["tprm"]}
    tech = access.User(login="TECH", name="Morgan Petit", role=access.TECH_ADMIN)
    with base(tmp_path) as db:
        p = Passerelle(["m"], {"m": PermissionError("HTTP 403 Forbidden")})
        for minutes in (0, 5):
            lu = lire(db, utilises, p, ICI + timedelta(minutes=minutes))
            passerelle.incidents_of(db, lu, utilises, ICI + timedelta(minutes=minutes))
        ouvert = db.scalars(select(Incident)).one()
        incidents_suivi.not_an_incident(db, ouvert.id, "fausse_alerte", "Modèle de test", tech, ICI + timedelta(minutes=6))
        for minutes in (10, 15):
            lu = lire(db, utilises, p, ICI + timedelta(minutes=minutes))
            passerelle.incidents_of(db, lu, utilises, ICI + timedelta(minutes=minutes))
        seul = db.scalars(select(Incident)).one()
        assert (seul.state, seul.seen_at) == ("pas_un_incident", ICI + timedelta(minutes=15))
