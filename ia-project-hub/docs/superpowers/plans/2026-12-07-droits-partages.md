# Droits partagés (socle et hub) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un contrat de droits dans bnp-shared 0.39.0 (rôles, périmètres, routes signées, écran standard) et le hub qui
donne, retire et fait l'onboarding sur toutes les applications de son environnement.

**Architecture:** bnp-shared reste sans framework : `droits.py` donne des fonctions pures `(statut, contenu)` que chaque
application branche sur ses routes, comme `acces.answer` ; le client signé (`droits.call`) sert au hub. Le hub a un
module `droits_apps.py` (lecture du catalogue, écritures en parallèle) et un module d'écrans
`ui_web/droits_apps_page.py`. Les applications (HC Monitoring, GovCo, TPRM, puis les autres) ont **chacune leur plan**,
écrit après celui-ci : ce plan s'arrête au socle et au hub, essayés contre une fausse application.

**Tech Stack:** Python 3.14, FastAPI, Jinja2, SQLAlchemy / PostgreSQL contrat `sql_access`, pytest, kit `bnp_ui`.

**Spec:** `docs/superpowers/specs/2026-12-07-droits-partages-design.md`

## Global Constraints

- Aucune nouvelle variable d'environnement ; `MONITORING_TOKEN` seul.
- Le tech admin ne se donne jamais par ces routes ; il n'est pas dans le catalogue exposé.
- L'UID du SSO est la clé d'une personne.
- Migrations qui n'ajoutent que (table, colonne nullable ou à `server_default`).
- Rien n'est effacé : retirer = `ended_at` ; tout changement dans `<préfixe>_role_history`.
- Aucune valeur de périmètre pré-cochée (Bruno : « pas de pré sélection de pays »).
- Jamais d'UID dans une adresse ; jamais le jeton ni l'e-mail au journal.
- Signature : HMAC-SHA256(`MONITORING_TOKEN`, méthode + "\n" + chemin + "\n" + env + "\n" + temps + "\n" + nonce + "\n" +
  sha256(corps)), écart d'heure 120 s au plus, nonce à usage unique dans la fenêtre.
- Délais : lecture 3 s, écriture 10 s.
- Textes de l'application en anglais (bnp-shared) ; écrans du hub en français avec leur anglais dans `EN_TEXTES`.
- Hub : jamais en ligne (404), `make check` vert, `ruff@0.16.0 format`, budget de requêtes (`tests/test_query_budget.py`).
- Une exigence par comportement, numérotée à la suite (hub : EX-291 et suivantes ; bnp-shared : à la suite de sa liste).

## Review Focus

- **Écriture partielle d'un onboarding** : trois applications cochées, l'une injoignable — les deux autres faites, la
  troisième « injoignable » avec Réessayer, formulaire gardé. Test dans la tâche 8.
- **Signature rejouée ou d'un autre environnement** : même requête envoyée deux fois, ou `X-Hub-Env` = PROD vers une
  application DEV → 401 puis 403. Tests dans la tâche 2.
- **Valeur de périmètre inconnue ou d'une autre dimension** (pays « XX », `region` pour un LOC) → 409 avec raison, rien
  écrit. Test dans la tâche 3.
- **Application au socle d'avant** (`/health/droits/catalogue` en 404) : grisée « pas encore branchée », jamais une
  erreur ni une page qui casse. Test dans la tâche 6.
- **PO qui tente un rôle `admin` ou un projet qui n'est pas le sien** : refusé par le hub avant tout appel, et par
  l'application si l'appel arrive quand même. Tests dans les tâches 3 et 7.

---

## Partie A : bnp-shared 0.39.0 (dépôt `~/IADev/BNP/bnp-shared`)

### Task 1: Le catalogue décrit ses périmètres et le référentiel commun

**Files:**
- Modify: `bnp_shared/access.py` (`RoleCatalog`)
- Create: `bnp_shared/droits.py` (début : `Dimension`, `COMMON`, `catalogue`)
- Create: `bnp_shared/referentiel_regions.json` (liste de TPRM, à faire valider par Bruno avant la livraison)
- Test: `tests/test_droits.py`

**Interfaces:**
- Produces: `Dimension(code: str, label: str, kind: Literal["common","own"], choose: Literal["list","search"], required: bool = True)` ;
  `RoleCatalog.dimensions: Mapping[str, Tuple[Dimension, ...]] = {}`, `RoleCatalog.admin_roles: Tuple[str, ...] = ()` ;
  `droits.COMMON: Mapping[str, Mapping[str, str]]` (`"country"` ISO 3166-1 alpha-2 → nom anglais, `"region"` code → libellé) ;
  `droits.catalogue(catalog, app: str, hidden: Iterable[str]) -> dict` (`{schema: 1, app, roles: [{code, label, admin, dimensions: [{code,label,kind,choose,required}]}]}`, rôles de `hidden` absents — le tech admin).

- [ ] **Step 1: tests** `test_catalogue_sans_dimension` (un `RoleCatalog` d'avant donne des rôles à `dimensions: []`),
  `test_catalogue_cache_le_tech_admin` (`hidden=("tech_admin",)` → absent), `test_dimension_commune_inconnue_refusee`
  (`Dimension("planet", ..., kind="common")` → `ValueError` à la construction du catalogue), `test_pays_iso`
  (`"FR" in COMMON["country"]`, 249 entrées).
- [ ] **Step 2:** `pytest tests/test_droits.py -v` → FAIL (module absent).
- [ ] **Step 3:** implémenter ; `RoleCatalog.__post_init__` contrôle qu'une dimension `common` a son code dans `COMMON` et
  que chaque rôle de `dimensions` et `admin_roles` est dans `labels`.
- [ ] **Step 4:** tests → PASS ; `make check`.
- [ ] **Step 5:** commit « droits : catalogue des périmètres et référentiel commun ».

### Task 2: La signature des écritures

**Files:**
- Modify: `bnp_shared/droits.py`
- Test: `tests/test_droits.py`

**Interfaces:**
- Produces: `droits.sign(token: str, method: str, path: str, env: str, body: bytes, now: float, nonce: str) -> Dict[str, str]`
  (en-têtes `X-Hub-Env`, `X-Hub-Time`, `X-Hub-Nonce`, `X-Hub-Signature`) ;
  `droits.Nonces` (mémoire du processus, `seen(nonce: str, now: float) -> bool`, oublie après 240 s) ;
  `droits.verify(settings, method, path, headers, body, now: float, nonces: Nonces) -> Optional[Tuple[int, str]]`
  (`None` = bon ; `(404, …)` sans jeton réglé, `(401, …)` signature, heure ou nonce, `(403, …)` env ≠ `settings.env`).
- [ ] **Step 1: tests** `test_signature_bonne`, `test_corps_change_401`, `test_heure_ecart_121s_401`,
  `test_nonce_rejoue_401`, `test_autre_environnement_403`, `test_sans_jeton_404`, `test_comparaison_temps_constant`
  (`hmac.compare_digest` utilisé : vérifié par un appel imité).
- [ ] **Step 2:** FAIL. **Step 3:** implémenter (env comparé en capitales). **Step 4:** PASS. **Step 5:** commit.

### Task 3: Les réponses des routes et le magasin

**Files:**
- Modify: `bnp_shared/droits.py`
- Test: `tests/test_droits.py`

**Interfaces:**
- Consumes: `verify`, `catalogue`, `COMMON` (tâches 1-2) ; `monitoring.token_ok`.
- Produces:
  - `Holding(uid, name, email, active: bool, role, perimeter: Dict[str, List[str]], granted_by, granted_at: Optional[datetime], ended_at: Optional[datetime])` ;
  - `By(uid: str, name: str, as_: Literal["tech_admin","po"])` ;
  - `Store` (Protocol) : `values(dimension: str, q: str) -> List[Tuple[str, str]]`, `holders() -> List[Holding]`,
    `holding(uid: str) -> List[Holding]`, `grant(uid, name, email, role, perimeter, by: By) -> Holding`, `revoke(uid, role, by: By) -> None` ;
  - `droits.PATHS` : `catalogue`, `valeurs`, `personnes`, `personne`, `attribuer`, `retirer` sous `/health/droits/` ;
  - `droits.answer(settings, catalog, app, hidden, store, tech_admins: Iterable[str], method, path, query: Mapping[str,str], headers, body, now, nonces) -> Tuple[int, dict]`
    — lit au jeton (`token_ok`) ou écrit à la signature ; contrôle **avant** `store` : rôle connu et non caché, dimensions
    du rôle seulement, `required` remplies, valeurs `common` dans `COMMON`, `by.as_ = "tech_admin"` ⇒ `by.uid` dans
    `tech_admins`, `by.as_ = "po"` ⇒ rôle non `admin` ; `AccessError` du magasin → 409 `{ok: false, reason}` ;
    toute autre exception → 503 sans détail ; corps > 8 Ko → 400 ; `q` de moins de 2 caractères en `search` → `{values: []}` ;
    au plus 300 (`list`) / 30 (`search`) valeurs ; `personnes` = droits actifs puis terminés depuis 90 jours au plus ; chaque écriture et chaque refus au logger `bnp_shared.droits` (« Rights
    changed via IA Project Hub by … »), sans e-mail.
- [ ] **Step 1: tests** avec un `FakeStore` en mémoire : `test_attribuer_ok`, `test_pays_inconnu_409_rien_ecrit`,
  `test_dimension_d_un_autre_role_409`, `test_dimension_requise_vide_409`, `test_po_role_admin_403`,
  `test_tech_admin_pas_dans_TECH_ADMINS_403`, `test_raison_du_magasin_409`, `test_magasin_en_panne_503_sans_detail`,
  `test_personne_uid_dans_le_corps`, `test_valeurs_recherche_2_caracteres`, `test_journal_sans_email` (caplog).
- [ ] **Step 2:** FAIL. **Step 3:** implémenter. **Step 4:** PASS. **Step 5:** commit.

### Task 4: Retirer, rendre et l'historique dans `Directory` et `sql_access.People`

**Files:**
- Modify: `bnp_shared/access_orm.py`, `bnp_shared/sql_access.py`
- Test: `tests/test_access.py`, `tests/test_postgres.py` (contrat `sql_access`)

**Interfaces:**
- Produces: `RoleMixin.ended_at: Optional[datetime]` (nullable) ; `HistoryMixin` (`id, login, role, perimeter TEXT JSON, action ∈ {grant, change, revoke}, by_uid, by_as, at`) ;
  `Directory(person, role, catalog, history=None)` ; `People(catalog, people, roles, history="")` et `People.ddl_droits() -> str`
  (l'`ALTER TABLE … ADD COLUMN ended_at` et la table d'historique, à recopier dans une migration de l'application) ;
  `revoke(session|work, login, role, *, at, by, by_as) -> bool` ; `declare(..., by_as="")` rouvre une ligne terminée
  (`ended_at = NULL`, `granted_by`/`granted_at` réécrits) et écrit l'historique ; `member`, `sign_in_choices` ignorent
  les lignes terminées ; la personne devient inactive quand son dernier rôle est terminé ;
  `droits.RoleStore(directory_ou_people, database, at: Callable[[], datetime])` : `Store` par défaut pour les rôles sans périmètre.
- [ ] **Step 1: tests** `test_retirer_termine_sans_effacer`, `test_rendre_rouvre_la_ligne`, `test_historique_trois_lignes`
  (donner, retirer, rendre), `test_dernier_role_rend_inactif`, `test_member_ignore_termine`, les mêmes sur `People`
  (PostgreSQL de test, sautés sans lui comme les autres), `test_rolestore_refuse_un_perimetre`.
- [ ] **Step 2:** FAIL. **Step 3:** implémenter. **Step 4:** PASS. **Step 5:** commit.

### Task 5: Le client du hub, l'écran standard, la version

**Files:**
- Modify: `bnp_shared/droits.py` ; `bnp_shared/__init__.py` (`__version__ = "0.39.0"`) ; `CHANGELOG.md` ; `docs/exigences.md`
- Create: `~/IADev/BNP/bnp-ui/bnp_ui/templates/bnp_ui/droits.html` (macro `people_screen(catalogue, holders, holding, values_url, csrf)` : grille, fiche, donner / retirer, un champ par dimension, cases pour `list`, recherche à puces pour `search`, aucune case cochée d'office)
- Test: `tests/test_droits.py` ; `~/IADev/BNP/bnp-ui/tests/test_droits_ecran.py`

**Interfaces:**
- Produces: `droits.call(base_url, token, env, method, route, payload: Optional[dict], by: Optional[By], timeout) -> Reply`
  avec `Reply(status: int, content: Optional[dict], reached: bool)` — ne lève jamais, ne journalise ni jeton ni personne ;
  lectures avec `TOKEN_HEADER`, écritures signées (`sign`). Version `0.39.0`, étiquette `v0.39.0`.
- [ ] **Step 1: tests** `test_call_aller_retour` (un serveur `http.server` local qui sert `answer` avec un `FakeStore`),
  `test_call_injoignable_reached_faux`, `test_call_jeton_absent_du_journal` ; côté kit : `test_aucune_case_cochee`,
  `test_recherche_pour_search`, `bnp_ui.audit` sans erreur.
- [ ] **Step 2:** FAIL. **Step 3:** implémenter. **Step 4:** PASS ; `make check` des deux dépôts.
- [ ] **Step 5:** commit dans chacun, étiquette `v0.39.0`.

## Partie B : le hub (ce dépôt)

### Task 6: Recopier le socle et lire les catalogues

**Files:**
- Modify: `libs/shared/bnp_shared/` (`python -m bnp_shared.sync .` depuis `../bnp-shared`), `libs/ui/bnp_ui/` (`python -m bnp_ui.sync .`)
- Create: `apps/ia_project_hub/ia_project_hub/droits_apps.py`
- Modify: `apps/ia_project_hub/ia_project_hub/ui_web/app.py` (`create_app(..., rights_caller=None)` pour les tests)
- Test: `tests/test_droits_apps.py`

**Interfaces:**
- Consumes: `droits.call`, `flotte.targets`, `Target(project, env, name, url)`.
- Produces: `droits_apps.App(project, name, url, plugged: bool, catalogue: Optional[dict], why: str)` ;
  `droits_apps.apps_of(targets, env: str, token: str, caller, now) -> List[App]` — **seules les cibles dont `env` est celui
  du hub** (`settings.env`), catalogues lus en parallèle, gardés 300 s (`CATALOGUE_SECONDS`) ; 404 ⇒ `plugged=False`,
  `why="pas encore branchée"` ; injoignable ⇒ `why="injoignable"`. Le hub lui-même compte comme une application (tâche 10).
- [ ] **Step 1: tests** `test_hub_dev_ne_lit_pas_la_prod`, `test_application_d_avant_grisee`, `test_catalogue_garde_5_min`,
  `test_sans_jeton_rien_lu`.
- [ ] **Step 2:** FAIL. **Step 3:** implémenter. **Step 4:** PASS. **Step 5:** commit « Droits : socle 0.39.0, catalogues des applications ».

### Task 7: Qui peut agir, et où

**Files:**
- Modify: `apps/ia_project_hub/ia_project_hub/droits_apps.py`
- Test: `tests/test_droits_apps.py`

**Interfaces:**
- Consumes: `access.User` (`is_tech_admin`, `may_edit(projet)`), `access.pos_of`.
- Produces: `droits_apps.acting_as(user, project) -> Optional[By]` (`tech_admin` si tech admin et pas en agissant avec un
  autre rôle ; `po` si `may_edit(project)` ; sinon `None`) ; `droits_apps.roles_for(app: App, by: By) -> List[dict]`
  (sans les rôles `admin` pour un PO).
- [ ] **Step 1: tests** `test_lecteur_none`, `test_po_seulement_ses_projets`, `test_po_ne_voit_pas_les_roles_admin`,
  `test_tech_admin_en_agissant_po_est_po`.
- [ ] **Step 2-5:** FAIL, implémenter, PASS, commit.

### Task 8: Donner et retirer sur plusieurs applications

**Files:**
- Modify: `apps/ia_project_hub/ia_project_hub/droits_apps.py`
- Test: `tests/test_droits_apps.py`

**Interfaces:**
- Produces: `droits_apps.Grant(project, role, perimeter: Dict[str, List[str]])` ;
  `droits_apps.grant_all(apps, person: Tuple[uid, name, email], grants: List[Grant], user, caller) -> List[Outcome]`
  avec `Outcome(project, state: Literal["fait","refuse","injoignable","interdit"], reason: str)` — contrôle `acting_as`
  avant chaque appel (`interdit` sans appel), appels en parallèle (10 s chacun) ; `revoke_one(app, uid, role, user, caller) -> Outcome` ;
  `droits_apps.person_rights(apps, uid, caller) -> Dict[str, List[Holding]]`.
- [ ] **Step 1: tests** `test_onboarding_trois_applis_une_injoignable`, `test_raison_de_l_appli_rendue_telle_quelle`,
  `test_po_sur_autre_projet_interdit_sans_appel`, `test_uid_jamais_dans_l_adresse` (le faux `caller` vérifie les routes).
- [ ] **Step 2-5:** FAIL, implémenter, PASS, commit.

### Task 9: Les écrans du hub

**Files:**
- Create: `apps/ia_project_hub/ia_project_hub/ui_web/droits_apps_page.py` (`register(app, tools)`, comme `pages_portail.py`)
- Create: gabarits `droits_apps.html` (onglets Par personne, Nouvelle personne, Par application, À vérifier — dans l'écran Droits d'accès), `droits_apps_compte_rendu.html`
- Do not modify `admin_entry` nor the admin layout (menu latéral : session principale, 07/12/2026) ; les vues se posent comme onglets de l'écran **Droits d'accès** existant (`/admin/acces`), dont l'onglet **À vérifier** ; Résumé du projet (lien pour son PO) ; `langue.py` (`EN_TEXTES`) ; `docs/exigences.md` (EX-291 à EX-295)
- Test: `tests/test_droits_apps_ecrans.py` ; `tests/test_query_budget.py` (`PAGES` += `/admin/droits`)

**Interfaces:**
- Consumes: tâches 6 à 8 ; `droits.html` du kit pour le dessin des dimensions.
- Produces: routes `GET /admin/droits?vue=personne|nouvelle|application|demandes&uid=&projet=` (le `uid` d'une recherche
  part en POST `/admin/droits/chercher`, jamais dans l'adresse ; la page suivante porte un jeton court en session),
  `POST /admin/droits/donner`, `POST /admin/droits/retirer` (CSRF, fenêtre `data-confirm`), `POST /admin/droits/reessayer`.
  Tech admin et PO seuls (404 sinon), 404 en ligne.
- [ ] **Step 1: tests** `test_lecteur_404`, `test_en_ligne_404`, `test_aucune_valeur_cochee_dans_le_formulaire`,
  `test_compte_rendu_par_application`, `test_reessayer_garde_le_formulaire`, `test_po_ne_voit_que_ses_projets`,
  `test_textes_traduits` (le test des gabarits existant), budget de requêtes plat.
- [ ] **Step 2:** FAIL. **Step 3:** implémenter ; vérifier l'écran avec la configuration `hub-local` et une fausse
  application (skill `ui-quality`, 1440/1280/1024). **Step 4:** PASS, `make check`. **Step 5:** commit.

### Task 10: Les demandes à vérifier, la fin des incidents d'accès, le hub sur le contrat

**Files:**
- Modify: `refus.py` (toutes les applications de l'environnement du hub, plus seulement la prod), `acces_demandes.py`
  (`opened_by_rights(db, project, uid, by, now)`), `incidents_suivi.py` (plus de proposition `acces:` ; les ouvertes closes
  « pas un incident : demande d'accès » à la première lecture), `tableau_de_bord.py` (tuile « Demandes d'accès à vérifier »),
  `access.py` (le `Store` du hub : rôles PO et Lecteur, dimension `own` `project` en `list`), route `/health/droits/*` dans `app.py`
- Create: migration `00NN_droits_partages.py` (numéro suivant la tête au moment de l'exécution ; `ended_at` sur
  `hub_po_projects` si nécessaire et `hub_role_history`) ; `hub_rights_requests_ignored` (uid, projet, mot, par, quand)
- Test: `tests/test_droits_demandes.py` ; adapter `tests/test_incidents_suivi.py`, `tests/test_tableau_de_bord.py`, `tests/test_schema.py`

**Interfaces:**
- Produces: `droits_apps.requests(db, apps, env, now) -> List[Request]` (`Request(uid, name, project, times, since, source: Literal["logs","portail"])`,
  fermée quand la personne a un rôle dans l'application ou ignorée) ; « Donner des droits » ouvre la vue `nouvelle` remplie.
- [ ] **Step 1: tests** `test_refus_devient_demande`, `test_demande_fermee_quand_role_donne`, `test_ignorer_avec_un_mot`,
  `test_plus_d_incident_acces`, `test_propositions_acces_ouvertes_closes`, `test_demande_portail_notee_ouverte`,
  `test_hub_sert_son_contrat`, migration qui n'ajoute que.
- [ ] **Step 2-5:** FAIL, implémenter, PASS, `make check`, commit.

### Task 11: Documenter et livrer

**Files:**
- Modify: `CLAUDE.md` (section « Les droits de toutes les applications »), `docs/exigences.md` (EX-296 à EX-298 pour la tâche 10)
- [ ] **Step 1:** `uvx ruff@0.16.0 format .`, `make check`, `python3 ~/IADev/Perso/caravelio/tools/ci-banque.py . --etat /tmp/ci` → vert.
- [ ] **Step 2:** prévenir les sessions incidents-ecran et tableau de bord par une note dans le dossier partagé (fin des incidents `acces:`, tuile renommée).
- [ ] **Step 3:** commit. Ne rien pousser.

## Après ce plan

Un plan par application, dans son dépôt, dans cet ordre : HC Monitoring (`team`, own/search), GovCo (`group`,
own/list, inscription dans `GroupMember`), TPRM Platform (`region`, `country`, `provider`), puis Snow Certif (`domain`),
bnp-data, E2E, Manager Portal (rôles seuls). Chacun : recopie 0.39.0, migration `ddl_droits()`, son `Store`, routes
`/health/droits/*`, écran People remplacé par `bnp_ui/droits.html`, exigences et tests ; essayé contre le hub de dev.
