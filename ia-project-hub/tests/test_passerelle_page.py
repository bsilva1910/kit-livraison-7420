"""La page Modèles IA (07/12/2026, Bruno : « la page sert à voir ce qui est disponible et à choisir un modèle selon le cas
d'usage ») : ouverte à toute personne connectée, jamais en ligne ; seul le tech admin remplit la fiche d'un modèle (type,
cas d'usage, contexte, note, commentaire). Rien de technique : ni texte d'erreur, ni adresse, ni motif de la passerelle."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared import queries
from bnp_shared.auth import session_value
from ia_project_hub import access, jobs, langue, passerelle
from ia_project_hub.access import AdminError
from ia_project_hub.models import LlmEvent, LlmModel, LlmSample
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

ICI = datetime.now().replace(microsecond=0)


class Passerelle:
    async def lister(self) -> list[str]:
        return ["gemma-4-31b-ITG", "llama"]

    async def sonder(self, modele: str) -> None:
        return None


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0  # PO-TPRM, PO-OPS, READER
    nommer_tech(url)
    base = Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))
    return replace(base, llm_enabled=True)


def semer(settings: Settings) -> None:
    """Trois modèles et un retiré ; des lectures de gemma (dont une ratée, au motif jamais montré) et de /models."""
    with Session(create_engine(settings.database_url)) as db:
        for nom, depuis, parti in (
            ("gemma-4-31b-ITG", ICI - timedelta(days=50), None),
            ("bge-m3", ICI - timedelta(days=20), None),
            ("mistral-ocr", ICI - timedelta(days=5), None),
            ("d3-ITG", ICI - timedelta(days=60), ICI - timedelta(days=3)),
        ):
            db.add(LlmModel(name=nom, first_seen=depuis, last_seen=ICI, gone_at=parti, uses="[]"))
        for minutes, ms in ((10, 1000), (20, 1400), (30, 1600)):
            db.add(LlmSample(taken_at=ICI - timedelta(minutes=minutes), model="gemma-4-31b-ITG", ok=True, ms=ms, reason=""))
            db.add(LlmSample(taken_at=ICI - timedelta(minutes=minutes), model=passerelle.LIST, ok=True, ms=230, reason=""))
        db.add(LlmSample(taken_at=ICI - timedelta(minutes=40), model="gemma-4-31b-ITG", ok=False, ms=None, reason="refus"))
        db.add(LlmSample(taken_at=ICI - timedelta(days=2), model="gemma-4-31b-ITG", ok=True, ms=9000, reason=""))  # hors des 24 h
        db.add(LlmEvent(model="d3-ITG", what="retire", at=ICI - timedelta(days=3)))
        db.add(LlmEvent(model="mistral-ocr", what="arrive", at=ICI - timedelta(days=5)))
        db.commit()


def navigateur(settings: Settings, login: str = "", gateway: bool = True) -> TestClient:
    app = create_app(
        settings, gateway=(Passerelle().lister, Passerelle().sonder) if gateway else None, advent_day=lambda: date(2026, 12, 7)
    )
    client = TestClient(app)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    if login:
        client.cookies.set(settings.session_cookie, session_value(settings, login), domain="testserver.local")
    return client


def jeton(page: str) -> str:
    return re.search(r'name="csrf" value="(\w+)"', page).group(1)


def ligne(page: str, nom: str) -> str:
    return page.split('data-modele="%s"' % nom, 1)[1].split("</tr>", 1)[0]


def fiche(**champs: object) -> dict:
    return {
        "kind": "conversation",
        "uses": ["conversation", "resume"],
        "context": "128000",
        "score": "72",
        "note": "Bon en français",
        **champs,
    }


@pytest.mark.exigence("EX-275")
def test_la_page_est_ouverte_a_un_lecteur(settings: Settings):
    semer(settings)
    client = navigateur(settings, "READER")
    reponse = client.get("/passerelle")
    assert reponse.status_code == 200
    page = reponse.text
    assert "<h1" in page and "Modèles IA" in page
    for nom in ("gemma-4-31b-ITG", "bge-m3", "mistral-ocr"):
        assert 'data-modele="%s"' % nom in page
    assert 'data-modele="d3-ITG"' not in page and "d3-ITG" in page.split("data-retires", 1)[1]  # retiré, à part
    assert "data-datagrid" in page and "data-usage-filtre" in page
    assert "/passerelle/" not in page and "data-dialog-open" not in page  # rien à modifier pour un lecteur
    for cause in ("refus", "erreur", "absent"):
        assert cause not in page.split("<main", 1)[1]  # jamais le motif d'une lecture


@pytest.mark.exigence("EX-275")
def test_le_filtre_des_cas_d_usage_est_une_seule_liste_dans_la_barre_du_tableau(settings: Settings):
    """Bruno, 07/12/2026 : « des cases avec tous les types de modèles, c'est pas ouf » : une liste du kit, en CSS seul, des
    seuls cas d'usage qu'un modèle présent porte."""
    semer(settings)
    with Session(create_engine(settings.database_url)) as db:
        db.get(LlmModel, "gemma-4-31b-ITG").uses = json.dumps(["code"])  # type: ignore[union-attr]
        db.commit()
    page = navigateur(settings, "READER").get("/passerelle").text
    barre = page.split('class="table-bar"', 1)[1].split('class="table-scroll"', 1)[0]
    liste = barre.split("data-usage-filtre", 1)[1].split("</select>", 1)[0]
    assert 'type="radio"' not in page.split("<main", 1)[1]
    valeurs = re.findall(r'<option value="([^"]*)"', liste)
    assert valeurs[0] == "" and "code" in valeurs  # d'abord le nom de la colonne, comme les listes du kit
    portes = set(" ".join(re.findall(r'data-usages="([^"]*)"', page)).split())
    assert set(valeurs[1:]) == portes  # jamais un choix qui viderait le tableau
    feuille = (Path(__file__).resolve().parents[1] / "site" / "assets" / "hub.css").read_text(encoding="utf-8")
    for usage in passerelle.USES:
        assert 'option[value="%s"]:checked) tr[data-modele]:not([data-usages~="%s"])' % (usage, usage) in feuille, usage


@pytest.mark.exigence("EX-275")
def test_seul_le_tech_admin_modifie_une_fiche(settings: Settings):
    semer(settings)
    po = navigateur(settings, "PO-TPRM")
    page = po.get("/passerelle").text
    assert 'data-dialog-open="fiche-' not in page
    assert po.post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": jeton(page)}).status_code == 403
    tech = navigateur(settings, TECH)
    page = tech.get("/passerelle").text
    assert 'data-dialog-open="fiche-' in page
    tech.post("/role", data={"csrf": jeton(page), "role": "po", "retour": "/passerelle"})
    page = tech.get("/passerelle").text
    assert 'data-dialog-open="fiche-' not in page  # en PO, le tech admin ne modifie pas les fiches
    assert tech.post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": jeton(page)}).status_code == 403
    assert navigateur(settings, TECH).post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": "faux"}).status_code == 403


@pytest.mark.exigence("EX-275")
def test_fiche_enregistree_et_relue(settings: Settings):
    semer(settings)
    client = navigateur(settings, TECH)
    page = client.get("/passerelle").text
    reponse = client.post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": jeton(page)}, follow_redirects=False)
    assert reponse.status_code == 303 and reponse.headers["location"] == "/passerelle?etat=ok"
    page = client.get("/passerelle?etat=ok").text
    assert "Fiche enregistrée." in page
    gemma = ligne(page, "gemma-4-31b-ITG")
    assert "Conversation" in gemma and "Résumé" in gemma and "128 k" in gemma and "72" in gemma
    assert 'data-usages="conversation resume"' in page
    assert "Bon en français" in page
    with Session(create_engine(settings.database_url)) as db:
        row = db.get(LlmModel, "gemma-4-31b-ITG")
        assert (row.kind, json.loads(row.uses), row.context, row.score) == ("conversation", ["conversation", "resume"], 128000, 72.0)
        assert row.changed_by == "Morgan Petit" and row.changed_at is not None
    assert client.post("/passerelle/inconnu", data={**fiche(), "csrf": jeton(page)}).status_code == 404
    espace = client.post("/passerelle/d3%20ITG", data={**fiche(), "csrf": jeton(page)})
    assert espace.status_code == 404
    vide = client.post(
        "/passerelle/bge-m3", data={"csrf": jeton(page), "kind": "", "context": "", "score": "", "note": ""}, follow_redirects=False
    )
    assert vide.status_code == 303  # une fiche vidée : tout redevient « non renseigné »
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Card saved." in client.get("/passerelle?etat=ok").text


@pytest.mark.exigence("EX-275")
def test_fiche_refusee_pour_un_cas_d_usage_inconnu(settings: Settings):
    semer(settings)
    client = navigateur(settings, TECH)
    page = client.get("/passerelle").text
    reponse = client.post("/passerelle/gemma-4-31b-ITG", data={**fiche(uses=["magie"]), "csrf": jeton(page)})
    assert reponse.status_code == 200 and "Cas d&#39;usage inconnu : magie" in reponse.text
    assert "data-open-on-load" in reponse.text  # la fenêtre rouverte avec ce qui a été saisi
    with Session(create_engine(settings.database_url)) as db:
        assert db.get(LlmModel, "gemma-4-31b-ITG").kind == ""  # rien d'enregistré
        tech = access.User(TECH, "Morgan Petit", access.TECH_ADMIN)
        for champs, motif in (
            ({"kind": "voiture"}, "Type inconnu"),
            ({"context": "-3"}, "Le contexte"),
            ({"context": "beaucoup"}, "Le contexte"),
            ({"context": "²"}, "Le contexte"),  # un chiffre pour isdigit, pas un nombre
            ({"score": "101"}, "La note"),
            ({"score": "x"}, "La note"),
        ):
            with pytest.raises(AdminError, match=motif):
                passerelle.save_card(db, "gemma-4-31b-ITG", fiche(**champs), tech, ICI)
        with pytest.raises(AdminError, match="Modèle inconnu"):
            passerelle.save_card(db, "nulle-part", fiche(), tech, ICI)


@pytest.mark.exigence("EX-275")
def test_taille_affichee_et_non_renseigne(settings: Settings):
    semer(settings)
    page = navigateur(settings, "READER").get("/passerelle").text
    gemma = ligne(page, "gemma-4-31b-ITG")
    assert "31 B" in gemma and "non renseigné" in gemma  # la taille lue dans le nom ; ni type, ni contexte, ni note
    assert "non renseigné" in ligne(page, "bge-m3")


@pytest.mark.exigence("EX-275")
def test_le_tableau_tient_dans_sa_carte_et_une_valeur_vide_est_un_tiret(settings: Settings):
    """Onze colonnes : « non renseigné » répété sortait le bouton Modifier de l'écran à 1024 px."""
    semer(settings)
    page = navigateur(settings, "READER").get("/passerelle").text
    assert re.search(r'<table class="table [^"]*table-fit[^"]*"', page)
    lignes = page.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    vu = re.sub(r'<span class="sr-only">non renseigné</span>|title="non renseigné"', "", lignes)
    assert "sr-only" in lignes and "non renseigné" not in vu  # un tiret à l'écran, les mots pour le lecteur d'écran


@pytest.mark.exigence("EX-275")
def test_latence_mediane_non_appele_et_non_lu(settings: Settings, monkeypatch):
    semer(settings)
    monkeypatch.setenv("LLM_CIB_MODEL", "gemma-4-31b-ITG")  # le modèle du hub : utilisé, donc sa courbe
    client = navigateur(settings, "READER")
    client.app.state.read_healths()  # type: ignore[attr-defined]
    page = client.get("/passerelle").text
    assert "1,4 s" in ligne(page, "gemma-4-31b-ITG")  # médiane des lectures réussies des 24 h
    assert "non appelé" in ligne(page, "bge-m3") and "non appelé" in ligne(page, "mistral-ocr")
    assert "230 ms" in page.split("data-tuiles", 1)[1].split("</section>", 1)[0]
    assert "data-courbe" in page
    eteint = navigateur(replace(settings, llm_enabled=False), "READER", gateway=False).get("/passerelle").text
    assert "non lu" in ligne(eteint, "gemma-4-31b-ITG") and "La passerelle IA n&#39;est pas lue" in eteint


@pytest.mark.exigence("EX-275")
def test_utilise_par_le_nom_des_applications_et_trois_requetes(settings: Settings):
    semer(settings)
    with Session(create_engine(settings.database_url)) as db:
        with queries.counted() as compte:
            vu = passerelle.catalogue(db, {"gemma-4-31b-ITG": ["tprm", "hub"]}, ICI, names={"tprm": "TPRM", "hub": "IA Project Hub"})
        assert compte.total <= 3
        for i in range(30):
            db.add(LlmModel(name="m%d" % i, first_seen=ICI, last_seen=ICI, uses="[]"))
            db.add(LlmSample(taken_at=ICI - timedelta(minutes=i), model="m%d" % i, ok=True, ms=100, reason=""))
            db.add(LlmEvent(model="m%d" % i, what="arrive", at=ICI))
        db.commit()
        with queries.counted() as beaucoup:
            plein = passerelle.catalogue(db, {"gemma-4-31b-ITG": ["tprm"]}, ICI)
        assert beaucoup.total <= 3
        assert plein["tuiles"]["changements"] == 32 and len(plein["journal"]) == passerelle.JOURNAL  # au-delà des 30 montrés
    gemma = next(x for x in vu["lignes"] if x["nom"] == "gemma-4-31b-ITG")
    assert gemma["applis"] == ["IA Project Hub", "TPRM"] and gemma["latence"] == 1400
    assert vu["tuiles"]["disponibles"] == 3 and vu["tuiles"]["utilises"] == 1 and vu["tuiles"]["changements"] == 2
    assert [x["nom"] for x in vu["retires"]] == ["d3-ITG"] and len(vu["journal"]) == 2
    assert vu["courbes"] and vu["courbes"][0]["nom"] == "gemma-4-31b-ITG" and vu["courbes"][0]["jour"]["ligne"]


@pytest.mark.exigence("EX-275")
def test_page_absente_en_ligne(settings: Settings, monkeypatch):
    semer(settings)
    monkeypatch.setattr(Settings, "online_links", property(lambda self: {"tprm-platform": "https://demo.example/"}))
    client = navigateur(settings, "READER")
    assert client.get("/passerelle").status_code == 404
    assert 'href="/passerelle"' not in client.get("/index.html").text
    tech = navigateur(settings, TECH)
    assert tech.post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": "x"}).status_code in (403, 404)


@pytest.mark.exigence("EX-275")
def test_entree_de_menu_pour_une_personne_connectee(settings: Settings):
    semer(settings)
    client = navigateur(settings, "READER")
    accueil = client.get("/index.html").text
    assert '<a href="/passerelle">Modèles IA</a>' in accueil
    assert '<a href="/passerelle" aria-current="page">Modèles IA</a>' in client.get("/passerelle").text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert '<a href="/passerelle">AI models</a>' in client.get("/index.html").text
    sso = replace(settings, auth_mode="sso", sso_issuer_url="https://sso.example", sso_client_id="x", sso_client_secret="y" * 32)
    personne = TestClient(create_app(sso))
    reponse = personne.get("/passerelle", follow_redirects=False)
    assert reponse.status_code == 303 and reponse.headers["location"] == "/sso/login?then=%2Fpasserelle"


def test_les_modeles_sans_lignes_en_base(settings: Settings):
    with Session(create_engine(settings.database_url)) as db:
        vu = passerelle.catalogue(db, {}, ICI)
        assert vu["lignes"] == [] and vu["tuiles"]["disponibles"] == 0 and db.scalars(select(LlmModel)).all() == []


@pytest.mark.exigence("EX-275")
def test_une_fiche_s_enregistre_pendant_une_lecture_lente_de_la_passerelle(settings: Settings, monkeypatch):
    """La lecture de la passerelle attend une sonde qui ne finit qu'une fois la fiche enregistrée : ni la boucle de
    l'application ni la base ne sont tenues pendant les appels."""
    import asyncio

    import httpx

    semer(settings)
    monkeypatch.setenv("LLM_CIB_MODEL", "gemma-4-31b-ITG")  # le modèle du hub : celui que la lecture appelle
    posee = asyncio.Event()
    sondes: list[str] = []

    async def lister() -> list[str]:
        return ["gemma-4-31b-ITG", "bge-m3", "mistral-ocr"]

    async def sonder(modele: str) -> None:
        sondes.append(modele)
        await asyncio.wait_for(posee.wait(), 10)

    app = create_app(settings, gateway=(lister, sonder), advent_day=lambda: date(2026, 12, 7))
    client = TestClient(app)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    client.cookies.set(settings.session_cookie, session_value(settings, TECH), domain="testserver.local")
    page = client.get("/passerelle").text
    app.state.read_healths()

    async def scenario() -> tuple[int, object]:
        lecture = asyncio.create_task(app.state.read_gateway())
        while not sondes:
            await asyncio.sleep(0.01)
        transport = httpx.ASGITransport(app=app)
        cookies = {langue.COOKIE: "fr", settings.session_cookie: session_value(settings, TECH)}
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver.local", cookies=cookies) as ailleurs:
            reponse = await ailleurs.post("/passerelle/gemma-4-31b-ITG", data={**fiche(), "csrf": jeton(page)})
        posee.set()
        return reponse.status_code, await lecture

    statut, lu = asyncio.run(scenario())
    assert sondes == ["gemma-4-31b-ITG"] and statut == 303
    assert isinstance(lu, passerelle.Reading) and lu.down == {}
    with Session(create_engine(settings.database_url)) as db:
        assert db.get(LlmModel, "gemma-4-31b-ITG").kind == "conversation"  # type: ignore[union-attr]


# Les fiches pré-remplies d'après les sources publiques (Baptiste Cuchet, 07/12/2026) ----------------------------------


@pytest.mark.exigence("EX-284")
def test_la_reference_couvre_les_modeles_de_la_passerelle_et_ne_devine_rien():
    for nom in ("gemma-4-31b-ITG", "mistral-medium-3.5-ITG", "bge-m3-ITG", "qwen3.8-27b-ITG", "nemotron-3-super-120b-ITG"):
        assert passerelle.reference(nom), nom
    assert passerelle.reference("d3-ITG") is None and passerelle.reference("qwen-latest") is None  # non identifiés : vides
    assert passerelle.reference("GEMMA-4-31B") == passerelle.reference("gemma-4-31b-ITG")
    brut = json.loads(passerelle.REFERENCE_FILE.read_text(encoding="utf-8"))
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", brut["checked"])
    for entree in brut["models"]:
        assert set(entree["uses"] or []) <= set(passerelle.USES), entree["names"]
        assert set(entree["modalities"] or []) <= set(passerelle.MODALITIES), entree["names"]
        assert entree["kind"] in (None, *passerelle.KINDS), entree["names"]
        if entree["identified"]:
            assert entree["sources"] and entree["note_fr"] and entree["note_en"], entree["names"]
    assert passerelle.silent("qwen3-embedding-8b", "") and passerelle.silent("bge-reranker-large-ITG", "")
    assert not passerelle.silent("gemma-4-31b-ITG", "")


@pytest.mark.exigence("EX-284")
def test_une_fiche_vide_montre_la_proposition_et_la_fiche_saisie_passe_devant(settings: Settings):
    semer(settings)
    with Session(create_engine(settings.database_url)) as db:
        db.add(LlmModel(name="mistral-medium-3.5-ITG", first_seen=ICI, last_seen=ICI, uses="[]"))
        db.commit()
    tech = navigateur(settings, TECH)
    page = tech.get("/passerelle").text
    medium = ligne(page, "mistral-medium-3.5-ITG")
    assert 'class="propose"' in medium and "128 B" in medium and "256 k" in medium and "Vision" in medium
    assert "data-legende" in page and "Artificial Analysis" in page
    gemma = ligne(page, "gemma-4-31b-ITG")
    assert "31 B" in gemma and "30,7" not in gemma  # la taille du nom passe avant la référence
    assert 'placeholder="256000"' in page  # le formulaire propose sans rien écrire
    sauve = tech.post(
        "/passerelle/mistral-medium-3.5-ITG",
        data={
            "csrf": jeton(page),
            "kind": "conversation",
            "uses": ["code"],
            "context": "32000",
            "size": "100",
            "cutoff": "2025-06",
            "modalities": ["texte"],
            "score": "",
            "note": "",
        },
        follow_redirects=False,
    )
    assert sauve.status_code == 303
    with Session(create_engine(settings.database_url)) as db:
        row = db.get(LlmModel, "mistral-medium-3.5-ITG")
        assert (row.size, row.cutoff, json.loads(row.modalities), row.score) == (100.0, "2025-06", ["texte"], None)
    medium = ligne(tech.get("/passerelle").text, "mistral-medium-3.5-ITG")
    assert "100 B" in medium and "32 k" in medium and "2025-06" in medium and ">Code<" in medium
    assert "propose" in medium  # la note et le commentaire, laissés vides, restent proposés
    assert "128 B" not in medium and "256 k" not in medium


@pytest.mark.exigence("EX-284")
@pytest.mark.parametrize(
    "champ, valeur, motif",
    [
        ("size", "0", "taille"),
        ("size", "beaucoup", "taille"),
        ("cutoff", "2025-13", "AAAA-MM"),
        ("cutoff", "juin", "AAAA-MM"),
        ("modalities", ["odeur"], "Modalité inconnue"),
    ],
)
def test_fiche_refusee_pour_une_taille_un_cut_off_ou_une_modalite(settings: Settings, champ: str, valeur: object, motif: str):
    semer(settings)
    with Session(create_engine(settings.database_url)) as db:
        user = access.load_user(db, TECH, tech_admins=(TECH,))
        with pytest.raises(AdminError) as refus:
            passerelle.save_card(db, "bge-m3", fiche(**{champ: valeur}), user, ICI)
        assert motif.lower() in refus.value.args[0].lower()
