"""Le calendrier de l'avent de l'IA Factory (Bruno, 30/11/2026) : une porte par jour du 1er au 24 décembre, ouverte à
son jour ; rien d'une porte fermée n'est écrit dans la page. Ouvert à tous ; le tech admin voit les 24 en aperçu."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.tech import TECH, nommer_tech

from bnp_shared.db import make_engine
from ia_project_hub import avent, jobs, langue
from ia_project_hub.models import Address
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path))


def navigateur(settings: Settings, jour: date, lang: str = "fr") -> TestClient:
    client = TestClient(create_app(settings, advent_day=lambda: jour))
    client.cookies.set(langue.COOKIE, lang, domain="testserver.local")
    return client


def plein(colonnes: int, rangs: int) -> bool:
    """Le plateau rangé comme la grille (auto-flow dense) : chaque porte au premier endroit libre, aucune case vide."""
    prises: set = set()
    for porte in avent.doors(date(2026, 12, 1), "fr"):
        large, haut = {"grande": (2, rangs), "large": (2, 1), "": (1, 1)}[str(porte["taille"])]
        places = ((r, c) for r in range(40) for c in range(colonnes - large + 1))
        cases = ({(r + i, c + j) for i in range(haut) for j in range(large)} for r, c in places)
        prises |= next(c for c in cases if not c & prises)
    return len(prises) == colonnes * (max(r for r, _ in prises) + 1)


@pytest.mark.exigence("EX-173")
def test_vingt_et_une_portes_chacune_a_sa_place():
    """Bruno, 03/12/2026 : « merger les cases du weekend » ; chaque jour du 1er au 24 a sa porte, une seule."""
    assert len(avent.DAYS) == 21 and sorted(avent.PLACES) == sorted(avent.BY_DAY)
    jours = [jour for premier in sorted(avent.BY_DAY) for jour in range(premier, avent.last_day(premier) + 1)]
    assert jours == list(range(1, 25))
    assert [avent.label(j) for j in avent.BY_DAY if avent.last_day(j) > j] == ["5-6", "12-13", "19-20"]
    assert plein(6, 2) and plein(4, 3)  # aucun trou, ni sur six colonnes ni sur quatre (avent.css)
    assert avent.DAYS[0]["lien"] == "/portal"  # la porte 1 : le CTO Office Portal
    assert avent.DAYS[1]["fr"][0] == "Le thème de Noël" and avent.BY_DAY[22]["fr"][0] == "Data Platform"
    titres = {jour: avent.BY_DAY[jour]["fr"][0] for jour in (18, 19, 23, 24)}
    assert titres == {18: "L'IA à la banque", 19: "Demander un accès", 23: "Vrai ou faux : l'IA", 24: "La carte de vœux"}
    for jour in avent.DAYS:
        assert all(jour["fr"]) and all(jour["en"]) and len(jour["fr"]) == len(jour["en"]) == 4


@pytest.mark.exigence("EX-173")
def test_une_porte_s_ouvre_a_son_jour():
    assert avent.opened_until(date(2026, 11, 30)) == 0 and avent.next_day(date(2026, 11, 30)) == date(2026, 12, 1)
    assert avent.opened_until(date(2026, 12, 7)) == 7 and avent.next_day(date(2026, 12, 7)) == date(2026, 12, 8)
    assert avent.opened_until(date(2026, 12, 31)) == 24 and avent.next_day(date(2026, 12, 31)) is None
    assert avent.opened_until(date(2027, 1, 2)) == 24
    assert avent.next_day(date(2026, 12, 5)) == avent.next_day(date(2026, 12, 6)) == date(2026, 12, 7)
    assert [avent.current(date(2026, 12, j)) for j in (4, 5, 6, 7)] == ["4", "5-6", "5-6", "7"] and avent.current(date(2026, 11, 30)) == ""
    dimanche = {p["jour"]: p for p in avent.doors(date(2026, 12, 6), "fr")}
    assert dimanche[5]["du_jour"] and dimanche[5]["numero"] == "5-6" and 6 not in dimanche
    portes = {p["jour"]: p for p in avent.doors(date(2026, 12, 3), "fr")}
    assert portes[3]["ouverte"] and portes[3]["du_jour"] and not portes[4]["ouverte"] and "titre" not in portes[4]


@pytest.mark.exigence("EX-173")
def test_la_page_ne_montre_rien_d_une_porte_fermee(settings: Settings):
    page = navigateur(settings, date(2026, 11, 30)).get("/adventcalendar")
    assert page.status_code == 200 and "La première porte s’ouvre le 1er décembre 2026." in page.text
    assert "CTO Office Portal" not in page.text and "/portal" not in page.text  # le cadeau de la porte 1, pas avant
    assert "data-ouverte" not in page.text
    premier = navigateur(settings, date(2026, 12, 1)).get("/adventcalendar").text
    assert 'data-avent-porte="1" data-ouverte' in premier and 'href="/portal"' in premier
    assert "Le thème de Noël" not in premier and 'data-date="2 décembre 2026"' in premier


@pytest.mark.exigence("EX-173")
def test_la_page_en_anglais_et_l_apercu_du_tech_admin(settings: Settings):
    noel = navigateur(settings, date(2026, 12, 25), "en").get("/adventcalendar").text
    assert "All the doors are open. Happy holidays!" in noel and "Data Platform" in noel and "The Christmas theme" in noel
    client = navigateur(settings, date(2026, 11, 30))
    assert "Data Platform" in client.get("/adventcalendar?apercu=1").text  # le portail s'ouvre sur le tech admin
    lecteur = TestClient(
        create_app(
            Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir),
            advent_day=lambda: date(2026, 11, 30),
        )
    )
    lecteur.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "Data Platform" not in lecteur.get("/adventcalendar?apercu=1").text  # pas d'aperçu pour un lecteur


@pytest.mark.exigence("EX-173")
def test_le_portail_mene_au_calendrier_a_partir_du_premier_decembre(settings: Settings):
    assert 'href="/adventcalendar"' not in navigateur(settings, date(2026, 11, 30)).get("/portal").text  # pas avant la porte 1
    assert 'href="/adventcalendar"' in navigateur(settings, date(2026, 12, 1)).get("/portal").text
    assert 'href="/adventcalendar"' in navigateur(settings, date(2026, 12, 31)).get("/portal").text
    assert 'href="/adventcalendar"' not in navigateur(settings, date(2027, 1, 1)).get("/portal").text


@pytest.mark.exigence("EX-174")
def test_le_tech_admin_ouvre_le_calendrier_en_apercu_depuis_son_menu(settings: Settings):
    client = navigateur(settings, date(2026, 11, 30))  # le portail s'ouvre sur le tech admin
    assert 'href="/adventcalendar?apercu=1"' in client.get("/admin/saison").text  # la console, dès novembre
    apercu = client.get("/adventcalendar?apercu=1").text
    assert "data-apercu" in apercu and 'data-avent-porte="24" data-ouverte' in apercu
    lecteur = TestClient(
        create_app(
            Settings(env="dev", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir),
            advent_day=lambda: date(2026, 11, 30),
        )
    )
    assert "/adventcalendar" not in lecteur.get("/index.html").text and "data-apercu" not in lecteur.get("/adventcalendar?apercu=1").text


@pytest.mark.exigence("EX-175")
def test_contacter_l_equipe_en_bas_a_droite_de_chaque_page(settings: Settings):
    client = navigateur(settings, date(2026, 12, 1))
    for adresse in ("/index.html", "/projets/tprm.html", "/portal", "/adventcalendar", "/admin/acces"):
        pied = client.get(adresse).text.split('<footer class="foot">', 1)[1]
        assert '<div class="foot-actions"><a href="mailto:contact-team@groupe.example">Contacter l&#x27;équipe</a>' in pied, adresse
    assert 'href="mailto:contact-team@groupe.example"' in client.get("/index.html").text.split("</header>", 1)[0]  # le menu du compte


@pytest.mark.exigence("EX-276")
def test_la_porte_5_mene_au_sapin(settings: Settings):
    """Bruno, 07/12/2026 : le cadeau du 5 n'avait aucun lien vers le sapin ; il a désormais sa page, ouverte depuis la
    porte et depuis le menu du calendrier, et le calendrier ne le porte plus."""
    client = navigateur(settings, date(2026, 12, 7))
    page = client.get("/adventcalendar").text
    assert 'href="/adventcalendar/sapin">Aller au sapin</a>' in page
    assert 'id="sapin"' not in page
    menu = page.split("</header>", 1)[0]
    assert '<a href="/adventcalendar" class="active">Les portes</a><a href="/adventcalendar/sapin">Le sapin</a>' in menu
    sapin_page = client.get("/adventcalendar/sapin").text
    assert 'id="sapin"' in sapin_page and '<a href="/adventcalendar/sapin" class="active">Le sapin</a>' in sapin_page


@pytest.mark.exigence("EX-173")
def test_les_portes_1_2_et_22_disent_leur_cadeau(settings: Settings):
    """Bruno, 30/11/2026 : la 1 présente le portail puis « offre » le lien, la 2 est un petit guide pour activer le
    thème, la 22 une visite guidée de la Data Platform et son lien."""
    page = navigateur(settings, date(2026, 12, 24)).get("/adventcalendar").text
    assert ">Ouvrir mon cadeau</a>" in page and 'href="/portal"' in page
    assert "<li>Dans <strong>Thème</strong>, choisissez <strong>Saison</strong>.</li>" in page
    assert "<strong>Govern</strong>" in page and ">Commencer la visite</a>" in page
    assert 'href="/projets/data.html">Commencer la visite' in page  # pas de lien Prod réglé : la page du projet
    with Session(make_engine(settings.database_url)) as db:
        db.add(
            Address(depot="bnp-data", env="prod", url="https://data.example", active=True, changed_by="x", changed_at=datetime(2026, 12, 1))
        )
        db.commit()
    page = navigateur(settings, date(2026, 12, 24), "en").get("/adventcalendar").text
    assert 'href="https://data.example">Start the tour' in page and ">Open my gift</a>" in page
    assert "Under <strong>Theme</strong>, pick <strong>Seasonal</strong>." in page
    assert avent.prod_wanted(date(2026, 12, 21)) == set() and avent.prod_wanted(date(2026, 12, 21), True) == {"data"}


@pytest.mark.exigence("EX-177")
def test_sur_un_mac_contacter_l_equipe_donne_l_adresse_a_copier():
    """Bruno, 30/11/2026 : sur le Mac de la banque, le mailto ouvre Mail et l'application par défaut ne se change pas.
    La fenêtre est celle du kit (0.20.0), dans le theme.js que servent les pages."""
    from pathlib import Path

    script = (Path(__file__).resolve().parents[1] / "site" / "assets" / "theme.js").read_text(encoding="utf-8")
    assert "closest(\"a[href^='mailto:']\")" in script and "if (!MAC || !link ||" in script
    assert "Merci d'écrire à" in script and "Please write to" in script


@pytest.mark.exigence("EX-185")
def test_le_logo_de_la_banque_et_les_boutons_fermer(settings: Settings):
    page = navigateur(settings, date(2026, 12, 1)).get("/adventcalendar").text
    assert "/assets/logo-banque.png" in page and "/assets/logo-banque-dark.png" in page
    fenetre = page[page.index('id="avent-1"') : page.index("</dialog>")]
    assert fenetre.count("data-dialog-close") == 2 and 'class="avent-fermer"' in fenetre and "avent-fermer-bas" in fenetre
    anglais = navigateur(settings, date(2026, 12, 1), "en").get("/adventcalendar").text
    assert 'aria-label="Close"' in anglais


@pytest.mark.exigence("EX-191")
def test_portail_et_calendrier_dans_les_menus(settings: Settings):
    decembre = navigateur(settings, date(2026, 12, 1))
    for adresse in ("/index.html", "/admin/acces"):
        menu = decembre.get(adresse).text.split("</nav>", 1)[0]
        attendu = '<a href="/portal">Portail</a><a href="/adventcalendar">Calendrier de l%savent</a>'
        assert any(attendu % apostrophe in menu for apostrophe in ("'", "&#x27;")), adresse
    assert '<a href="/portal">Portail</a>' in decembre.get("/adventcalendar").text.split("</nav>", 1)[0]
    novembre = navigateur(settings, date(2026, 11, 30), "en").get("/index.html").text.split("</nav>", 1)[0]
    assert '<a href="/portal">Portal</a>' in novembre and 'href="/adventcalendar"' not in novembre


@pytest.mark.exigence("EX-199")
def test_le_calendrier_a_la_barre_du_hub(settings: Settings):
    page = navigateur(settings, date(2026, 12, 2)).get("/adventcalendar").text
    barre = page.split("</header>", 1)[0]
    assert 'class="user-menu"' in barre and ">Référentiel<" in barre and 'href="/index.html"' in barre
    assert '<a href="/adventcalendar" aria-current="page">' in barre and page.count('<header class="appbar">') == 1
    avant = navigateur(settings, date(2026, 11, 30)).get("/adventcalendar").text
    assert 'class="user-menu"' in avant and "/portal" not in avant  # le portail reste le cadeau de la porte 1
