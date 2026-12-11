"""Ce que l'audit du 02/12/2026 a corrigé dans le portail : la taille des envois, une seule adresse par page, aucun réglage
de serveur dans l'image, la météo lisible en sombre et lue une fois. Le socle a ses propres tests (bnp-shared)."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Iterator, List

import pytest
from fastapi.testclient import TestClient
from tests.tech import TECH, nommer_tech

from ia_project_hub import corps, jobs, langue, vitrine
from ia_project_hub.settings import Settings
from ia_project_hub.site import page_file
from ia_project_hub.ui_web.app import create_app

RACINE = Path(__file__).resolve().parents[1]


def reglages(tmp_path: Path, tech: str) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    return Settings(
        tech_admins_raw=tech,
        env="dev",
        database_url=url,
        secret_key="test",
        data_dir=str(tmp_path),
        release_asked=True,
        monitoring_token="k" * 32,
    )


@pytest.fixture()
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["init-db"]) == 0
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)
    return tmp_path


def lecteur(base: Path) -> TestClient:
    return TestClient(create_app(reglages(base, "")), follow_redirects=False)


def tech(base: Path) -> TestClient:
    client = TestClient(create_app(reglages(base, TECH)), follow_redirects=False)
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    return client


def morceaux(taille: int, lus: List[int]) -> Iterator[bytes]:
    for _ in range(taille // corps.MO):
        lus.append(1)
        yield b"x" * corps.MO


FORMULAIRE = {"content-type": "application/x-www-form-urlencoded"}
PARTIES = {"content-type": "multipart/form-data; boundary=b"}


@pytest.mark.exigence("EX-204")
@pytest.mark.parametrize(
    "adresse",
    [
        "/langue",
        "/exigences/tprm/EX-001",
        "/reglages/tprm",
        "/releases/deposer",
        "/releases/tprm/deposer",
        "/api/releases/dev",
        "/admin/synchro/apercu",
    ],
)
def test_un_envoi_trop_lourd_est_refuse_sans_etre_lu(base: Path, adresse: str):
    client = lecteur(base)
    dite = client.post(adresse, content=b"x", headers={**PARTIES, "content-length": str(corps.USUAL + 1)})
    assert dite.status_code == 413
    # sans taille annoncée, la lecture s'arrête à la limite
    tete = b'--b\r\nContent-Disposition: form-data; name="zip"; filename="a.zip"\r\n\r\n'
    lus: List[int] = []

    def flot() -> Iterator[bytes]:
        yield tete
        yield from morceaux(20 * corps.MO, lus)

    assert client.post(adresse, content=flot(), headers=PARTIES).status_code == 413


@pytest.mark.exigence("EX-204")
def test_un_tech_admin_envoie_un_fichier_lourd(base: Path):
    client = tech(base)
    lourd = {"zip": ("a.zip", b"x" * (corps.USUAL + corps.MO), "application/zip")}
    assert client.post("/releases/deposer", files=lourd, data={"csrf": "faux"}).status_code == 403  # lu, puis le jeton
    assert client.post("/langue", files=lourd).status_code == 413  # ailleurs, la limite de tous
    assert client.post("/api/releases/dev", files=lourd).status_code == 413  # pas de jeton personnel
    autre = {"fichier": ("a.json", b"x" * (corps.USUAL + corps.MO), "application/json")}
    assert client.post("/admin/synchro/apercu", files=autre, data={"csrf": "faux"}).status_code == 403


@pytest.mark.exigence("EX-204")
def test_un_envoi_ordinaire_passe(base: Path):
    client = lecteur(base)
    assert client.post("/langue", data={"langue": "fr", "retour": "/"}).status_code == 303
    assert client.post("/langue", content=b"x", headers={**FORMULAIRE, "content-length": "beaucoup"}).status_code == 413


@pytest.mark.exigence("EX-205")
@pytest.mark.parametrize(
    "adresse",
    [
        "/projets/tprm-release.html/",
        "/projets//tprm-release.html",
        "/projets/%2e/tprm-release.html",
        "/presentation//diapos/strategie-plan.json",
        "/presentation/%2e/diapos/strategie-plan.json",
        "/presentation%5Cdiapos/strategie-plan.json",
        "/assets/hub.css/",
        "/projets/%00",
    ],
)
def test_une_seule_adresse_par_fichier(base: Path, adresse: str):
    assert lecteur(base).get(adresse).status_code == 404


@pytest.mark.exigence("EX-205")
def test_les_bonnes_adresses_servent_toujours(base: Path):
    client = lecteur(base)
    for adresse in ("/", "/index.html", "/projets/tprm.html", "/assets/hub.css", "/presentation/strategie.html"):
        assert client.get(adresse).status_code == 200, adresse
    assert client.get("/projets/tprm-release.html").status_code == 403
    transcripts = sorted((RACINE / "site" / "projets").glob("*-transcript-*.html"))
    assert all(page_file("projets/%s/" % x.name) is None for x in transcripts)


@pytest.mark.exigence("EX-206")
def test_aucun_reglage_de_serveur_dans_l_image():
    lignes = [x.strip() for x in (RACINE / ".dockerignore").read_text(encoding="utf-8").splitlines()]
    assert ".env*" in lignes and lignes.index("!.env.example") > lignes.index(".env*")


@pytest.mark.exigence("EX-207")
def test_vingt_visiteurs_une_seule_lecture():
    lues: List[str] = []

    def lire(url: str, delai: float) -> str:
        lues.append(url)
        time.sleep(0.02)
        return vitrine.AVAILABLE

    etats = vitrine.States(lire)
    urls = {"a": "https://a", "b": "https://b", "c": "https://c"}
    rendus: List[int] = []
    visiteurs = [threading.Thread(target=lambda: rendus.append(len(etats.of(urls)))) for _ in range(20)]
    for v in visiteurs:
        v.start()
    for v in visiteurs:
        v.join()
    assert len(lues) == 3 and rendus == [3] * 20


def _luminance(couleur: str) -> float:
    parts = [int(couleur[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in parts]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.exigence("EX-207")
def test_le_ciel_se_lit_en_sombre():
    jetons = (RACINE / "site" / "assets" / "tokens.css").read_text(encoding="utf-8")
    clair, sombre = jetons.split('[data-theme="dark"] {', 1)
    sombre = sombre.split("}", 1)[0]
    valeurs = dict(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", clair))
    valeurs.update(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", sombre))
    css = (RACINE / "site" / "assets" / "hub.css").read_text(encoding="utf-8")
    ciels = re.findall(r'\[data-theme="dark"\] \.meteo-ciel\.ciel-(\w+) \{ background: (.*?); \}', css)
    assert {nom for nom, _ in ciels} == {"disponible", "eclaircies", "perturbee", "indisponible", "inconnu"}
    for nom, fond in ciels:
        for jeton in re.findall(r"var\((--[\w-]+)\)", fond):
            assert 1.05 / (_luminance(valeurs[jeton]) + 0.05) >= 4.5, (nom, jeton)
