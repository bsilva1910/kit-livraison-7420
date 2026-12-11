"""The application: every page of site/ served as build.py wrote it (markers resolved for the person), nothing outside site/."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from bnp_ui import env as env_marks
from fastapi.testclient import TestClient

from ia_project_hub import (
    acces_demandes,
    access,
    branding,
    diagnostics,
    exigences,
    jobs,
    langue,
    modifications,
    planning,
    releases,
    statuts,
    synchro,
)
from ia_project_hub.pages import marked
from ia_project_hub.settings import Settings
from ia_project_hub.site import SITE, page_file
from ia_project_hub.ui_web import demandes, droits_apps_page
from ia_project_hub.ui_web.app import create_app


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0  # as the entrypoint does before starting
    # a tech admin (TECH_ADMINS): a workstation opens as them, and they see every page, Settings included (20/10/2026)
    return Settings(env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), tech_admins_raw="TECH")


@pytest.fixture()
def client(settings: Settings) -> TestClient:
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")  # the tests read the French pages; the default is English
    return client


@pytest.mark.exigence("EX-003")
def test_a_new_browser_opens_the_portal_in_english(settings: Settings):
    page = TestClient(create_app(settings)).get("/index.html").text
    assert 'lang="en"' in page and "Theme" in page and "Thème" not in page


def test_every_page_is_served_to_the_administrator_with_every_slot_filled(client: TestClient):
    pages = sorted(p for p in SITE.rglob("*.html") if not p.name.startswith("_") and p.relative_to(SITE).parts[0] != "en")
    assert len(pages) > 20
    for path in pages:
        answer = client.get("/" + path.relative_to(SITE).as_posix())
        if path.name.endswith("-release.html"):  # the releases: production hub only (HUB_RELEASE, 21/10/2026)
            assert answer.status_code == 404, path
            continue
        assert answer.status_code == 200, path
        for slot in ("<!--hub:user-->", "<!--hub:admin-->", "<!--hub:contenu-->"):
            assert slot not in answer.text, path
        written = marked(path.read_text(encoding="utf-8"), env_marks.mark("app", "dev"), "fr")  # served on a dev server
        served = answer.text.replace('<meta name="bnp-ui-season-source" content="/saison.json">\n', "", 1)  # pages.seasoned
        served = served.replace('<meta name="bnp-ui-hub" content="/hub">\n', "", 1)  # the same (espace.py)
        served = served.replace("<html data-neige-apercu", "<html", 1)  # pages.snow_preview, for the tech admin
        served = re.sub(r' data-agent-off="[^"]*"', "", served, count=1)  # why the little man is not here (agent.py)
        served = re.sub(r'<script src="/assets/neige(-page)?\.js\?v=\w+"></script>\n', "", served)  # pages.snowed
        assert written.split("<!--", 1)[0] == served.split("<!--", 1)[0], path  # same page up to the first marker
    assert answer.headers["cache-control"] == "no-cache, private"


@pytest.mark.exigence("EX-144")
@pytest.mark.exigence("EX-145")
def test_the_data_menu_serves_the_data_architecture_and_the_declared_sources(client: TestClient):
    for path in ("/donnees.html", "/donnees-complete.html", "/donnees-sources.html"):
        page = client.get(path).text
        assert '<details><summary class="active">Référentiel</summary>' in page, path
        assert 'href="donnees.html"' in page and 'href="donnees-sources.html"' in page, path
    sources = client.get("/donnees-sources.html").text
    assert '<span class="code">pwise_contracts</span>' in sources and '<span class="code">snow_people</span>' in sources
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    page = client.get("/donnees-sources.html").text
    assert '<summary class="active">Reference</summary>' in page and "Declared sources" in page


@pytest.mark.exigence("EX-146")
def test_the_methodology_menu_opens_the_2027_strategy_carousel_in_the_portal_language(client: TestClient):
    page = client.get("/index.html").text
    assert 'presentation/strategie.html?lang=fr">Stratégie 2027</a>' in page
    assert "Stratégie IA 2027" in client.get("/presentation/strategie.html").text
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert 'presentation/strategie.html?lang=en">Strategy 2027</a>' in client.get("/index.html").text


def test_the_frame_and_the_page_map_are_not_served(client: TestClient):
    assert client.get("/_cadre.html").status_code == 404
    assert client.get("/pages-projets.json").status_code == 404


def test_the_address_of_the_site_and_of_a_folder_give_their_index(client: TestClient, settings: Settings, tmp_path: Path):
    assert "<title>DEV - IA Project Hub" in client.get("/").text
    other = tmp_path / "site"
    (other / "folder").mkdir(parents=True)
    (other / "folder" / "index.html").write_text("folder", encoding="utf-8")
    assert TestClient(create_app(settings, site=other)).get("/folder/").text == "folder"


def test_assets_are_served_with_their_type(client: TestClient):
    answer = client.get("/assets/hub.css")
    assert answer.status_code == 200 and answer.headers["content-type"].startswith("text/css")
    assert answer.headers["cache-control"] == "no-cache"


def test_nothing_outside_site_is_served(client: TestClient, tmp_path: Path):
    assert page_file("../pyproject.toml") is None
    assert page_file("/../../etc/passwd") is None
    assert client.get("/nothing-here.html").status_code == 404


@pytest.mark.exigence("EX-039")
def test_health_and_security_headers(client: TestClient):
    answer = client.get("/health")
    assert answer.json() == {"status": "ok"}
    assert answer.headers["x-content-type-options"] == "nosniff"


@pytest.mark.exigence("EX-042")
def test_the_bank_logo_comes_from_config_branding(client: TestClient, tmp_path: Path, monkeypatch):
    monkeypatch.setattr(branding, "BRAND_DIR", tmp_path / "branding")
    fictive = client.get("/assets/logo-banque.png")  # its fictive logo, never a 404 in the console of each page
    assert fictive.status_code == 200 and fictive.headers["content-type"] == "image/svg+xml"
    (tmp_path / "branding").mkdir()
    (tmp_path / "branding" / "logo.png").write_bytes(b"png")
    assert client.get("/assets/logo-banque.png").content == b"png"
    assert client.get("/assets/logo-banque-dark.png").content == b"png"  # no dark version: the bank's logo
    (tmp_path / "branding" / "logo-dark.png").write_bytes(b"dark")
    assert branding.dark_logo_file() == tmp_path / "branding" / "logo-dark.png"
    assert client.get("/assets/logo-banque-dark.png").content == b"dark"


@pytest.mark.exigence("EX-042")
def test_the_dark_logo_falls_back_on_the_fictive_one(client: TestClient, tmp_path: Path, monkeypatch):
    """Two logos in the header, like every application of the kit: the dark one shows in the dark mode."""
    monkeypatch.setattr(branding, "BRAND_DIR", tmp_path / "nothing")
    dark = client.get("/assets/logo-banque-dark.png")  # assets/logo-dark.svg, never a 404 in the console of each page
    assert dark.status_code == 200 and dark.content == client.get("/assets/logo-dark.svg").content
    home = client.get("/index.html").text
    assert 'class="appbar-logo appbar-logo-light"' in home and 'class="appbar-logo appbar-logo-dark"' in home
    assert "assets/logo-dark.svg" in home and client.get("/assets/logo-dark.svg").status_code == 200


def test_the_macros_of_the_kit_are_in_reach_of_the_templates():
    from ia_project_hub.ui_web import app as web

    assert "macro grid_bar" in web.TEMPLATES.loader.get_source(web.TEMPLATES, "bnp_ui/kit.html")[0]  # type: ignore[union-attr]


@pytest.mark.exigence("EX-039")
def test_init_db_check_and_new_secret(settings: Settings, monkeypatch, capsys, tmp_path: Path):
    monkeypatch.setenv("DATABASE_URL", settings.database_url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert (tmp_path / "hub.db").is_file()
    assert jobs.main(["seed-demo", "--if-empty"]) == 0
    assert jobs.main(["check"]) == 0
    assert "Pages" in capsys.readouterr().out
    assert jobs.main(["check", "--json"]) == 0
    assert jobs.main(["new-secret"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()[-1]) == 64


@pytest.mark.exigence("EX-037")
def test_seed_demo_is_refused_in_production(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ENVIRONMENT", "PROD")
    monkeypatch.setenv("AUTH_MODE", "sso")
    for name, value in (("OIDC_ISSUER_URL", "https://idp.example"), ("OIDC_CLIENT_ID", "hub"), ("OIDC_CLIENT_SECRET", "s")):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 1


@pytest.mark.exigence("EX-039")
def test_the_diagnostic_says_when_pages_or_database_are_missing(tmp_path: Path):
    bad = Settings(database_url="postgresql+psycopg://nowhere/none", data_dir=str(tmp_path))
    checks = {c.name: c for c in diagnostics.run_checks(bad, site=tmp_path / "empty")}
    assert checks["Pages"].state == diagnostics.FAIL and checks["Database"].state == diagnostics.FAIL
    assert diagnostics.exit_code(list(checks.values())) == 1
    assert diagnostics.database_file("postgresql://x") == ""
    prod = Settings(env="prod", secret_key="change-me", data_dir=str(tmp_path))
    assert {c.name: c for c in diagnostics.run_checks(prod)}["Secret key"].state == diagnostics.FAIL


@pytest.mark.exigence("EX-003")
def test_the_account_menu_switches_between_french_and_english(client: TestClient):
    page = client.get("/architecture.html").text
    assert 'action="/langue"' in page and 'name="retour" value="/architecture.html"' in page
    assert "Thème" in page and "Contacter l&#39;équipe" in page
    answer = client.post("/langue", data={"langue": "en", "retour": "/architecture.html"}, follow_redirects=False)
    assert answer.status_code == 303 and answer.headers["location"] == "/architecture.html"
    assert client.cookies.get(langue.COOKIE) == "en"
    page = client.get("/architecture.html").text
    assert "Theme" in page and "Contact the team" in page and '<span class="user-menu-name">TECH</span>' in page
    assert '<span class="user-menu-role">Tech admin</span>' in page and "Act as" in page
    assert 'value="en" role="radio" lang="en" aria-checked="true" class="active"' in page
    client.post("/langue", data={"langue": "fr", "retour": "/index.html"})
    assert "Thème" in client.get("/index.html").text


def test_under_a_sub_path_the_language_choice_comes_back_to_the_same_page(settings: Settings):
    sub = Settings(
        env="demo",
        database_url=settings.database_url,
        secret_key="test",
        data_dir=settings.data_dir,
        root_path="/kit-apps/ia-project-hub/web",
    )
    client = TestClient(create_app(sub))
    page = client.get("/architecture.html").text  # the proxy strips the sub-path
    assert 'action="/kit-apps/ia-project-hub/web/langue"' in page
    assert 'name="retour" value="/kit-apps/ia-project-hub/web/architecture.html"' in page
    answer = client.post(
        "/langue", data={"langue": "fr", "retour": "/kit-apps/ia-project-hub/web/architecture.html"}, follow_redirects=False
    )
    assert answer.headers["location"] == "/kit-apps/ia-project-hub/web/architecture.html"


def test_the_language_choice_never_sends_to_another_site(client: TestClient):
    for retour in ("https://ailleurs.example/", "//ailleurs.example/", "/\\ailleurs.example", ""):
        answer = client.post("/langue", data={"langue": "en", "retour": retour}, follow_redirects=False)
        assert answer.headers["location"] == "/index.html", retour
    client.post("/langue", data={"langue": "klingon", "retour": "/index.html"})
    assert client.cookies.get(langue.COOKIE) == "en"  # an unknown language falls back to English
    assert "Theme" in client.get("/index.html").text


def test_english_pages_come_from_site_en_and_are_never_reached_by_their_own_address(settings: Settings, tmp_path: Path):
    other = tmp_path / "site"
    (other / "en").mkdir(parents=True)
    (other / "index.html").write_text("accueil <!--hub:user-->", encoding="utf-8")
    (other / "en" / "index.html").write_text("home <!--hub:user-->", encoding="utf-8")
    client = TestClient(create_app(settings, site=other))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert client.get("/index.html").text.startswith("accueil")
    assert client.get("/en/index.html").status_code == 404
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    assert client.get("/index.html").text.startswith("home")
    assert client.get("/en/index.html").status_code == 404
    (other / "en" / "index.html").unlink()
    (other / "en").rmdir()
    assert client.get("/index.html").text.startswith("accueil")  # no English pages yet: French


@pytest.mark.exigence("EX-003")
def test_every_text_of_the_application_has_its_english():
    import re

    here = Path(langue.__file__).parent
    texts = set()
    for template in (
        "menu_compte.html",
        "refus.html",
        "exigence.html",
        "acces.html",
        "monitoring.html",
        "release.html",
        "releases.html",
        "zips_deposes.html",
        "depot_zip.html",
        "synchro.html",
        "planning.html",
        "planning_projet.html",
        "jetons.html",
        "avent.html",
        "portail_avis.html",
        "avis_recus.html",
        "avis_mois.html",
        "sondage.html",
        "portail_demandes.html",
        "portail_questions.html",
        "demandes.html",
        "tournee.html",
        "tableau_de_bord.html",
        "droits_apps.html",  # the rights of the applications (07/12/2026)
        "droits_apps_compte_rendu.html",
        "droits_onglets.html",
    ):
        source = (here / "ui_web" / "templates" / template).read_text(encoding="utf-8")
        texts |= set(re.findall(r"tn?\(langue, '(.+?)'", source)) | set(re.findall(r'tn?\(langue, "(.+?)"', source))
    app = (here / "ui_web" / "app.py").read_text(encoding="utf-8")
    texts |= {x for pair in re.findall(r'refusal\(request, [^,]+, \d+, "(.+?)", "(.+?)"', app) for x in pair}
    texts |= set(re.findall(r'refusal\(request, [^,]+, \d+, "(.+?)",\s*$', app, re.M))
    texts |= set(re.findall(r'refusal\(request, [^,]+, \d+, "[^"]+",\s*\n\s*"(.+?)"', app))  # the message on the next line
    texts |= set(re.findall(r'AccessDenied\("(.+?)"\)', app)) | set(re.findall(r'langue\.t\(language\(request\), "(.+?)"\)', app))
    for module in (
        "access.py",
        "modifications.py",
        "adresses.py",
        "releases.py",
        "synchro.py",
        "planning.py",
        "jetons.py",
        "avis.py",
        "sondage.py",
        "questions.py",
        "acces_demandes.py",
        "tournee.py",
        "incidents_suivi.py",
    ):
        texts |= set(re.findall(r'AdminError\("(.+?)"', (here / module).read_text(encoding="utf-8")))
    texts |= set(re.findall(r'langue\.t\((?:lang|langue\.EN), "(.+?)"\)', (here / "modifications.py").read_text(encoding="utf-8")))
    texts |= set(re.findall(r'langue\.t\(lang, "(.+?)"\)', app))
    texts |= set(re.findall(r'failure="(.+?)"', (here / "llm.py").read_text(encoding="utf-8")))
    drawing = (here / "exigences.py").read_text(encoding="utf-8")  # the list of requirements, drawn as by build.py
    texts |= set(re.findall(r'(?:\bt|tn)\("(.+?)"', drawing)) | set(re.findall(r'\("([^"]+)", n\["', drawing))
    texts |= set(re.findall(r'\("[\w-]+", "([^"]+)", ', drawing)) | set(exigences.ETATS.values())
    texts |= {access.EVERYBODY} | set(statuts.LIBELLES.values()) | set(releases.ACTIONS.values())
    texts |= set(modifications.ACTIONS.values()) | set(exigences.TYPES.values()) | set(synchro.KINDS.values())
    texts |= set(planning.STATES.values()) | set(planning.LABELS.values()) | {planning.NOT_SET}  # the Planning (26/10/2026)
    planned = (here / "planning.py").read_text(encoding="utf-8")
    texts |= set(re.findall(r'\btn?\("(.+?)"', planned)) | set(re.findall(r'parse_day\([^,]+, "(.+?)"\)', planned))
    texts |= set(re.findall(r'langue\.tn?\((?:lang|langue\.EN), "(.+?)"', (here / "modifications.py").read_text(encoding="utf-8")))
    texts |= {"Traduite de l'anglais le %s", "Traduite du français le %s", "Pas encore traduite"}
    for module in ("portail.py", "statuts.py"):  # what only the server writes in the pages (21/10/2026)
        texts |= set(re.findall(r'\bt\("(.+?)"\)', (here / module).read_text(encoding="utf-8")))
    texts |= set(re.findall(r'langue\.tn?\(lang, "(.+?)"', app))
    texts |= {"Développement", "UAT", "Production", "Demander en dev", "Demander en prod", "Redemander"}
    texts |= set(demandes.MESSAGES.values()) | set(acces_demandes.STATES.values())  # questions and access requests (12/2026)
    screens = (here / "ui_web" / "demandes.py").read_text(encoding="utf-8")
    texts |= set(re.findall(r'"(Aperçu : .+?)"', screens)) | {demandes.MISSING, "Vous avez déjà accès à cette application."}
    rights = (here / "ui_web" / "droits_apps_page.py").read_text(encoding="utf-8")  # the screens of the rights (07/12/2026)
    texts |= {x for x in re.findall(r'^[A-Z_]+ = "(.+?)"$', rights, re.M) if not x.startswith("/")} | {
        w for _, w in droits_apps_page.OUTCOMES.values()
    }
    assert len(texts) > 40
    for text in texts:
        assert text in langue.EN_TEXTES, text


def test_the_refusals_in_english(client: TestClient):
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    missing = client.get("/nothing-here.html")
    assert missing.status_code == 404 and "Page not found" in missing.text and "Back to the home page" in missing.text
    expired = client.post("/exigences/tprm/ajouter", data={"persona": "X", "csrf": "old"})
    assert expired.status_code == 403 and "The form has expired" in expired.text and "Action refused" in expired.text
    unknown = client.get("/exigences/nowhere/ajouter")
    assert unknown.status_code == 403 and "This page does not exist." in unknown.text
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    assert "Page introuvable" in client.get("/nothing-here.html").text


def test_every_english_page_is_served_under_the_address_of_the_french_one(client: TestClient):
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    english = SITE / "en"
    pages = sorted(p for p in english.rglob("*.html") if not p.name.startswith("_"))
    assert len(pages) > 20
    for path in pages:
        answer = client.get("/" + path.relative_to(english).as_posix())
        if path.name.endswith("-release.html"):
            assert answer.status_code == 404, path
            continue
        assert answer.status_code == 200, path
        assert ' lang="en">' in answer.text, path
        written = marked(path.read_text(encoding="utf-8"), env_marks.mark("app", "dev"), "en")  # served on a dev server
        served = answer.text.replace('<meta name="bnp-ui-season-source" content="/saison.json">\n', "", 1)  # pages.seasoned
        served = served.replace('<meta name="bnp-ui-hub" content="/hub">\n', "", 1)  # the same (espace.py)
        served = served.replace("<html data-neige-apercu", "<html", 1)  # pages.snow_preview, for the tech admin
        served = re.sub(r' data-agent-off="[^"]*"', "", served, count=1)  # why the little man is not here (agent.py)
        served = re.sub(r'<script src="/assets/neige(-page)?\.js\?v=\w+"></script>\n', "", served)  # pages.snowed
        assert written.split("<!--", 1)[0] == served.split("<!--", 1)[0], path
    # What only exists once is served to both languages: style sheets, carousels, prototypes
    assert client.get("/assets/hub.css").status_code == 200
    for path in sorted(p for p in SITE.glob("*/*.html") if p.parent.name in ("presentation", "prototypes", "powerbi")):
        assert client.get("/" + path.relative_to(SITE).as_posix()).status_code == 200, path


def test_an_english_page_of_a_project_is_open_to_everybody(settings: Settings):
    client = TestClient(create_app(settings))
    client.cookies.set(langue.COOKIE, "en", domain="testserver.local")
    for path in ("/projets/tprm.html", "/projets/tprm-exigences.html", "/usage-ia.html"):
        page = client.get(path)
        assert page.status_code == 200 and ' lang="en">' in page.text, path
    if (SITE / "prototypes").is_dir() and any((SITE / "prototypes").glob("*.html")):
        prototype = next((SITE / "prototypes").glob("*.html")).name
        assert client.get("/prototypes/" + prototype).status_code == 200


@pytest.mark.exigence("EX-047")
def test_online_the_links_to_deliverables_go_to_their_online_address(settings: Settings):
    links = "tprm-platform-proto=https://caravelio.net/kit-apps/tprm-platform-proto/web/"
    online = Settings(env="demo", database_url=settings.database_url, secret_key="test", data_dir=settings.data_dir, liens_en_ligne=links)
    client = TestClient(create_app(online))
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    home = client.get("/index.html").text
    assert "localhost:" not in home
    assert (
        '<a href="https://caravelio.net/kit-apps/tprm-platform-proto/web/" data-adresse="tprm-platform-proto" '
        'data-env="proto" data-garder-texte target="_blank" rel="noopener">Prototype '
    ) in home
    assert 'data-adresse="tprm-platform" data-env="dev"' not in home  # no online address: no entry in the menu
    assert 'data-env="prod"' not in home and 'data-env="uat"' not in home  # neither UAT nor Prod online
    infos = client.get("/projets/tprm.html").text
    assert 'href="https://caravelio.net/kit-apps/tprm-platform-proto/web/" data-adresse="tprm-platform-proto"' in infos
    assert "localhost" not in infos and 'data-adresse="tprm-platform" data-env="dev"' not in infos
    assert 'data-env="prod"' not in infos and "<!--hub:reglages-->" not in infos  # no Prod link, no pencil
    assert client.get("/projets/tprm-reglages.html").status_code == 404
    assert client.get("/projets/tprm-release.html").status_code == 404  # no release online
    assert "monitoring.html" not in infos


def test_the_online_addresses_are_read_from_the_environment():
    from ia_project_hub.settings import load_settings

    read = load_settings({"HUB_LIENS_EN_LIGNE": " a=https://x/a/ , b=https://x/b/,broken"}, env_file=Path("/nowhere"))
    assert read.online_links == {"a": "https://x/a/", "b": "https://x/b/"}
    assert load_settings({}, env_file=Path("/nowhere")).online_links is None
