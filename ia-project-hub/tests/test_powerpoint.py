"""Le PowerPoint d'un carrousel du showcase (18/11/2026, Bruno : « transformer mes showcase en présentation PowerPoint
aux couleurs de la BNP »), assemblé au téléchargement avec le modèle de la banque posé dans config/branding/.

Le modèle de la banque ne sort pas de la banque : ces tests en fabriquent un faux, bâti comme ce que les photos en
montrent (une couverture avec Date, [TEAM / PROJECT NAME], [STRICTLY CONFIDENTIAL] et une image ; « Slide title » avec
[Subtitle / Key messages] et [Footnote] ; un agenda de huit lignes [#] / [Section title] ; le numéro de diapositive),
avec des noms de dispositions que le code ne connaît pas d'avance et une diapositive d'exemple à retirer."""

from __future__ import annotations

import dataclasses
import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from pptx.util import Emu
from tests.tech import TECH, nommer_tech

from bnp_shared.auth import session_value
from ia_project_hub import branding, diagnostics, jobs, langue, powerpoint
from ia_project_hub.settings import Settings
from ia_project_hub.ui_web.app import create_app

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"

# Une image JPEG d'un pixel, le corps photographié d'une diapositive dessinée.
JPEG = bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e"
    "1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f000001"
    "0501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300041105"
    "122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445"
    "464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9"
    "aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda000801"
    "0100003f00fbd3ffd9"
)

DIAPOS = {
    lang: {
        "titre": "Stratégie IA 2027" if lang == "fr" else "AI strategy 2027",
        "diapos": [
            {
                "sommaire": "Ouverture",
                "couverture": True,
                "titre": "Une IA Factory" if lang == "fr" else "An AI Factory",
                "sur": "IA Factory",
                "sous": "La vision" if lang == "fr" else "The vision",
                "pied": "",
                "kicker": "",
                "chapo": "",
                "points": None,
                "numerote": False,
                "notes": [],
                "image": None,
            },
            {
                "sommaire": "Le constat",
                "couverture": False,
                "titre": "Beaucoup d'IA Factory",
                "chapo": "Le message clé",
                "pied": "Source : les dépôts",
                "kicker": "Le constat",
                "sur": "",
                "sous": "",
                "points": None,
                "numerote": False,
                "notes": ["Dire pourquoi"],
                "image": "strategie/02-%s.jpg" % lang,
                "ratio": 3.0,
            },
            {
                "sommaire": "Pour finir",
                "couverture": False,
                "titre": "Ce que cela veut dire",
                "chapo": "",
                "pied": "",
                "kicker": "",
                "sur": "",
                "sous": "",
                "points": ["Un", "Deux", "Trois"],
                "numerote": False,
                "notes": [],
                "image": None,
            },
        ]
        + [
            {
                "sommaire": "Partie %d" % n,
                "couverture": False,
                "titre": "Partie %d" % n,
                "chapo": "",
                "pied": "",
                "kicker": "",
                "sur": "",
                "sous": "",
                "points": None,
                "numerote": False,
                "notes": [],
                "image": None,
            }
            for n in range(4, 13)
        ],
    }
    for lang in ("fr", "en")
}


def _holder(spid: int, kind: str, idx: int, prompt: str, box: tuple) -> etree._Element:
    x, y, w, h = (Emu(v) for v in box)
    return etree.fromstring(
        '<p:sp xmlns:p="%s" xmlns:a="%s"><p:nvSpPr><p:cNvPr id="%d" name="Placeholder %d"/><p:cNvSpPr>'
        '<a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="%s" idx="%d"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm>'
        '<a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r>'
        '<a:rPr lang="en-US"/><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>' % (P, A, spid, spid, kind, idx, x, y, w, h, prompt)
    )


def _rebuild(layout, name: str, holders: list) -> None:
    """Une disposition refaite : son nom, son titre gardé, ses autres zones remplacées par `holders`."""
    layout._element.cSld.set("name", name)
    tree = layout.shapes._spTree
    for shape in list(layout.placeholders):
        if powerpoint._kind(shape) not in powerpoint.TITLE_TYPES + ("SLIDE_NUMBER",):
            tree.remove(shape._element)
    for holder in holders:
        tree.append(holder)


def fausse_banque(path: Path) -> Path:
    """Un .potx bâti comme celui de la banque, avec une diapositive d'exemple."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    lay = list(prs.slide_layouts)
    _rebuild(
        lay[0],
        "Cover light",
        [
            _holder(10, "body", 13, "Date", (400000, 2400000, 4000000, 400000)),
            _holder(11, "body", 14, "[TEAM / PROJECT NAME]", (400000, 3800000, 4000000, 300000)),
            _holder(12, "body", 15, "[STRICTLY CONFIDENTIAL]", (400000, 4300000, 4000000, 300000)),
            _holder(13, "pic", 16, "Insert picture", (6000000, 300000, 5800000, 4500000)),
        ],
    )
    _rebuild(
        lay[5],
        "Slide title",
        [
            _holder(10, "body", 13, "[Subtitle / Key messages]", (400000, 1250000, 11300000, 450000)),
            _holder(11, "body", 14, "[Footnote]", (400000, 5900000, 11300000, 250000)),
        ],
    )
    _rebuild(
        lay[3],
        "Section list",
        [
            holder
            for n in range(8)
            for holder in (
                _holder(20 + 2 * n, "body", 20 + 2 * n, "[#]", (6500000, 1800000 + n * 500000, 500000, 400000)),
                _holder(21 + 2 * n, "body", 21 + 2 * n, "[Section title]", (7100000, 1800000 + n * 500000, 4500000, 400000)),
            )
        ],
    )
    for layout in (lay[0], lay[5], lay[3]):  # le numéro de diapositive du masque, sur chaque disposition
        if not any(powerpoint._kind(h) == "SLIDE_NUMBER" for h in layout.placeholders):
            layout.shapes._spTree.append(_holder(40, "sldNum", 12, "", (11000000, 6400000, 600000, 300000)))
    prs.slides.add_slide(lay[1]).shapes.title.text = "Exemple du modèle"
    pptx = io.BytesIO()
    prs.save(pptx)
    source = zipfile.ZipFile(pptx)
    with zipfile.ZipFile(path, "w") as potx:  # un vrai .potx : la partie principale dit « template »
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"presentationml.presentation.main+xml", b"presentationml.template.main+xml")
            potx.writestr(item, data)
    return path


def site_avec_diapos(tmp_path: Path) -> Path:
    site = tmp_path / "site"
    (site / "presentation" / "diapos" / "strategie").mkdir(parents=True)
    (site / "index.html").write_text("<html></html>", encoding="utf-8")
    (site / "presentation" / "diapos" / "strategie.json").write_text(json.dumps(DIAPOS), encoding="utf-8")
    for lang in ("fr", "en"):
        (site / "presentation" / "diapos" / "strategie" / ("02-%s.jpg" % lang)).write_bytes(JPEG)
    return site


def textes(slide) -> list:
    """Ce qu'une diapositive écrit, sans le numéro de diapositive (son champ se lit « ‹#› »)."""
    return [
        shape.text_frame.text for shape in slide.shapes if shape.has_text_frame and shape.text_frame.text and shape.text_frame.text != "‹#›"
    ]


def test_the_layouts_of_the_bank_are_recognised_by_their_placeholders(tmp_path: Path):
    prs = powerpoint.open_template(fausse_banque(tmp_path / "modele.potx"))
    assert len(prs.slides) == 0  # the example slide of the template is gone
    found = powerpoint.layouts(prs)
    assert (found.cover.name, found.agenda.name, found.content.name) == ("Cover light", "Section list", "Slide title")
    assert len(powerpoint._rows(found.agenda)) == 8


def test_a_carousel_becomes_slides_of_the_template(tmp_path: Path):
    site = site_avec_diapos(tmp_path)
    template = fausse_banque(tmp_path / "modele.potx")
    data = powerpoint.build(DIAPOS, "fr", site / "presentation" / "diapos", template)
    prs = Presentation(io.BytesIO(data))
    slides = list(prs.slides)
    # cover, two agenda slides (eleven entries, eight lines each), then the eleven slides
    assert len(slides) == 1 + 2 + 11
    assert [s.slide_layout.name for s in slides[:4]] == ["Cover light", "Section list", "Section list", "Slide title"]
    cover = textes(slides[0])
    assert cover[0] == "Une IA Factory" and "IA Factory" in cover
    assert not any("CONFIDENTIAL" in t for t in cover)  # a confidentiality level is never written by the hub
    assert not [s for s in slides[0].shapes if s.is_placeholder and powerpoint._kind(s) == "PICTURE"]
    assert slides[0].notes_slide.notes_text_frame.text == "La vision"  # no place on the cover: in the notes
    agenda = textes(slides[1])
    assert agenda[0] == "Sommaire" and "1" in agenda and "Le constat" in agenda and "Partie 9" in agenda
    assert "Partie 10" in textes(slides[2]) and "9" in textes(slides[2])
    assert "[#]" not in " ".join(textes(slides[2]))  # the unused lines of the second agenda are removed
    drawn = slides[3]
    assert textes(drawn)[:3] == ["Beaucoup d'IA Factory", "Le message clé", "Source : les dépôts"]
    assert [s.shape_type for s in drawn.shapes].count(13) == 1  # the picture of its body (MSO_SHAPE_TYPE.PICTURE)
    assert any(powerpoint._kind(s) == "SLIDE_NUMBER" for s in drawn.shapes if s.is_placeholder)
    assert drawn.notes_slide.notes_text_frame.text == "Dire pourquoi"
    listed = slides[4]
    assert textes(listed) == ["Ce que cela veut dire", "Un\nDeux\nTrois"]  # no empty subtitle nor footnote left
    bullets = listed.shapes[-2].text_frame.paragraphs[0]._p.find(qn("a:pPr"))
    assert bullets.find(qn("a:buChar")) is not None
    english = Presentation(io.BytesIO(powerpoint.build(DIAPOS, "en", site / "presentation" / "diapos", template)))
    assert textes(list(english.slides)[1])[0] == "Agenda"


def test_without_the_bank_template_the_neutral_one_serves(tmp_path: Path):
    site = site_avec_diapos(tmp_path)
    assert powerpoint.template_file(tmp_path / "rien") is None
    prs = Presentation(io.BytesIO(powerpoint.build(DIAPOS, "en", site / "presentation" / "diapos")))
    assert (prs.slide_width, prs.slide_height) == (12192000, 6858000)
    slides = list(prs.slides)
    assert slides[0].slide_layout.name == "Title Slide" and textes(slides[0])[:2] == ["An AI Factory", "The vision"]
    assert textes(slides[1])[0] == "Agenda"  # no agenda layout: a numbered list
    assert "Le message clé" in textes(slides[2])  # no subtitle placeholder: a text box under the title
    ready, said = powerpoint.said(tmp_path / "rien")
    assert ready and "neutral template" in said


def test_the_check_names_the_template_and_its_layouts(tmp_path: Path):
    folder = tmp_path / "branding"
    folder.mkdir()
    fausse_banque(folder / "cib-ppt-template-16x9-basic.potx")
    (folder / "~$cib-ppt-template-16x9-basic.potx").write_bytes(b"lock file of PowerPoint")
    ready, said = powerpoint.said(folder)
    assert ready and said.startswith("cib-ppt-template-16x9-basic.potx (cover: Cover light; agenda: Section list")
    (folder / "cib-ppt-template-16x9-basic.potx").write_bytes(b"not a zip")
    ready, said = powerpoint.said(folder)
    assert not ready and "cannot be opened" in said


@pytest.fixture()
def settings(tmp_path: Path, monkeypatch) -> Settings:
    url = "sqlite:///%s" % (tmp_path / "hub.db")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert jobs.main(["seed-demo"]) == 0
    nommer_tech(url)  # le tech admin vient de TECH_ADMINS seul (30/11/2026)
    return Settings(tech_admins_raw=TECH, env="dev", database_url=url, secret_key="test", data_dir=str(tmp_path), auth_mode="choose")


@pytest.mark.exigence("EX-152")
def test_the_button_of_a_carousel_downloads_its_powerpoint(tmp_path: Path, settings: Settings, monkeypatch):
    folder = tmp_path / "branding"
    folder.mkdir()
    fausse_banque(folder / "modele.potx")
    monkeypatch.setattr(branding, "BRAND_DIR", folder)
    client = TestClient(create_app(settings, site=site_avec_diapos(tmp_path)))
    client.cookies.set(settings.session_cookie, session_value(settings, "READER"), domain="testserver.local")
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    answer = client.get("/presentation/strategie.pptx?lang=en")
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.presentationml")
    assert "filename*=UTF-8''AI%20strategy%202027.pptx" in answer.headers["content-disposition"]
    prs = Presentation(io.BytesIO(answer.content))
    assert list(prs.slides)[0].slide_layout.name == "Cover light" and textes(list(prs.slides)[1])[0] == "Agenda"
    french = client.get("/presentation/strategie.pptx")  # no ?lang=: the language of the portal
    assert textes(list(Presentation(io.BytesIO(french.content)).slides)[1])[0] == "Sommaire"
    assert client.get("/presentation/inconnu.pptx").status_code == 404
    assert client.get("/presentation/strategie.json").status_code == 404
    assert client.get("/presentation/diapos/strategie.json").status_code == 404  # read by the PowerPoint, never served
    (folder / "modele.potx").write_bytes(b"not a zip")
    broken = client.get("/presentation/strategie.pptx")
    assert broken.status_code == 500 and "ia-project-hub check" in broken.text


PLAN = {
    "version": 1,
    "taille": [13.333, 7.5],
    "pictos": {"usine": '<path d="M-18 16V-4l10 6v-6l10 6V-14h8v30z"/>'},
    "fr": [
        {
            "titre": {
                "x": 0.6,
                "y": 0.62,
                "w": 12.13,
                "h": 0.75,
                "txt": {"p": [{"r": [{"t": "natif fr", "s": 28, "c": "#15211B", "mj": True}]}]},
            },
            "formes": [
                {
                    "k": "forme",
                    "f": "rrect",
                    "x": 1,
                    "y": 2,
                    "w": 3,
                    "h": 1,
                    "adj": [0.1],
                    "fond": "#00915A",
                    "trait": "#00623D",
                    "ep": 1,
                    "tir": True,
                    "txt": {"ancre": "m", "p": [{"al": "c", "r": [{"t": "Cadre", "s": 12, "c": "#FFFFFF", "b": True}]}]},
                },
                {
                    "k": "texte",
                    "x": 1,
                    "y": 4,
                    "w": 3,
                    "h": 0.5,
                    "txt": {"wrap": False, "p": [{"il": 1.1, "r": [{"t": "Texte", "s": 10, "c": "#15211B", "maj": True}]}]},
                },
                {"k": "trait", "x1": 1, "y1": 5, "x2": 4, "y2": 5, "c": "#00915A", "ep": 2, "pointe": True},
                {"k": "libre", "pts": [[5, 5], [6, 6], [7, 5]], "c": "#00915A", "ep": 5},
                {"k": "picto", "nom": "usine", "c": "#FFFFFF", "x": 8, "y": 2, "w": 0.5},
                {"k": "picto", "nom": "usine", "c": "#FFFFFF", "x": 9, "y": 2, "w": 0.5},
                {"k": "forme", "f": "diamond", "x": 10, "y": 2, "w": 0.3, "h": 0.3, "fond": "#E87722"},
                {"k": "forme", "f": "triangle", "x": 11, "y": 2, "w": 0.3, "h": 0.3, "fond": "#8B4A1C"},
            ],
        }
    ],
}
PLAN["en"] = [
    {
        "titre": {"x": 0.6, "y": 0.62, "w": 12.13, "h": 0.75, "txt": {"p": [{"r": [{"t": "native en", "s": 28, "c": "#15211B"}]}]}},
        "formes": [],
    }
]


@pytest.mark.exigence("EX-152")
def test_the_editable_powerpoint_of_a_carousel_is_drawn_from_its_plan(tmp_path: Path, settings: Settings):
    """Bruno, 02/12/2026 : le PowerPoint fait d'images est à réparer, et le .pptx recopié « méga lourd » ; celui en
    formes natives est assemblé au clic depuis le plan de make strategie-pptx, recopié par la relève."""
    site = site_avec_diapos(tmp_path)
    (site / "presentation" / "diapos" / "strategie-plan.json").write_text(json.dumps(PLAN), encoding="utf-8")
    client = TestClient(create_app(settings, site=site))
    client.cookies.set(settings.session_cookie, session_value(settings, "READER"), domain="testserver.local")
    client.cookies.set(langue.COOKIE, "fr", domain="testserver.local")
    answer = client.get("/presentation/strategie.pptx?lang=en")
    assert answer.status_code == 200
    assert "filename*=UTF-8''AI%20strategy%202027.pptx" in answer.headers["content-disposition"]
    assert textes(list(Presentation(io.BytesIO(answer.content)).slides)[0]) == ["native en"]
    french = client.get("/presentation/strategie.pptx").content
    slide = list(Presentation(io.BytesIO(french)).slides)[0]
    assert slide.shapes.title.text == "natif fr" and slide.slide_layout.name == "Title Only"
    assert {"Cadre", "Texte"} <= set(textes(slide))  # capitals: written by the plan
    kinds = {f.auto_shape_type for f in slide.shapes if f.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE}
    assert {MSO_SHAPE.DIAMOND, MSO_SHAPE.ISOSCELES_TRIANGLE} <= kinds  # the gates and the shared blocks (07/12/2026)
    parts = zipfile.ZipFile(io.BytesIO(french)).namelist()
    assert len([p for p in parts if p.endswith(".svg")]) == 1  # the same pictogram twice: one SVG
    assert b"svgBlip" in zipfile.ZipFile(io.BytesIO(french)).read("ppt/slides/slide1.xml")
    assert client.get("/presentation/diapos/strategie-plan.json").status_code == 404  # only through the button
    assert powerpoint.plan_of(site, "../strategie") is None
    (site / "presentation" / "diapos" / "strategie-plan.json").write_text(json.dumps({**PLAN, "version": 2}), encoding="utf-8")
    assert powerpoint.plan_of(site, "strategie") is None  # a plan this hub cannot read: the PowerPoint of images


@pytest.mark.exigence("EX-200")
def test_the_video_of_the_strategy_opens_from_its_carousel(tmp_path: Path, settings: Settings):
    """Bruno, 02/12/2026 : Ctrl+Shift+B sur Stratégie 2027 ouvre et lance la vidéo, pour une personne connectée."""
    page = (Path(__file__).resolve().parents[1] / "site" / "presentation" / "strategie.html").read_text(encoding="utf-8")
    assert "strategie.mp4" in page and "KeyB" in page and ".play()" in page
    site = site_avec_diapos(tmp_path)
    (site / "presentation" / "strategie.mp4").write_bytes(b"0123456789")
    client = TestClient(create_app(settings, site=site))
    part = client.get("/presentation/strategie.mp4", headers={"Range": "bytes=2-4"})
    assert part.status_code == 206 and part.content == b"234"
    sso = dict(auth_mode="sso", sso_issuer_url="https://sso.example", sso_client_id="hub", sso_client_secret="s")
    closed = TestClient(create_app(dataclasses.replace(settings, **sso), site=site), follow_redirects=False)
    answer = closed.get("/presentation/strategie.mp4")
    assert answer.status_code in (302, 303, 307) and "/sso/login" in answer.headers["location"]


def test_the_check_of_the_hub_has_its_powerpoint_line(settings: Settings, tmp_path: Path, monkeypatch):
    monkeypatch.setattr(branding, "BRAND_DIR", tmp_path / "rien")
    checks = {c.name: c for c in diagnostics.run_checks(settings, site_avec_diapos(tmp_path), model=False)}
    assert "PowerPoint template" not in checks  # not on the Monitoring page
    monkeypatch.setattr(diagnostics, "language_model", lambda *a, **k: diagnostics.Check("Language model", "ok", ""))
    checks = {c.name: c for c in diagnostics.run_checks(settings, site_avec_diapos(tmp_path / "b"))}
    assert checks["PowerPoint template"].state == diagnostics.OK
