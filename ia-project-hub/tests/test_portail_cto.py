"""CTO Office Portal (Bruno, 30/11/2026) : la porte d'entrée des applications en production, ouverte à tous. Une
application y paraît quand le lien Prod de son projet est réglé et actif ; ses documents, ses publics et sa visite
guidée viennent de sa Documentation (site/portail.json, écrit par build.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from ia_project_hub import jobs, langue, vitrine
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

LISTE = {
    "hc": {"nom": "HC Monitoring", "publics": ["Central Finance", "Team Manager"]},
    "tprm": {"nom": "TPRM Platform", "publics": ["GOC"]},
    "govco": {"nom": "GovCo", "publics": ["Contributeurs", "GOC"]},
}
ORDRE = {"tprm": "TPRM", "govco": "GovCo", "hc": "HC Monitoring", "snow": "Snow Certif"}
DEPOTS = {"tprm": "tprm-platform", "govco": "govco", "hc": "hc-monitoring", "snow": "snow-certif"}


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings) -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return client


def regler(client: TestClient, projet: str, depot: str, prod: str, actif: bool = True) -> None:
    page = client.get("/projets/%s.html" % projet).text
    jeton = page.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    form = {"csrf": jeton, "prod:%s" % depot: prod, "actifs": "1"}
    if actif:
        form["actif:prod:%s" % depot] = "on"
    assert client.post("/reglages/%s" % projet, data=form, follow_redirects=False).status_code == 303


@pytest.mark.exigence("EX-169")
def test_seuls_les_projets_au_lien_prod_actif_sont_montres():
    adresses = {"hc-monitoring": {"prod": "https://hc.example"}, "govco": {"prod": ""}, "tprm-platform": {"dev": "http://x"}}
    montres = vitrine.shown(LISTE, ORDRE, DEPOTS.get, adresses)
    assert [a["cle"] for a in montres] == ["hc"] and montres[0]["url"] == "https://hc.example"
    en_ligne = vitrine.shown(LISTE, ORDRE, DEPOTS.get, adresses, online={"tprm-platform": "https://demo/tprm"})
    assert [a["cle"] for a in en_ligne] == ["tprm"]  # en ligne, la démo à la place
    assert vitrine.publics(vitrine.shown(LISTE, ORDRE, DEPOTS.get, {d: {"prod": "https://p"} for d in DEPOTS.values()})) == [
        "GOC",
        "Contributeurs",
        "Central Finance",
        "Team Manager",
    ]


@pytest.mark.exigence("EX-169")
def test_le_portail_montre_l_application_en_production_qui_s_ouvre_dans_un_nouvel_onglet(settings: Settings):
    client = navigateur(settings)
    vide = client.get("/portal")
    assert vide.status_code == 200 and "Aucune application en production pour l&#39;instant." in vide.text
    regler(client, "hc", "hc-monitoring", "https://hc.example/")
    page = client.get("/portal").text
    assert "<title>DEV - CTO Office Portal</title>" in page or "CTO Office Portal" in page
    assert 'href="https://hc.example/" target="_blank" rel="noopener"' in page
    assert "Ouvrir HC Monitoring" in page and "TPRM Platform" not in page.split("data-portail>", 1)[1]
    assert "data-portail-public" not in page  # plus de filtre « Je suis... » (01/12/2026)
    assert "hc-doc-presentation.html" not in page  # les documents sont sur la page de l'application
    assert 'data-dialog-open="visite-hc"' in page and "/documentation/hc/dashboard.jpg" in page  # sa visite guidée
    assert page.count('href="/portal/hc"') == 2  # son nom et le bouton Détails
    assert "/assets/apps/hc.svg" in page and client.get("/assets/apps/hc.svg").status_code == 200


@pytest.mark.exigence("EX-186")
def test_la_page_d_une_application_porte_ses_documents_et_sa_visite(settings: Settings):
    client = navigateur(settings)
    assert client.get("/portal/hc").status_code == 404  # pas en production
    regler(client, "hc", "hc-monitoring", "https://hc.example/")
    page = client.get("/portal/hc")
    assert page.status_code == 200 and "<h1>HC Monitoring</h1>" in page.text
    assert 'href="/projets/hc-doc-presentation.html" target="_blank"' in page.text  # ses documents
    assert "Guide utilisateur Central Finance" in page.text and 'href="https://hc.example/" target="_blank"' in page.text
    assert 'data-dialog-open="visite-hc"' in page.text and 'id="visite-hc"' in page.text
    assert 'href="/portal">Retour aux applications' in page.text
    assert client.get("/portal/inconnue").status_code == 404
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert "Back to the applications" in client.get("/portal/hc").text


@pytest.mark.exigence("EX-169")
def test_un_lien_prod_eteint_retire_l_application(settings: Settings):
    client = navigateur(settings)
    regler(client, "hc", "hc-monitoring", "https://hc.example/", actif=False)
    assert "Ouvrir HC Monitoring" not in client.get("/portal").text


@pytest.mark.exigence("EX-169")
def test_connecte_on_voit_son_acces_au_hub_et_l_anglais_suit_la_langue(settings: Settings):
    client = navigateur(settings)
    regler(client, "hub", "ia-project-hub", "https://hub.example/")
    page = client.get("/portal").text
    assert "Vous y avez accès en tant que Tech admin" in page
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    anglais = client.get("/portal").text
    assert "Our applications, one door." in anglais and "You have access as Tech admin" in anglais
    assert "Open IA Project Hub" in anglais


@pytest.mark.exigence("EX-170")
def test_les_acces_sont_gardes_cinq_minutes_et_une_panne_une_minute():
    from bnp_shared import acces

    maintenant = [0.0]
    demandes: list = []

    def lire(url: str, jeton: str, qui: acces.Who, delai: float):
        demandes.append(url)
        return acces.Access(True, ("goc",), ("GOC",)) if url == "https://a" else None

    lu = vitrine.Accesses(lire, clock=lambda: maintenant[0])
    qui, urls = acces.Who("A12345"), {"a": "https://a", "b": "https://b"}
    assert lu.of(urls, qui, "") == {"a": None, "b": None} and demandes == []  # sans jeton, rien n'est demandé
    assert lu.of(urls, acces.Who(), "m" * 32) == {"a": None, "b": None} and demandes == []  # personne : rien non plus
    assert lu.of(urls, qui, "m" * 32)["a"] == acces.Access(True, ("goc",), ("GOC",))
    maintenant[0] = 61.0
    lu.of(urls, qui, "m" * 32)
    assert sorted(demandes) == ["https://a", "https://b", "https://b"]  # la panne redemandée après une minute
    maintenant[0] = 301.0
    lu.of(urls, qui, "m" * 32)
    assert demandes.count("https://a") == 2  # la réponse, après cinq minutes


@pytest.mark.exigence("EX-169")
def test_tech_admin_dit_d_une_seule_facon() -> None:
    """Chaque application nomme son tech admin à sa façon : la carte le dit comme le hub, et seul (Bruno, 01/12/2026)."""
    from bnp_shared import acces

    assert vitrine.access_label(acces.Access(True, ("tech_admin",), ("Technical administrator",)), "Tech admin") == "Tech admin"
    assert vitrine.access_label(acces.Access(True, ("reader", "admin"), ("Reader", "Tech Admin")), "Tech admin") == "Tech admin"
    assert vitrine.access_label(acces.Access(True, ("goc", "goc2"), ("GOC", "GOC")), "Tech admin") == "GOC"


@pytest.mark.exigence("EX-189")
def test_les_fenetres_de_la_visite_guidee_ont_toutes_la_meme_taille():
    feuille = (Path(__file__).resolve().parents[1] / "site" / "assets" / "hub.css").read_text(encoding="utf-8")
    fenetre = feuille.split("dialog.portail-visite[open] {", 1)[1].split("}", 1)[0]
    assert "height: min(" in fenetre  # une hauteur fixe, pas celle du contenu
    image = feuille.split(".portail-etape img {", 1)[1].split("}", 1)[0]
    assert "object-fit: contain" in image and "flex: 1" in image  # la capture tient dans la place, sans la déformer
    legende = feuille.split(".portail-etape figcaption {", 1)[1].split("}", 1)[0]
    assert "height:" in legende and "overflow: auto" in legende  # une légende longue défile au lieu d'agrandir
