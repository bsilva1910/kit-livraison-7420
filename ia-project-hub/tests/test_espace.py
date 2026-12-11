"""Ce que le hub apporte à chaque écran (portes 14, 16, 17 et 21 du calendrier de l'avent) : l'aide, les préférences, les
nouveautés et l'usage, par la seule adresse que les applications interrogent au jeton."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared import usage
from bnp_shared.monitoring import Remote
from ia_project_hub import espace, jobs, langue
from ia_project_hub.access import AdminError
from ia_project_hub.models import HelpRequest, Incident, NewsSeen, Preference
from ia_project_hub.pages import Site
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

JETON = "j" * 32
ENTETES = {"X-Monitoring-Token": JETON}
KIT = {"X-Requested-With": "bnp-ui"}
TPRM = {"app": "tprm_platform", "env": "prod", "version": "0.51.0", "login": "A12345", "name": "Jean Dupont"}
MOT = "<b>Le total</b> ne tombe pas juste"
AIDE = {"action": "help", "kind": "question", "word": MOT, "screen": "Contrats", "path": "/contrats?fournisseur=ACME"}
PROBLEME = {**AIDE, "kind": "problem"}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), monitoring_token=JETON)


def navigateur(settings: Settings, jour: int, qui: str = "", lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: date(2026, 12, jour)))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    if qui:
        assert client.post("/view-as", data={"login": qui, "csrf": jeton(client)}, follow_redirects=False).status_code == 303
    return client


def jeton(client: TestClient) -> str:
    found = re.search(r'name="csrf" value="([0-9a-f]+)"', client.get("/projets/tprm.html").text)
    assert found
    return found.group(1)


def dire(client: TestClient, corps: object):
    return client.post("/health/espace", content=json.dumps(corps), headers=ENTETES)


def ouvrir(client: TestClient, **plus: str) -> Dict[str, Any]:
    reponse = dire(client, {"action": "open", **TPRM, **plus})
    assert reponse.status_code == 200
    return reponse.json()


def lignes(settings: Settings, modele: Any) -> List[Any]:
    with Session(create_engine(settings.database_url)) as db:
        return list(db.scalars(select(modele)))


@pytest.mark.exigence("EX-240")
def test_chaque_part_attend_son_jour_et_le_tech_admin_l_essaie_avant(settings: Settings):
    vus = {jour: set(ouvrir(navigateur(settings, jour))) for jour in (13, 14, 16)}
    assert vus == {13: {"version"}, 14: {"version", "help"}, 16: {"version", "help", "preferences"}}
    avant = ouvrir(navigateur(settings, 9), login=TECH)
    assert {"help", "preferences", "news"} <= set(avant)
    assert avant["help"]["preview"] == {
        "fr": "Aperçu : visible de tous le 14 décembre 2026",
        "en": "Preview: for everybody on 14 December 2026",
    }
    assert "preview" not in ouvrir(navigateur(settings, 17))["help"]


@pytest.mark.exigence("EX-240")
def test_au_jeton_seulement_et_jamais_en_ligne(settings: Settings, monkeypatch):
    client = navigateur(settings, 20)
    assert client.post("/health/espace", json={"action": "open", **TPRM}).status_code == 403
    mauvais: List[Any] = [
        [],
        {"action": "open"},
        {**TPRM, "action": 3},
        {**TPRM, "action": "rien"},
        {**TPRM, "action": "open", "app": "../x"},
    ]
    mauvais += [{**TPRM, "action": "open", "login": ""}, {**TPRM, "action": "open", "version": "0 1"}, "x"]
    for corps in mauvais:
        assert dire(client, corps).status_code == 400, corps
    assert client.post("/health/espace", content=b"non", headers=ENTETES).status_code == 400
    assert 'name="bnp-ui-hub" content="/hub"' in client.get("/index.html").text
    monkeypatch.setattr(Settings, "online_links", property(lambda self: {"tprm-platform": "https://demo.example/"}))
    ligne = navigateur(settings, 23)
    assert dire(ligne, {"action": "open", **TPRM}).status_code == 403
    assert ligne.get("/hub").status_code == ligne.post("/hub", headers=KIT).status_code == 404
    assert ligne.get("/portal/usage").status_code == 404 and ligne.get("/aide").status_code == 403
    assert "bnp-ui-hub" not in ligne.get("/index.html").text


@pytest.mark.exigence("EX-241")
def test_une_demande_d_aide_est_lue_par_le_po_et_le_tech_admin(settings: Settings, caplog):
    client = navigateur(settings, 14, "PO-TPRM")
    with caplog.at_level(logging.INFO):
        assert dire(client, {**TPRM, **AIDE}).json() == {"ok": True}
    assert "total" not in caplog.text and "A12345" not in caplog.text
    [d] = lignes(settings, HelpRequest)
    assert (d.project, d.kind, d.path, d.version, d.env, d.name) == ("tprm", "question", "/contrats", "0.51.0", "prod", "Jean Dupont")
    page = client.get("/aide").text
    assert "&lt;b&gt;Le total" in page and "Jean Dupont" in page and "Question au PO" in page and 'href="/aide"' in page
    assert client.post("/aide/%d" % d.id, data={"csrf": "faux"}).status_code == 403
    for attendu in ("Rouvrir", "Marquer traitée"):
        page = client.post("/aide/%d" % d.id, data={"csrf": jeton(client)}).text
        assert attendu in page
    ops = navigateur(settings, 14, "PO-OPS")  # un autre PO : ni la demande, ni le droit d'y toucher
    assert "Jean Dupont" not in ops.get("/aide").text
    assert ops.post("/aide/%d" % d.id, data={"csrf": jeton(ops)}).status_code == 404
    lecteur = navigateur(settings, 14, "READER")
    assert lecteur.get("/aide").status_code == 403 and 'href="/aide"' not in lecteur.get("/index.html").text
    assert "Jean Dupont" in navigateur(settings, 14, lang="en").get("/aide").text


@pytest.mark.exigence("EX-241")
def test_une_demande_refusee_dit_pourquoi_et_un_essai_reste_au_tech_admin(settings: Settings):
    client = navigateur(settings, 14)
    for plus, motif in (
        ({"word": "  "}, "Write your message."),
        ({"word": "x" * 1001}, "Your message must fit in 1000 characters."),
        ({"kind": "autre"}, "This request could not be read."),
        ({"app": "inconnue"}, "This request could not be read."),
    ):
        refus = dire(client, {**TPRM, **AIDE, **plus})
        assert refus.status_code == 400 and refus.json() == {"detail": motif}
    for _ in range(espace.A_DAY):
        assert dire(client, {**TPRM, **AIDE}).status_code == 200
    assert "20 requests today" in dire(client, {**TPRM, **AIDE}).json()["detail"]
    assert dire(navigateur(settings, 13), {**TPRM, **AIDE}).json() == {"detail": "This is not open yet."}
    tech = navigateur(settings, 13)
    assert dire(tech, {**TPRM, **AIDE, "login": TECH, "word": "Mon essai"}).status_code == 200
    assert "Mon essai" in tech.get("/aide").text and navigateur(settings, 13, "PO-TPRM").get("/aide").status_code == 403
    assert "Mon essai" not in navigateur(settings, 14, "PO-TPRM").get("/aide").text


@pytest.mark.exigence("EX-242")
def test_le_theme_et_la_langue_se_choisissent_une_fois(settings: Settings):
    client = navigateur(settings, 16)
    assert ouvrir(client)["preferences"] == {"theme": "", "language": ""}
    assert dire(client, {**TPRM, "action": "preferences", "theme": "dark", "language": ""}).status_code == 200
    assert dire(client, {**TPRM, "action": "preferences", "theme": "", "language": "fr"}).status_code == 200
    assert ouvrir(client, app="govco", login="a12345")["preferences"] == {"theme": "dark", "language": "fr"}
    assert ouvrir(client, login="B12345")["preferences"] == {"theme": "", "language": ""}  # à personne d'autre
    for faux in ({"theme": "rose"}, {"language": "xx"}, {}):
        assert dire(client, {**TPRM, "action": "preferences", **faux}).status_code == 400
    assert dire(navigateur(settings, 15), {**TPRM, "action": "preferences", "theme": "dark"}).status_code == 400


@pytest.mark.exigence("EX-242")
def test_dans_le_hub_la_langue_suit_la_personne_d_un_navigateur_a_l_autre(settings: Settings):
    client = navigateur(settings, 16, "READER")
    client.post("/langue", data={"langue": "fr", "retour": "/index.html"})
    assert [(p.login, p.language) for p in lignes(settings, Preference)] == [("READER", "fr")]
    assert client.post("/hub", json={"action": "preferences", "theme": "seasonal"}, headers=KIT).json() == {"ok": True}
    autre = navigateur(settings, 16, "READER", "en")
    assert autre.get("/hub").json()["preferences"] == {"theme": "seasonal", "language": "fr"}
    assert '<html lang="fr"' in autre.get("/index.html").text
    navigateur(settings, 15, "READER").post("/langue", data={"langue": "en", "retour": "/index.html"})
    assert lignes(settings, Preference)[0].language == "fr"  # avant le 16, rien n'est gardé


@pytest.mark.exigence("EX-243")
def test_les_nouveautes_une_fois_par_personne_et_par_version(settings: Settings):
    client = navigateur(settings, 17)
    vues = ouvrir(client)["news"]
    assert vues["version"] == "0.51.0" and 1 <= len(vues["lines"]) <= 3 and vues["url"].endswith("/projets/tprm-livraisons.html")
    textes = json.loads((Path(__file__).parents[1] / "site" / "exigences.json").read_text(encoding="utf-8"))["tprm"]
    debuts = [espace.short(x["veux"]) for x in textes]
    assert all(x["fr"] in debuts and x["en"] for x in vues["lines"])  # tirées des exigences livrées, rien d'inventé
    assert "news" in ouvrir(client)  # tant que la fenêtre ne s'est pas ouverte
    assert dire(client, {**TPRM, "action": "news-seen", "seen": "0.50.0"}).status_code == 400
    assert dire(client, {**TPRM, "action": "news-seen", "seen": "0.51.0"}).status_code == 200
    assert "news" not in ouvrir(client) and "news" in ouvrir(client, login="B12345")
    suite = ouvrir(client, version="0.90.0")["news"]  # tout ce qui est arrivé depuis la 0.51.0
    assert suite["version"] == "0.90.0" and suite["more"] > 0
    assert "news" not in ouvrir(client, version="0.30.0") and "news" not in ouvrir(client, version="dev")
    assert [(x.login, x.delivery) for x in lignes(settings, NewsSeen)] == [("A12345", 51)]


@pytest.mark.exigence("EX-243")
def test_une_version_sans_nouveaute_devient_le_point_de_depart_et_un_apercu_ne_garde_rien(settings: Settings, monkeypatch):
    monkeypatch.setattr(espace, "news_of", lambda *a: ([], 0, 60))
    client = navigateur(settings, 17)
    assert "news" not in ouvrir(client) and [x.delivery for x in lignes(settings, NewsSeen)] == [51]
    assert "news" not in ouvrir(client, login="B1", version="0.61.0")  # le hub ne connaît pas encore cette livraison
    assert len(lignes(settings, NewsSeen)) == 1
    avant = navigateur(settings, 16)
    ouvrir(avant, login=TECH)
    assert dire(avant, {**TPRM, "login": TECH, "action": "news-seen", "seen": "0.51.0"}).status_code == 200
    assert len(lignes(settings, NewsSeen)) == 1


@pytest.mark.exigence("EX-243")
def test_une_surprise_du_calendrier_n_est_pas_dite_avant_sa_porte(tmp_path: Path, monkeypatch):
    def exigence(numero: str, veux: str, **plus: object) -> Dict[str, object]:
        return {"numero": numero, "veux": veux, "type": "fonctionnelle", "etat": "a-valider", "livraisons": [[5, "2026-12-01"]], **plus}

    trouvees = [
        exigence("EX-001", "à partir du 21 décembre, voir l'usage"),
        exigence("EX-002", "ouvrir **la fiche**"),
        exigence("EX-003", "x", type="technique"),
        exigence("EX-004", "y", etat="annulee"),
    ]
    monkeypatch.setattr(espace.modifications, "surveyed", lambda folder: {"tprm": trouvees})
    site = Site(tmp_path, {"tprm": "TPRM"})
    assert espace.news_of(site, "tprm", 4, 5, date(2026, 12, 20)) == ([{"fr": "Ouvrir la fiche", "en": "Ouvrir la fiche"}], 0, 5)
    assert len(espace.news_of(site, "tprm", 4, 5, date(2026, 12, 21))[0]) == 2
    long = "lire la liste des contrats, " + "avec un très long détail " * 10
    assert espace.short(long) == "Lire la liste des contrats…" or espace.short(long).endswith("…")
    assert espace.short("a" * 300).endswith("…") and len(espace.short(long)) <= espace.LINE_MAX + 1


@pytest.mark.exigence("EX-244")
def test_l_usage_est_compte_des_la_livraison_et_montre_le_21(settings: Settings):
    client = navigateur(settings, 20, "READER")
    assert client.get("/hub").status_code == 200
    compte = usage.report(settings)
    assert compte is not None and compte["users"] == 1
    assert client.get("/portal/usage").status_code == 404 and "/portal/usage" not in client.get("/portal").text
    tech = navigateur(settings, 20)
    assert "Aperçu : visible de tous le 21 décembre 2026" in tech.get("/portal/usage").text
    assert tech.get("/health/details", headers=ENTETES).json()["usage"]["users"] == 1
    tech.post(
        "/reglages/hub",
        data={"csrf": jeton(tech), "prod:ia-project-hub": "https://hub.example/", "actifs": "1", "actif:prod:ia-project-hub": "on"},
    )
    ouvert = navigateur(settings, 21, "READER")
    ouvert.app.state.read_healths()  # type: ignore[attr-defined]
    page = ouvert.get("/portal/usage").text
    assert 'aria-current="page">Usage' in page and "Personnes sur 30 jours" in page and "usage-barres" in page
    assert "READER" not in re.sub(r"<header.*?</header>", "", page, flags=re.S)  # des nombres, jamais qui


@pytest.mark.exigence("EX-244")
def test_l_usage_d_une_autre_application_vient_de_ses_details(settings: Settings, monkeypatch):
    tech = navigateur(settings, 21)
    lien = {"csrf": jeton(tech), "prod:tprm-platform": "https://tprm.example/", "actifs": "1", "actif:prod:tprm-platform": "on"}
    tech.post("/reglages/tprm", data=lien)
    jours = [{"day": "<b>", "users": 1}, "x", {"day": "2026-02-30", "users": 1}, {"day": "2026-12-21", "users": 23}]
    dit = {"days": 30, "users": 77, "returning": 41, "daily": jours}  # ce qui n'est pas un jour est laissé de côté

    def lu(nom: str, url: str, *a: object, **k: object) -> Remote:
        return Remote(nom, url, "ok", {"status": "ok", "usage": dit}, "")

    app = create_app(settings, advent_day=lambda: date(2026, 12, 21), monitor=lu)
    app.state.read_healths()
    client = TestClient(app)
    page = client.get("/portal/usage").text
    assert all('<td class="num">%d</td>' % n in page for n in (23, 77, 41))
    avant_prod = Settings.is_production
    monkeypatch.setattr(Settings, "is_production", property(lambda self: True))  # le hub de prod lit la prod (07/12/2026)
    en_prod = TestClient(create_app(settings, advent_day=lambda: date(2026, 12, 21), monitor=lu))
    assert ">77<" in en_prod.get("/projets/tprm.html").text  # le Résumé
    monkeypatch.setattr(Settings, "is_production", avant_prod)
    avant = create_app(settings, advent_day=lambda: date(2026, 12, 20), monitor=lu)
    lecteur = TestClient(avant)
    lecteur.post("/view-as", data={"login": "READER", "csrf": jeton(lecteur)})
    assert ">77<" not in lecteur.get("/projets/tprm.html").text


@pytest.mark.exigence("EX-244")
def test_ce_que_dit_une_application_est_lu_sans_confiance():
    jours = [{"day": "2026-12-%02d" % n, "users": n} for n in range(1, 31)]
    lu = espace.figures({"days": 30, "users": 12, "returning": 4, "daily": jours})
    assert lu is not None and (lu["today"], lu["users"], len(lu["bars"])) == (30, 12, 14) and lu["bars"][-1] == ("2026-12-30", 30, 100)
    vide = espace.figures({"daily": []})
    assert vide is not None and vide["today"] == 0 and vide["bars"] == []
    assert all(espace.figures(x) is None for x in (None, "x", {}, {"daily": [1]}, {"daily": [{"day": "x"}]}))


@pytest.mark.exigence("EX-245")
def test_la_tete_va_dans_le_hub_le_9_et_partout_le_16(settings: Settings):
    site = SimpleNamespace(majors={}, project_of=lambda depot: None)

    def tete(app: str, jour: int, svg: str = "<svg></svg>") -> Any:
        qui = {"app": app, "version": "1", "login": "A12345"}
        with Session(create_engine(settings.database_url)) as db:
            return espace.told(
                db,
                site,
                "",
                qui,
                [TECH],
                date(2026, 12, jour),
                datetime(2026, 12, jour),
                lambda b, qui: svg,  # type: ignore[arg-type]
            ).get("avatar")

    assert (tete(espace.HUB, 9), tete(espace.HUB, 16), tete("govco", 15), tete("govco", 16)) == (None, None, None, "<svg></svg>")
    assert tete("govco", 16, "<img>") is None and tete("govco", 16, "<svg>" + "x" * espace.HEAD_MAX) is None
    assert espace.no_head(None, "A12345") == ""  # type: ignore[arg-type]


@pytest.mark.exigence("EX-240")
def test_depuis_le_hub_lui_meme(settings: Settings, monkeypatch):
    client = navigateur(settings, 17, "READER")
    assert client.post("/hub", json=AIDE).status_code == 403  # sans l'en-tête du kit
    assert client.post("/hub", content=b"[]", headers=KIT).status_code == 400
    assert client.post("/hub", json={**AIDE, "word": " "}, headers=KIT).json() == {"detail": "Écrivez votre message."}
    assert client.post("/hub", json=AIDE, headers=KIT).json() == {"ok": True}
    [d] = lignes(settings, HelpRequest)
    assert (d.project, d.login, d.env) == ("hub", "READER", "dev")
    sso = replace(settings, auth_mode="sso", sso_issuer_url="https://sso.example", sso_client_id="x", sso_client_secret="y" * 32)
    personne = TestClient(create_app(sso, advent_day=lambda: date(2026, 12, 17)))
    assert personne.get("/hub").json() == {} and personne.post("/hub", json=AIDE, headers=KIT).status_code == 403
    with pytest.raises(AdminError):
        espace.settle(Session(create_engine(settings.database_url)), 999, ["tprm"], "X", datetime.now())


@pytest.mark.exigence("EX-289")
def test_un_probleme_signale_devient_un_incident(settings: Settings, caplog):
    client = navigateur(settings, 14, "PO-TPRM")
    with caplog.at_level(logging.INFO):
        assert dire(client, {**TPRM, **PROBLEME}).json() == {"ok": True}
    assert "total" not in caplog.text and "A12345" not in caplog.text
    assert lignes(settings, HelpRequest) == []
    [i] = lignes(settings, Incident)
    assert (i.origin, i.state, i.category, i.priority, i.project, i.env, i.key) == (
        "utilisateur",
        "nouveau",
        "a_classer",
        3,
        "tprm",
        "prod",
        "tprm:prod",
    )
    assert (i.path, i.version, i.opened_by, i.opened_by_name, i.title) == (
        "/contrats",
        "0.51.0",
        "A12345",
        "Jean Dupont",
        "<b>Le total</b> ne tombe pas juste",
    )
    assert MOT in i.detail and "Contrats" in i.detail


@pytest.mark.exigence("EX-289")
def test_un_probleme_en_essai_reste_une_demande_d_aide(settings: Settings):
    tech = navigateur(settings, 13)
    assert dire(tech, {**TPRM, **PROBLEME, "login": TECH}).status_code == 200
    assert lignes(settings, Incident) == [] and len(lignes(settings, HelpRequest)) == 1


@pytest.mark.exigence("EX-289")
def test_la_limite_du_jour_compte_les_incidents(settings: Settings):
    client = navigateur(settings, 14)
    for n in range(espace.A_DAY):
        assert dire(client, {**TPRM, **(PROBLEME if n % 2 else AIDE)}).status_code == 200
    assert "20 requests today" in dire(client, {**TPRM, **PROBLEME}).json()["detail"]


@pytest.mark.exigence("EX-289")
def test_un_probleme_signale_sur_le_hub_n_est_que_du_tech_admin(settings: Settings):
    client = navigateur(settings, 14, "PO-TPRM")
    assert dire(client, {**TPRM, "app": "ia_project_hub", **PROBLEME}).json() == {"ok": True}
    [i] = lignes(settings, Incident)
    assert (i.key, i.project) == ("hub:prod", "")
