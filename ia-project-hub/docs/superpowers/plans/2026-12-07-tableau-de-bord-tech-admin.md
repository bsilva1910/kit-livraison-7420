# Tableau de bord Tech admin — plan de réalisation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une page `/admin` « Tableau de bord » pour le tech admin (à traiter, tuiles macro, prod en direct heure par
heure, serveur, releases, désynchro, accès refusés) et le menu Tech admin rangé par familles.

**Architecture :** deux relevés de plus dans la tâche `watching` de `create_app` (accès refusés lus dans les journaux,
météo de chaque application en prod), chacun dans son module Python pur avec sa table ; un module `tableau_de_bord.py`
qui assemble les données de la page ; ses routes dans `ui_web/tableau_de_bord_page.py` (`register`, comme
`pages_portail.py`), ce que `create_app` garde pour lui (`read_fleet`, `synced`, `running_of`) étant prêté.

**Tech Stack :** Python 3.14, FastAPI, Jinja2, SQLAlchemy 2, Alembic, pytest ; kit UI `bnp_ui`.

**Spec :** `docs/superpowers/specs/2026-12-07-tableau-de-bord-tech-admin-design.md` (et la maquette Claude Design qu'elle
cite). Les deux se lisent ensemble.

## Global Constraints

- Tech admin seul (`user.is_tech_admin`, faux quand il agit en PO ou lecteur) ; jamais en ligne (`settings.online_links is not None` → 404).
- Kit UI seulement ; `hub.css` n'ajoute que des classes du portail sur les jetons ; 0 erreur, 0 avertissement de `bnp_ui.audit` (`tests/test_style.py`). Skill `ui-quality` à l'écriture des gabarits.
- Textes en français dans le code et les gabarits, anglais dans `EN_TEXTES` de `langue.py` (le test des langues refuse un texte sans anglais).
- Migrations : n'ajoutent que des tables (`tests/test_schema.py`) : `0041` (accès refusés), `0042` (météo par heure).
- Aucune variable d'environnement nouvelle.
- Ce qui n'est pas lu s'affiche « non lu », jamais 0.
- Nombre de requêtes plat : `/admin` ajouté à `PAGES` de `tests/test_query_budget.py`.
- Dates naïves à l'heure de Paris (le conteneur a `TZ`), comme `hub_machine_samples`.
- Exigences nouvelles dans `docs/exigences.md` : EX-277 à EX-283 (persona tech admin), tests marqués `@pytest.mark.exigence`.
- `make check` (ruff 0.16.0 format et check, mypy, tests, couverture 90 %) vert avant chaque commit.

## Review Focus

1. Une application dont `/health/logs` répond 404 ou un autre jeton : nommée « non lue » sous les accès refusés, jamais comptée 0 (test dans la tâche 1).
2. Le hub redémarré à 10 h : les heures 0 h à 9 h sans relevé sont « non lue », pas vertes (tâche 2).
3. Les mêmes lignes de journal relues au passage suivant : aucune tentative comptée deux fois ; deux tentatives à la même seconde comptent deux (tâche 1).
4. Le tech admin qui agit en PO, un PO, un lecteur, ou le hub en ligne : `/admin` répond 404 (tâche 4).
5. Aucune application en prod, aucune release, aucun refus : la page s'affiche, chaque bloc dit qu'il est vide (tâche 4).

---

### Task 1 : les accès refusés relus dans les journaux

**Files :**
- Create : `apps/ia_project_hub/ia_project_hub/refus.py`
- Create : `migrations/versions/0041_acces_refuses.py`
- Modify : `apps/ia_project_hub/ia_project_hub/models.py` (classe `AccessRefusal` après `MachineSample`)
- Modify : `apps/ia_project_hub/ia_project_hub/ui_web/app.py` (`read_refusals`, appelé dans `watching` après `read_healths`)
- Test : `tests/test_tableau_de_bord.py`

**Interfaces :**
- Produces :
  - `AccessRefusal` (table `hub_access_refusals`) : `id`, `project: str`, `env: str`, `at: datetime` (indexé), `rank: int`, `uid: str`, `login: str`, `name: str`, `why: str` ; `UniqueConstraint(project, env, at, uid, rank)`.
  - `refus.KEPT_DAYS = 30`
  - `refus.Refusal` (dataclass figée : `project, env, at, rank, uid, login, name, why`)
  - `refus.parsed(project: str, env: str, lines: Sequence[str]) -> List[Refusal]` : les entrées INFO de `bnp_shared.logs.entries(lines)` dont le message est celui de `logs.no_rights` ; `rank` = rang parmi les refus du même horodatage ; UID `none` → `""`.
  - `refus.record(db: Session, found: Sequence[Refusal]) -> int` : ajoute celles qui ne sont pas déjà en base (une requête de lecture), rend le nombre ajouté.
  - `refus.purge(db: Session, now: datetime) -> None`
  - `refus.Line` (dataclass : `project, env, uid, login, name, why, count: int, last: datetime`)
  - `refus.recent(db: Session, now: datetime, days: int = 7, shown: int = 20) -> List[Line]` : groupées par projet, env, UID ; la plus récente d'abord.
  - `refus.Counts` (dataclass : `today: int, week: int, people: int`) et `refus.counts(db: Session, now: datetime, env: str = "prod") -> Counts`
  - `app.state.refusals_unread: Dict[str, str]` : nom de l'application et environnement (« GovCo (prod) ») → pourquoi ses logs ne sont pas lus (le `problem` de `RemoteLogs`).

- [ ] **Step 1 : tests qui échouent** dans `tests/test_tableau_de_bord.py`

```python
LIGNE = "2026-12-07 14:12:03,120 INFO govco.access Came without rights: Jean Test (UID a12345, user name JTEST) - nobody declared"


@pytest.mark.exigence("EX-281")
def test_un_refus_du_journal_est_reconnu():
    [r] = refus.parsed("govco", "prod", [LIGNE])
    assert (r.uid, r.login, r.name, r.why, r.rank) == ("a12345", "JTEST", "Jean Test", "nobody declared", 0)


@pytest.mark.exigence("EX-281")
def test_relire_les_memes_lignes_ne_double_rien_et_deux_a_la_meme_seconde_comptent_deux(db):
    lignes = [LIGNE, LIGNE]
    assert refus.record(db, refus.parsed("govco", "prod", lignes)) == 2
    assert refus.record(db, refus.parsed("govco", "prod", lignes)) == 0
    assert refus.counts(db, datetime(2026, 12, 7, 15)).today == 2


@pytest.mark.exigence("EX-281")
def test_les_comptes_de_la_tuile_ne_parlent_que_de_la_prod(db): ...  # un refus en dev, un en prod : today == 1


@pytest.mark.exigence("EX-281")
def test_une_application_sans_logs_est_dite_non_lue(
    tmp_path,
): ...  # logs_reader imité qui rend RemoteLogs(problem="no logs in this version of the application") : app.state.refusals_unread la nomme


def test_le_journal_du_hub_n_est_pas_relu(tmp_path): ...  # aucune cible de projet "hub" passée au logs_reader
```

Le format exact de la ligne de journal se prend sur le formateur de `bnp_shared.logs` (ce que `logs.entries` relit) ; la fixture `db` sur le modèle de `tests/test_meteo_serveur.py`.

- [ ] **Step 2 :** `uv run pytest tests/test_tableau_de_bord.py -k refus -v` → FAIL (`refus` absent).
- [ ] **Step 3 :** modèle, migration `0041` (`down_revision = "0040"`, une table, son index sur `at`), `refus.py`, puis `read_refusals()` dans `create_app` : cibles `flotte.targets(...)` sans le projet `hub`, `logs_reader(target.url, settings.monitoring_token)` en parallèle (pool de threads comme `app.py:2694`), base lue puis transaction close pendant les appels, puis une écriture courte (`record`, `purge`) ; rien sans `MONITORING_TOKEN`, et jamais en ligne.
- [ ] **Step 4 :** `uv run pytest tests/test_tableau_de_bord.py tests/test_schema.py -v` → PASS.
- [ ] **Step 5 :** commit « Tableau de bord : les accès refusés relus dans les journaux (EX-281) ».

### Task 2 : la météo de chaque heure

**Files :**
- Create : `apps/ia_project_hub/ia_project_hub/meteo_heures.py`
- Create : `migrations/versions/0042_meteo_heures.py`
- Modify : `models.py` (classe `WeatherSample`), `ui_web/app.py` (`sample_weather`, dans `watching` après `read_healths`)
- Test : `tests/test_tableau_de_bord.py`

**Interfaces :**
- Produces :
  - `WeatherSample` (table `hub_weather_samples`) : `id`, `taken_at: datetime` (indexé), `project: str`, `state: str`, `ms: Optional[int]`, `errors: Optional[int]`.
  - `meteo_heures.KEPT_DAYS = 7`
  - `meteo_heures.NOT_READ, TO_COME = "non-lue", "a-venir"`
  - `meteo_heures.WORST = (vitrine.DOWN, vitrine.DISTURBED, vitrine.UNKNOWN, vitrine.LIGHT, vitrine.AVAILABLE)` (du pire au meilleur)
  - `meteo_heures.take(db: Session, states: Mapping[str, Tuple[str, Optional[int], Optional[int]]], now: datetime) -> None` (projet → état, ms, erreurs)
  - `meteo_heures.purge(db: Session, now: datetime) -> None`
  - `meteo_heures.day(db: Session, now: datetime) -> Dict[str, List[str]]` : par projet, 24 états de 0 h à 23 h ; une requête pour tous.

- [ ] **Step 1 : tests qui échouent**

```python
@pytest.mark.exigence("EX-280")
def test_l_heure_prend_le_pire_etat_de_ses_releves(db):
    take(db, {"govco": ("disponible", 120, 0)}, datetime(2026, 12, 7, 10, 5))
    take(db, {"govco": ("perturbee", 1300, 12)}, datetime(2026, 12, 7, 10, 40))
    assert day(db, datetime(2026, 12, 7, 11, 2))["govco"][10] == "perturbee"


@pytest.mark.exigence("EX-280")
def test_une_heure_passee_sans_releve_est_non_lue_et_l_avenir_a_venir(db):
    take(db, {"govco": ("disponible", 120, 0)}, datetime(2026, 12, 7, 10, 5))
    heures = day(db, datetime(2026, 12, 7, 10, 30))["govco"]
    assert heures[9] == "non-lue" and heures[10] == "disponible" and heures[11] == "a-venir"


def test_les_releves_de_plus_de_sept_jours_partent(db): ...
```

- [ ] **Step 2 :** `uv run pytest tests/test_tableau_de_bord.py -k heure -v` → FAIL.
- [ ] **Step 3 :** modèle, migration `0042` (`down_revision = "0041"`), module ; `sample_weather()` dans `create_app` calcule l'état de chaque application en prod comme `portal_apps` (`vitrine.shown`, `states.of`, `vitrine.weather` avec `incidents.under_way` et `healths`), prend `ms` de la lecture et `errors` de `healths`, puis `take` et `purge`. L'heure en cours sans relevé est `a-venir`.
- [ ] **Step 4 :** tests → PASS.
- [ ] **Step 5 :** commit « Tableau de bord : la météo de chaque heure (EX-280) ».

### Task 3 : les données du tableau de bord

**Files :**
- Create : `apps/ia_project_hub/ia_project_hub/tableau_de_bord.py`
- Test : `tests/test_tableau_de_bord.py`

**Interfaces :**
- Consumes : `refus.counts`, `refus.recent`, `meteo_heures.day` ; `access.people`, `access.unknown_sign_ins`, `incidents.under_way`, `releases.waiting`, `machine.sky` et le dernier `MachineSample`.
- Produces :
  - `tableau_de_bord.Todo` (dataclass : `label: str, count: int, tone: str, href: str`) ; tons du kit `danger|warning|neutral`.
  - `tableau_de_bord.AccessTile` (`authorised: int, by_role: Dict[str, int], seen_today: Optional[int]`) : `seen_today` à `None` sans SSO (« non suivi sans SSO »).
  - `tableau_de_bord.ReleaseLine` (`depot, version, env, state, tone, at: datetime, by`) et `latest_releases(db: Session, shown: int = 8) -> List[ReleaseLine]` : l'audit `hub_release_events`, la plus récente activité d'abord, l'état court de la page Release.
  - `tableau_de_bord.Dashboard` (dataclass : `read_at, todo: List[Todo], access: AccessTile, refusals: refus.Counts, unknown_uids: int, releases_week: Dict[str, int], waiting: int, sync: List[Dict[str, object]], live: List[Dict[str, object]], server: Optional[Dict[str, object]], models: Optional[Tuple[int, int]], refused: List[refus.Line], unread: Dict[str, str]`)
  - `tableau_de_bord.build(db: Session, now: datetime, *, sso: bool, tech_admins: Sequence[str], sync: List[Dict[str, object]], live: List[Dict[str, object]], models: Optional[Tuple[int, int]], unread: Mapping[str, str]) -> Dashboard` : `sync` et `live` viennent de la route (lectures du monitoring et de la météo, faites dans `create_app`) ; la fonction ne lit que la base, en requêtes groupées.
  - `todo` dans cet ordre, une entrée seulement si son nombre est > 0 : incidents ouverts (danger, `/admin/incidents`), prod en retard sur le dev (warning, `#desync`), releases en attente (warning, `/admin/releases`), exigences qui bloquent une mise en prod (warning, `/exigences/a-valider` ; somme des `bloquantes` de `sync`), accès refusés du jour en prod (neutral, `#refus`).

- [ ] **Step 1 : tests qui échouent** : `test_a_traiter_ne_montre_que_ce_qui_compte` (base vide → `todo == []` ; un incident ouvert → première entrée, ton `danger`), `test_les_personnes_autorisees_comptent_les_tech_admins_du_reglage`, `test_sans_sso_les_connectes_du_jour_ne_sont_pas_suivis` (`seen_today is None`), `test_dernieres_releases_la_plus_recente_d_abord` (EX-279).
- [ ] **Step 2 :** → FAIL. **Step 3 :** `tableau_de_bord.py`. **Step 4 :** → PASS. **Step 5 :** commit « Tableau de bord : les données (EX-278, EX-279) ».

### Task 4 : la page `/admin`

**Files :**
- Create : `apps/ia_project_hub/ia_project_hub/ui_web/tableau_de_bord_page.py`, `apps/ia_project_hub/ia_project_hub/ui_web/templates/tableau_de_bord.html`
- Modify : `ui_web/app.py` (appel de `register`, entrée `"tableau_de_bord.html": "/admin"` dans la table des gabarits vers leur adresse, l. ~574), `langue.py` (`EN_TEXTES`), `site/assets/hub.css` si une classe manque, `tests/test_query_budget.py` (`/admin` dans `PAGES`)
- Test : `tests/test_tableau_de_bord.py`

**Interfaces :**
- Consumes : `tableau_de_bord.build`, `Dashboard`.
- Produces : `tableau_de_bord_page.Tools` (dataclass prêtée par `create_app` : `screen`, `signed`, `read_fleet`, `synced`, `running_of`, `session`, `gateway_models: Callable[[], Optional[Tuple[int, int]]]`, `unread: Callable[[], Dict[str, str]]`) et `register(app: FastAPI, settings: Settings, site: Path, tools: Tools) -> None`, route `GET /admin`.

- [ ] **Step 1 : tests qui échouent**
  - `test_le_tableau_de_bord_est_au_tech_admin_seul` (EX-277) : 200 pour `TECH` ; 404 pour un PO, un lecteur, `TECH` après `POST /role` en PO, et le hub en ligne.
  - `test_page_vide_sans_erreur` : aucune application, release ni refus → 200, chaque bloc a sa phrase vide (« Aucune release », « Aucun accès refusé sur 7 jours »...).
  - `test_chaque_bloc_mene_a_son_detail` : liens vers `/admin/acces`, `/admin/releases`, `/monitoring.html`, `/portal/meteo`, `/admin/logs`.
  - `test_une_appli_desynchronisee_porte_le_bouton_de_mise_a_niveau` (EX-282) : `synced` imité qui rend une prod en retard → formulaire vers la route de demande en prod existante avec `retour=admin` et `data-confirm` ; bloquée → « Attend la validation du PO ».
  - `test_les_applis_sans_logs_sont_nommees` : « Non lus : GovCo (prod) ».
  - `test_la_page_se_relit_toute_seule` : `data-rafraichir` présent.
  - `test_query_budget` passe avec `/admin`.
- [ ] **Step 2 :** → FAIL.
- [ ] **Step 3 :** route et gabarit, dans l'ordre et avec le contenu de la maquette (bandeau, quatre tuiles, prod en direct avec frise et légende, serveur, dernières releases, désynchro `id="desync"`, accès refusés `id="refus"` avec lien « Déclarer » vers `/admin/acces?uid=<uid>` (paramètre existant de pré-remplissage, sinon l'ajouter) ; lien Logs par application : `/admin/logs?appli=<projet>&env=prod`). `retour=admin` accepté par la route de demande en prod (ramène sur `/admin`). Lecture du monitoring une fois par page (`read_fleet`), comme la page Release. Les textes de la page en anglais dans `EN_TEXTES`.
- [ ] **Step 4 :** `make check` → vert ; `uv run python -m bnp_ui.audit` sans erreur ni avertissement.
- [ ] **Step 5 :** commit « Tableau de bord Tech admin : la page (EX-277, EX-282) ».

### Task 5 : le menu Tech admin rangé

**Files :**
- Modify : `ui_web/app.py` (`admin_entry`, `models_entry`)
- Modify : `docs/exigences.md` (EX-277 à EX-283)
- Test : `tests/test_tableau_de_bord.py`

**Interfaces :**
- Produces : `admin_entry(lang, user, active)` inchangé dans sa signature ; il écrit « Tableau de bord » en tête puis les groupes de la spec (Exploitation, Livraisons, Accès, Pilotage, Portail) sous des intertitres non cliquables (élément non interactif dans `.appbar-menu`, classe du kit si elle existe, sinon `.menu-groupe` dans `hub.css`), chaque entrée sous ses conditions d'aujourd'hui ; un groupe vide n'est pas écrit.

- [ ] **Step 1 : tests qui échouent** (EX-283) : `test_le_menu_commence_par_le_tableau_de_bord_et_range_par_familles` (ordre des intertitres et de leurs entrées) ; `test_en_ligne_il_ne_reste_que_acces_et_portail` ; `test_modeles_ia_une_seule_fois_pour_le_tech_admin` (dans Exploitation, plus dans l'en-tête ; toujours dans l'en-tête pour un lecteur) ; `test_compteurs_sur_incidents_release_et_demandes` (un incident ouvert → badge « 1 » sur Incidents ; 0 → pas de badge).
- [ ] **Step 2 :** → FAIL. **Step 3 :** `admin_entry`, compteurs en une requête chacun, lus seulement pour le tech admin (`test_query_budget` reste plat). **Step 4 :** `make check` → vert.
- [ ] **Step 5 :** les sept lignes EX-277 à EX-283 dans `docs/exigences.md` (persona tech admin, écran « Tableau de bord » / « Menu Tech admin ») ; commit « Menu Tech admin rangé par familles (EX-283) ».

### Task 6 : vérification et notes

**Files :**
- Modify : `CLAUDE.md` (section « Le tableau de bord Tech admin (07/12/2026) », quelques lignes : tables, relevés, page, menu)

- [ ] **Step 1 :** lancer le hub (configuration `hub-local`), ouvrir `/admin` en tech admin : contrôle aux largeurs 1920, 1440, 1280 et 1024 (`caravelio/tools/controle-ecrans.js`), aucune erreur dans la console, capture d'écran comparée à la maquette.
- [ ] **Step 2 :** `python3 ~/IADev/Perso/caravelio/tools/ci-banque.py . --etat /tmp/ci` → vert.
- [ ] **Step 3 :** note dans `CLAUDE.md` ; commit « Tableau de bord Tech admin : notes ».
