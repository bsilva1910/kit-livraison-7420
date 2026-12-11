# Surveillance de la passerelle LLM : plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** savoir quels modèles de la passerelle LLM utilisent nos applications, lever l'alerte dans la Météo quand l'un ne répond plus, et montrer à tous une page Modèles IA pour choisir un modèle.

**Architecture:** bnp-shared 0.38.0 ajoute `models` au rapport `/health/details`. Le hub, dans sa tâche `watching` de 5 minutes, lit `/models` et interroge les modèles utilisés (`passerelle.py`), garde mesures et événements (migration 0040), ouvre et clôt les incidents `modele`, nourrit `vitrine.judged` et une section de la page Météo, et sert `/passerelle`.

**Tech Stack:** Python 3.14, FastAPI, SQLAlchemy, Alembic, Jinja, kit `bnp_ui`, cto-office (doublure sur le poste), pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-passerelle-llm-design.md`

## Global Constraints

- Aucune variable d'environnement nouvelle : la liste des modèles d'une application se passe dans le code.
- Seul `llm.py` importe `cto_office`. Sans `LLM_ENABLED` ou avec la doublure : rien n'est lu, aucune alerte.
- Panne confirmée après **deux lectures de suite** ratées ; rétablie à la première réussie.
- Appel de sonde : 1 token, message fixe, **20 s** au plus, réponse jamais gardée ; embedding et reranker jamais appelés.
- Échantillons gardés **30 jours** ; événements jamais effacés ; migration qui n'ajoute que (`0040`, `down_revision = "0039"`).
- Rien de technique dans une page publique : ni texte d'erreur, ni adresse ; motifs courts `absent`, `lent`, `refus`, `erreur`.
- Deux langues : chaque texte nouveau des gabarits et du code a son anglais dans `langue.EN_TEXTES` (test existant).
- Jamais en ligne (`settings.online_links is not None` : 404, pas d'entrée de menu, pas de lecture).
- Kit UI seul (`hub.css` sans couleur), 0 erreur de `bnp_ui.audit`, nombre de requêtes constant par page.
- Exigences : hub EX-271 à EX-275 ; bnp-shared EX-126.

## Review Focus

- La passerelle lit `/models` mais un modèle utilisé y manque une seule fois : pas d'alerte (test dans la tâche 3).
- Une application ne dit pas `models` (socle d'avant) : elle n'est jamais Perturbée à cause d'un modèle (tâche 4).
- Le hub sans `LLM_ENABLED` : la Météo dit « État inconnu » pour les modèles, aucune application Perturbée, aucun incident (tâche 4).
- Deux applications utilisent le même modèle : un seul appel par lecture, un seul incident (tâche 3).
- Un nom de modèle arbitraire venu d'un rapport (`<script>`, 500 caractères) : échappé, coupé à 200 (tâche 3).

---

### Task 1: bnp-shared 0.38.0, `models` dans `/health/details`

**Files:**
- Modify: `../bnp-shared/bnp_shared/monitoring.py` (`report`)
- Modify: `../bnp-shared/pyproject.toml`, `bnp_shared/__init__.py` (0.38.0), `CHANGELOG.md`, `docs/exigences.md` (EX-126, section « Support de production (APS) »)
- Test: `../bnp-shared/tests/test_monitoring.py`

**Interfaces:**
- Produces: `report(settings, version, checks, connectors, sources, now, models: Optional[Callable[[], Sequence[Tuple[str, str]]]] = None)` ; clé `"models": [{"name": str, "usage": str}]`, présente seulement quand `settings.llm_enabled` est vrai (attribut lu par `getattr(settings, "llm_enabled", False)` : CoreSettings ne le porte pas toujours). Ligne `("<LLM_CIB_MODEL>", "default")` d'abord si la variable d'environnement est remplie, puis celles de `models()`, sans doublon (nom, usage), noms coupés à 200.

- [ ] **Step 1: tests** `test_les_modeles_utilises_sont_dans_les_details` (LLM allumé, `LLM_CIB_MODEL=gemma-4-31b-ITG`, `models=lambda: [("gpt-oss-120b", "Contract reading")]` → `report["models"] == [{"name": "gemma-4-31b-ITG", "usage": "default"}, {"name": "gpt-oss-120b", "usage": "Contract reading"}]`), `test_pas_de_modeles_quand_le_modele_est_eteint` (clé absente), `test_une_liste_qui_echoue_n_empeche_pas_le_rapport` (`models` lève → rapport rendu, clé `models` limitée à la ligne `default`, un avertissement au journal). Marque `@pytest.mark.exigence("EX-126")`.
- [ ] **Step 2:** `uv run -p 3.14 pytest tests/test_monitoring.py -k modeles -v` → FAIL.
- [ ] **Step 3:** implémenter dans `report`.
- [ ] **Step 4:** `make check` dans `../bnp-shared` → vert.
- [ ] **Step 5:** commit `0.38.0 : les modèles utilisés dans les détails (EX-126)`, étiquette `v0.38.0`.

### Task 2: le socle dans le hub et ses propres modèles

**Files:**
- Modify: `libs/shared/bnp_shared/` (par `python -m bnp_shared.sync .` depuis `../bnp-shared`)
- Modify: `apps/ia_project_hub/ia_project_hub/ui_web/app.py` (route `/health/details`, ~l. 979)
- Test: `tests/test_passerelle.py` (nouveau)

**Interfaces:**
- Produces: le rapport du hub porte `models` quand `LLM_ENABLED` (son seul modèle, `LLM_CIB_MODEL`, usage `default`).

- [ ] **Step 1:** test `test_le_hub_dit_son_modele_dans_ses_details` (EX-271) : `LLM_ENABLED=true`, `LLM_CIB_MODEL=llama3.3-70b` dans l'environnement du test, GET `/health/details` au jeton → `models == [{"name": "llama3.3-70b", "usage": "default"}]`.
- [ ] **Step 2:** échec, puis recopie du socle et appel de `report` inchangé (la ligne `default` suffit au hub).
- [ ] **Step 3:** `make check` → vert ; commit `bnp-shared 0.38.0 recopié`.

### Task 3: `passerelle.py`, migration 0040, la lecture toutes les 5 minutes

**Files:**
- Create: `apps/ia_project_hub/ia_project_hub/passerelle.py`, `migrations/versions/0040_passerelle.py`
- Modify: `models.py` (`LlmModel`, `LlmSample`, `LlmEvent`), `llm.py` (`probe`), `ui_web/app.py` (`read_healths` garde les modèles de chaque application, `watching` appelle `read_gateway`, `create_app(..., gateway: Optional[passerelle.Gateway] = None)`)
- Test: `tests/test_passerelle.py`

**Interfaces:**
- Produces, `llm.py` : `async def probe(model: str) -> None` (ModelManager.set_model puis `call_llm("Answer with one word.", "ping", timeout=20)` ; lève en cas d'échec).
- Produces, `models.py` : `hub_llm_models` (`name` String(200) clé, `first_seen`, `last_seen`, `gone_at` nullable, `kind` String(20) défaut "", `uses` Text défaut "[]" (JSON des clés de cas d'usage), `context` Integer nullable, `score` Float nullable, `note` Text défaut "", `changed_by` String(200) défaut "", `changed_at` nullable) ; `hub_llm_samples` (`id`, `taken_at` indexé, `model` String(200) défaut "" = `/models`, `ok` Boolean, `ms` Integer nullable, `reason` String(20) défaut "") ; `hub_llm_events` (`id`, `model`, `what` `arrive|retire|revient`, `at`).
- Produces, `passerelle.py` :
  - `KINDS = ("conversation", "embedding", "rerank", "ocr")`, `USES = ("conversation", "resume", "extraction", "classification", "raisonnement", "code", "ocr", "embedding", "rerank", "traduction")` (libellés français dans `USE_LABELS`, anglais dans `EN_TEXTES`).
  - `Gateway = Tuple[Callable[[], Awaitable[List[str]]], Callable[[str], Awaitable[None]]]` (liste, sonde ; défaut `(llm.available_models, llm.probe)`).
  - `def size_of(name: str) -> Optional[float]` (`(\d+(?:\.\d+)?)b` sans casse, dernier nombre avant `b` séparé par `-` : `gemma-4-31b-ITG` → 31.0, `llama3.1-8b` → 8.0, `bge-m3` → None).
  - `def silent(name: str, kind: str) -> bool` (pas d'appel : `kind` embedding ou rerank, sinon nom contenant `bge-`, `e5-`, `embedding`, `reranker`).
  - `def used(reports: Mapping[str, Mapping[str, object]]) -> Dict[str, List[str]]` (modèle → clés des applications ; noms coupés à 200 ; rapport sans `models` ignoré).
  - `async def read(db, used: Mapping[str, List[str]], now: datetime, gateway: Gateway) -> Reading` : un échantillon `/models` (ms), un par modèle utilisé non silencieux (en parallèle, `asyncio.wait_for(..., 20)`), lent au-delà de `vitrine.SLOW_MS` (`ok` vrai, `reason="lent"`), événements arrivé / retiré / revenu d'après l'écart avec `hub_llm_models`, purge des échantillons de plus de 30 jours.
  - `@dataclass Reading: at, listed_ok: bool, models: List[str], down: Dict[str, str]` (modèle utilisé → motif `absent|refus|erreur`, **confirmé** : le même modèle en panne à l'échantillon précédent aussi).
  - `def incidents_of(db, reading: Reading, used, now) -> None` : un incident `kind="modele"`, `key="modele:<nom>"`, `env="prod"`, `cause="injoignable"` pour chaque modèle de `down` sans incident ouvert, `detail` = applications ; clos (`ended_at`, `closed_by="IA Hub"`) ceux qui n'y sont plus ; passerelle muette confirmée = `key="modele:*"`.
- Consumes: `vitrine.SLOW_MS`, `Incident`.

- [ ] **Step 1: tests** (EX-272) : `test_taille_lue_dans_le_nom` (les trois exemples ci-dessus), `test_un_modele_absent_une_fois_n_est_pas_en_panne` puis `..._deux_fois_l_est`, `test_un_meme_modele_de_deux_applis_est_appele_une_fois` (sonde imitée qui compte), `test_embedding_jamais_appele`, `test_arrivee_retrait_et_retour_sont_journalises`, `test_incident_ouvert_puis_clos`, `test_echantillons_de_plus_de_30_jours_retires`, `test_nom_de_modele_coupe_a_200`, `test_sans_llm_rien_n_est_lu` (`settings.llm_enabled` faux : `watching` n'appelle pas la passerelle, aucune table écrite).
- [ ] **Step 2:** `.venv/bin/pytest tests/test_passerelle.py -v` → FAIL.
- [ ] **Step 3:** migration, modèles, `passerelle.py`, `llm.probe`, branchement dans `watching` (après `read_healths`, avant `read_machine`, seulement si `settings.llm_enabled and llm.library() not in (llm.ABSENT, llm.STANDIN) and settings.online_links is None` ; la sonde imitée des tests passe par `gateway`, qui lève ce verrou).
- [ ] **Step 4:** `.venv/bin/pytest tests/test_passerelle.py tests/test_schema.py -v` → PASS.
- [ ] **Step 5:** commit.

### Task 4: l'alerte et la section Modèles IA de la Météo

**Files:**
- Modify: `vitrine.py` (`Health.models_down: Tuple[str, ...] = ()`, `judged` raison `modele`, `ORDER` inchangé), `ui_web/app.py` (`read_healths` pose `models_down` d'après le dernier `Reading` ; `cto_weather` passe `modeles`), `ui_web/templates/portail_meteo.html` (texte de la raison `modele`, macro `prevision_modele`), `ui_web/templates/portail_meteo_page.html` (section entre applications et serveur), `langue.py`
- Test: `tests/test_meteo_modeles.py` (nouveau)

**Interfaces:**
- Consumes: `passerelle.Reading`, `passerelle.used`.
- Produces: `passerelle.weather_of(db, reading: Optional[Reading], used, now) -> Dict[str, object]` : `{"passerelle": {"etat", "ms"}, "modeles": [{"nom", "etat", "ms", "depuis", "applis": [noms], "jours": [...]}], "autres": int}` ; `etat` parmi `vitrine.AVAILABLE`, `vitrine.LIGHT` (lent), `vitrine.DOWN` (confirmé), `vitrine.UNKNOWN` (rien lu) ; `jours` par `vitrine.days_before` sur la clé `modele:<nom>`.
- Raison `("modele", n)` dans `judged` : n = nombre de modèles en panne de l'application ; l'état passe à `DISTURBED`. Texte : « Le modèle IA ne répond plus » / « %d modèles IA ne répondent plus ». Passerelle muette confirmée : tous les modèles utilisés en panne.
- `vitrine.sky_of` reçoit les états des modèles ajoutés aux comptes (`cto_weather`).

- [ ] **Step 1: tests** (EX-273, EX-274) : `test_un_modele_en_panne_perturbe_l_application`, `test_une_application_sans_models_n_est_pas_touchee`, `test_hub_sans_llm_modeles_en_etat_inconnu_et_aucune_appli_perturbee`, `test_section_modeles_ia_sur_la_page_meteo` (nom, badge, applications, lien `/passerelle`), `test_la_page_meteo_ne_dit_aucune_cause_technique` (le motif `refus` ne paraît pas), `test_le_ciel_compte_les_modeles`.
- [ ] **Step 2:** FAIL ; **Step 3:** implémenter ; **Step 4:** `.venv/bin/pytest tests/test_meteo_modeles.py tests/test_meteo_portail.py tests/test_meteo_serveur.py -v` → PASS.
- [ ] **Step 5:** commit.

### Task 5: la page Modèles IA et les fiches

**Files:**
- Create: `ui_web/templates/passerelle.html`, `ui_web/templates/passerelle_fiche.html` (fenêtre du kit)
- Modify: `passerelle.py` (`catalogue`, `save_card`), `ui_web/app.py` (routes, entrée de menu), `langue.py`, `tests/test_query_budget.py` (`/passerelle` dans `PAGES`)
- Test: `tests/test_passerelle_page.py` (nouveau)

**Interfaces:**
- Produces: `GET /passerelle` (toute personne connectée ; 404 en ligne ; avec le SSO, sans connexion → `/sso/login`) ; `POST /passerelle/<nom>` (tech admin, jeton CSRF ; 403 sinon) ; `passerelle.catalogue(db, used, now) -> Dict[str, object]` (tuiles, lignes, retirés, courbes `machine.curve` 24 h et 7 j des modèles utilisés, journal des 30 derniers événements) en **trois requêtes au plus** ; `passerelle.save_card(db, name, form, user, now)` (`AdminError` : modèle inconnu, type hors `KINDS`, cas d'usage hors `USES`, contexte non entier positif, note hors 0 à 100).
- Entrée « Modèles IA » posée par l'application dans l'en-tête de chaque page servie à une personne connectée, à côté de `<!--hub:admin-->` (même mécanisme qu'`admin_entry`, fonction `models_entry(lang, active)`), absente en ligne.
- Tableau : grille du kit `data-datagrid`, colonnes Modèle, Type, Cas d'usage, Contexte, Taille (`size_of`), Note, Latence 24 h (médiane, « non appelé » pour un silencieux, « non lu » sans lecture), Utilisé par, Présent depuis ; filtre de cas d'usage en radios CSS (comme `.exig-filtre`) ; champ inconnu « non renseigné ».

- [ ] **Step 1: tests** (EX-275) : `test_la_page_est_ouverte_a_un_lecteur`, `test_seul_le_tech_admin_modifie_une_fiche` (403 PO), `test_fiche_enregistree_et_relue`, `test_fiche_refusee_pour_un_cas_d_usage_inconnu`, `test_taille_affichee_et_non_renseigne`, `test_page_absente_en_ligne` (404, pas d'entrée de menu), `test_entree_de_menu_pour_une_personne_connectee`.
- [ ] **Step 2:** FAIL ; **Step 3:** implémenter ; **Step 4:** `.venv/bin/pytest tests/test_passerelle_page.py tests/test_query_budget.py tests/test_style.py -v` → PASS.
- [ ] **Step 5:** commit.

### Task 6: exigences, notes et contrôle complet

**Files:**
- Modify: `docs/exigences.md` (EX-271 à EX-275), `CLAUDE.md` (section « La passerelle LLM (07/12/2026) »), `README.md` si un réglage est cité
- Test: `make check`

- [ ] **Step 1:** écrire les cinq exigences (personas existants : Tech admin, Tous les utilisateurs, Support de production), la section de `CLAUDE.md` (décisions de la conception, limites : embeddings non appelés, couverture d'une application à sa prochaine livraison du socle).
- [ ] **Step 2:** `make check` → ruff, mypy, tests et couverture 90 % verts ; `uvx ruff@0.16.0 format --check .` vert.
- [ ] **Step 3:** contrôle des écrans aux largeurs 1440, 1280, 1024 (`/passerelle`, `/portal/meteo`) avec un modèle imité (`create_app(..., gateway=...)`).
- [ ] **Step 4:** commit.
