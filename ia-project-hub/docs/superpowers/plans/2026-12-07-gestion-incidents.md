# Gestion des incidents — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** donner une vie aux incidents du hub (catégorie, état, priorité, assigné, notes), avec trois origines (veilleur
et passerelle, utilisateur, tech admin), des propositions à valider et la requalification « Pas un incident ».

**Architecture :** une seule table `hub_incidents`, complétée (migration `0044`), plus `hub_incident_notes`. Le cycle de
vie et les propositions du hub vivent dans un module neuf, `incidents_suivi.py` ; `incidents.py` garde le veilleur et
reçoit la règle commune `COUNTED`. Écrans : `/admin/incidents` revu, fiche `/admin/incidents/<n>`, fiche lecture PO
`/incidents/<n>`, bloc du Résumé `<!--hub:incidents:clé-->`.

**Tech Stack :** Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Jinja, kit `bnp_ui`, pytest.

**Spec :** `docs/superpowers/specs/2026-12-07-gestion-incidents-design.md` (à lire avec ce plan).

## Global Constraints

- Une migration **n'ajoute que** : colonnes `nullable=True` ou avec `server_default` (`tests/test_schema.py`).
- Rien ne se supprime : ni incident, ni note, ni proposition écartée.
- Jamais en ligne : toute route répond 404 quand `settings.online_links is not None`.
- Journal technique : des nombres et des numéros, jamais le texte d'un incident.
- Tout libellé français a son anglais dans `langue.EN_TEXTES` (le test des gabarits le contrôle) ; le texte saisi reste tel quel.
- Kit UI : `.badge-*`, `.card`, `.btn`, `data-confirm` ; aucune couleur dans `hub.css`.
- Aucune nouvelle variable d'environnement ; aucune nouvelle version de bnp-shared ; `deploy/veilleur/veilleur.py` inchangé.
- Exigences du hub à partir de **EX-285** dans `docs/exigences.md`, tests marqués `@pytest.mark.exigence("EX-2NN")`.
- `uvx ruff@0.16.0 format .`, puis `make check` vert avant chaque commit final de tâche.

## Review Focus

1. **Le veilleur renvoie un incident déjà requalifié « Pas un incident »** : l'état reste, seuls `seen_at`, `actions`, `told`, `ended_at` bougent (test en Tâche 3).
2. **Proposition écartée dont le signal continue** (Vanessa refusée toutes les 5 minutes) : aucune nouvelle proposition tant que le signal n'a pas eu 24 h de trou (test en Tâche 5).
3. **Un PO d'un autre projet ouvre `/incidents/<n>`** : 404, pas 403 (rien n'en est dit) (test en Tâche 8).
4. **Incident sans projet (`hub`, `serveur:dev`)** : visible du seul tech admin, jamais dans un Résumé (test en Tâche 8).
5. **Le stock d'avant la migration** : un incident clos du veilleur reste compté (Météo 7 jours, tuiles, Quoi de neuf ?) après `0044` (test en Tâche 1 et 2).

---

### Task 1 : Le modèle, la migration et les règles communes

**Files :**
- Create : `migrations/versions/0044_suivi_incidents.py`
- Modify : `apps/ia_project_hub/ia_project_hub/models.py` (classe `Incident`, nouvelle classe `IncidentNote`, `__all__`)
- Modify : `apps/ia_project_hub/ia_project_hub/incidents.py` (constantes, `priority`, `category_of`, `COUNTED`)
- Test : `tests/test_incidents_suivi.py` (nouveau)

**Interfaces :**
- Produces :
  - colonnes de `Incident` : `origin: str` (défaut `"veilleur"`), `category: str`, `state: str`, `impact: int`, `urgency: int`, `priority: int`, `project: str`, `opened_by: str`, `opened_by_name: str`, `assigned_to: str`, `assigned_name: str`, `title: str`, `resolution_code: str`, `resolution_note: str`, `resolved_at: Optional[datetime]`, `resolved_by: str`, `validated_at: Optional[datetime]`, `validated_by: str`, `path: str`, `version: str` (toutes les chaînes `server_default=""`, les entiers `server_default="3"` pour impact/urgence, `"5"` pour priority).
  - `IncidentNote` (`hub_incident_notes`) : `id`, `incident_id: int` (index), `at: datetime`, `by: str`, `kind: str` (`note|etat|categorie|assigne|priorite`), `text: Text`.
  - dans `incidents.py` : `ORIGINS = ("veilleur", "passerelle", "hub", "utilisateur", "tech_admin")`, `STATES` (dict ordonné clé -> libellé français : `propose` Proposé, `nouveau` Nouveau, `en_cours` En cours, `en_attente` En attente, `resolu` Résolu, `clos` Clos, `pas_un_incident` Pas un incident), `CATEGORIES` (dict, les neuf de la spec, `a_classer` en dernier), `TECHNICAL = frozenset({"disponibilite","performance","modele_ia","erreur","deploiement"})`, `RESOLVED_CODES` (`corrige` Corrigé, `contourne` Contourné, `revenu_seul` Revenu seul, `doublon` Doublon), `NOT_INCIDENT_CODES` (`fausse_alerte`, `demande_acces`, `question`, `evolution`, `doublon`), `COUNTED = ("nouveau","en_cours","en_attente","resolu","clos")`, `OPEN = ("nouveau","en_cours","en_attente")`.
  - `priority(impact: int, urgency: int) -> int` : matrice ServiceNow (1,1)=1 ; (1,2)=(2,1)=2 ; (1,3)=(2,2)=(3,1)=3 ; (2,3)=(3,2)=4 ; (3,3)=5.
  - `category_of(kind: str, cause: str) -> str` : `modele` -> `modele_ia` ; `injoignable|pas-demarre|http` -> `disponibilite` ; `lente` -> `performance` ; `environnement` -> `deploiement` ; `degradee` -> `erreur` ; sinon `autre`.

- [ ] **Step 1 : tests qui échouent**

```python
def test_la_priorite_suit_la_matrice_servicenow():
    assert [incidents.priority(i, u) for i, u in ((1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (2, 3), (3, 3))] == [1, 2, 2, 3, 3, 4, 5]


def test_la_categorie_se_deduit_de_la_cause():
    assert incidents.category_of("appli", "injoignable") == "disponibilite"
    assert incidents.category_of("modele", "injoignable") == "modele_ia"
    assert incidents.category_of("appli", "lente") == "performance"
    assert incidents.category_of("appli", "environnement") == "deploiement"


def test_la_migration_range_le_stock(engine_migre_a_0043):  # fixture : base migrée à 0043, deux incidents, upgrade 0044
    clos, ouvert = lignes_apres_upgrade
    assert (clos.state, clos.category, clos.origin) == ("resolu", "disponibilite", "veilleur")
    assert (ouvert.state, ouvert.priority) == ("nouveau", 1)  # prod franche : impact 1, urgence 1
```

Fixture de migration : reprendre celle de `tests/test_schema.py` (Alembic `command.upgrade(cfg, "0043")`, insertion SQL, `upgrade(cfg, "0044")`).

- [ ] **Step 2 :** `uv run pytest tests/test_incidents_suivi.py -q` → FAIL (`priority` inconnu).
- [ ] **Step 3 : migration `0044`** (`revises 0043`) : `add_column` de chaque colonne ci-dessus, `create_table("hub_incident_notes")` avec index sur `incident_id` ; puis le stock en SQL (`op.execute`) : `state='resolu'` où `ended_at IS NOT NULL`, sinon `'nouveau'` ; `category` par `CASE` sur `kind`/`cause` (même table que `category_of`) ; `origin='passerelle'` où `kind='modele'` ; `title=name` ; `impact=urgency=1, priority=1` pour les incidents `env='prod'` ou sans env, `2,2,3` sinon ; `resolved_at=ended_at`, `resolved_by=closed_by`, `resolution_code='revenu_seul'` où `closed_by='veilleur'`, `'corrige'` sinon pour les clos. `project` : laissé vide par la migration (rempli en Tâche 3 par `project_of_key`). `downgrade` : retire table et colonnes.
- [ ] **Step 4 :** modèle et constantes ; `uv run pytest tests/test_incidents_suivi.py tests/test_schema.py -q` → PASS.
- [ ] **Step 5 : commit** `Incidents : catégories, états et priorités en base (0044)`.

### Task 2 : Ce qui lit les incidents ne compte que les vrais

**Files :**
- Modify : `incidents.py` (`under_way`, `lived_since`, `history`, `tiles`), `journal.py` (`_incidents`), `tableau_de_bord.py` (ligne `opened`), `vitrine.py` (`weather` : `opened` filtré), `passerelle.py` (rien : il lit `kind == "modele"`), `ui_web/app.py` (`admin_counts`)
- Test : `tests/test_incidents_suivi.py`

**Interfaces :**
- Consumes : `COUNTED`, `OPEN`, `TECHNICAL` (Tâche 1).
- Produces : `under_way(db, technical_only: bool = False) -> List[Incident]` (états `OPEN`) ; `lived_since(db, since, technical_only: bool = False)` (états `COUNTED`) ; `history(db, now)` rend **tous** les états (l'écran trie) ; `tiles` ignore `propose` et `pas_un_incident` ; `proposals_count(db) -> int`.
- La Météo (`vitrine`, appelants de `under_way` / `lived_since` dans `app.py` pour `/portal` et `/portal/meteo`, `meteo_heures`) passe `technical_only=True`.

- [ ] **Step 1 : tests**

```python
def test_une_proposition_et_un_pas_un_incident_ne_comptent_nulle_part(db, now):
    ajoute(db, state="propose"); ajoute(db, state="pas_un_incident", ended_at=None)
    assert incidents.under_way(db) == []
    assert incidents.tiles(incidents.history(db, now), now)["en_cours"] == 0

def test_la_meteo_ignore_un_incident_d_acces(db):
    ajoute(db, state="nouveau", category="acces", key="hc:prod")
    assert incidents.under_way(db, technical_only=True) == []
    assert len(incidents.under_way(db)) == 1

def test_quoi_de_neuf_lit_la_fin_d_impact_pas_l_etat_clos(db):  # resolu avec ended_at : présent ; pas_un_incident : absent
```

Et dans `tests/test_tableau_de_bord.py` : le compteur « incident(s) ouvert(s) » ne compte pas une proposition.
- [ ] **Step 2 :** FAIL. **Step 3 :** les filtres (`Incident.state.in_(...)`, `Incident.category.in_(TECHNICAL)`). `admin_counts` (un seul compteur par entrée) : `"/admin/incidents"` = le nombre d'incidents `OPEN` en `danger` ; s'il vaut 0, le nombre de propositions en `info` ; une seule requête pour les deux.
- [ ] **Step 4 :** `uv run pytest tests/test_incidents_suivi.py tests/test_tableau_de_bord.py tests/test_meteo_portail.py tests/test_incidents.py -q` → PASS.
- [ ] **Step 5 : commit** `Incidents : propositions et « pas un incident » hors des chiffres et de la Météo`.

### Task 3 : Le veilleur ouvre ou propose, et ne touche jamais un geste humain

**Files :**
- Modify : `incidents.py` (`record`, nouvelle `project_of_key`, `FRANK_CAUSES`), `passerelle.py` (`incidents_of` : origine, catégorie, priorité)
- Test : `tests/test_incidents.py` (existant)

**Interfaces :**
- Produces : `FRANK_CAUSES = frozenset({"injoignable","pas-demarre","http"})` ; `project_of_key(key: str, projects: Iterable[str]) -> str` (`"tprm:prod"` -> `"tprm"` si connu, `"hub"`/`"hub:prod"` -> `"hub"`, `"serveur:*"` et inconnu -> `""`) ; `record(db, body, now, projects: Iterable[str] = ()) -> int` (l'appel de `/health/incidents` passe `Site.read(site).projects`).
- Règles de `record` (spec, « Le veilleur ») : nouvel incident → `origin="veilleur"`, `category=category_of(...)`, `project=project_of_key(...)`, `title=nom`, `opened_by="veilleur"` ; **prod** (env `prod`, ou kind `hub`/`serveur` sans env) et cause franche → `state="nouveau"`, 1/1/P1 ; sinon `state="propose"`, 2/2/P3. Incident existant : seuls `seen_at`, `actions`, `told`, `detail`, `ended_at` sont mis à jour. Fermeture des absents : seulement `origin == "veilleur"` et `state not in ("clos","pas_un_incident")` ; ils prennent `ended_at`, et s'ils étaient `propose|nouveau|en_cours|en_attente` → `state="resolu"`, `resolution_code="revenu_seul"`, `resolved_at`, `resolved_by="veilleur"`. Fin envoyée par le veilleur : même chose.
- `passerelle.incidents_of` : nouvel incident avec `origin="passerelle"`, `category="modele_ia"`, `state="nouveau"`, 2/1/P2, `project=""` ; fermeture : `resolu` « Revenu seul » par `CLOSED_BY`, sauf état `clos|pas_un_incident`.

- [ ] **Step 1 : tests**

```python
def test_une_panne_franche_en_prod_s_ouvre_et_en_dev_se_propose(client, settings):
    ...
    # cle tprm:prod injoignable -> state nouveau, priority 1, project "tprm" ; tprm:dev injoignable -> propose, priority 3


def test_le_veilleur_ne_rouvre_pas_un_pas_un_incident(client, settings):
    ...
    # passage 1 ouvre ; le tech admin requalifie (UPDATE direct en base) ; passage 2 renvoie la même clé et le même début
    # -> state toujours pas_un_incident, seen_at avancé


def test_le_veilleur_ne_ferme_pas_un_incident_d_utilisateur(client, settings):
    ...
    # Incident(origin="utilisateur", state="nouveau") ; passage vide -> ended_at None, state nouveau


def test_revenu_seul_quand_le_veilleur_ne_l_envoie_plus(client, settings):
    ...
    # state resolu, resolution_code revenu_seul, resolved_by veilleur
```

Le test existant `test_un_passage_du_veilleur_laisse_ouvert_l_incident_d_un_modele_ouvert_par_le_hub` doit rester vert.
- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation. **Step 4 :** `uv run pytest tests/test_incidents.py tests/test_passerelle.py tests/test_meteo_modeles.py -q` → PASS.
- [ ] **Step 5 : commit** `Veilleur : ouvre les pannes franches de prod, propose le reste, ne touche pas un geste humain`.

### Task 4 : Le cycle de vie, géré par le tech admin

**Files :**
- Create : `apps/ia_project_hub/ia_project_hub/incidents_suivi.py`
- Test : `tests/test_incidents_suivi.py`

**Interfaces :**
- Consumes : `Incident`, `IncidentNote`, constantes de `incidents.py`, `access.User`, `AdminError`.
- Produces (toutes écrivent une `IncidentNote` par changement, `by = user.name or user.login`, et lèvent `AdminError` en français) :
  - `open_incident(db, *, key: str, project: str, env: str, category: str, impact: int, urgency: int, title: str, detail: str, starts: str, user: User, now: datetime) -> Incident` — origine `tech_admin`, état `nouveau`, assigné à `user`, `kind="appli"` (`"hub"` si `key=="hub"`), `cause=""`, `started_at` = `starts` (format `%Y-%m-%dT%H:%M`, vide = now, pas dans le futur). Titre vide, catégorie ou impact inconnus → refus.
  - `validate(db, number, category: str, user, now) -> Incident` — seulement depuis `propose` → `nouveau`, `validated_at/by`.
  - `reclassify(db, number, category: str, user, now) -> Incident` — tout état sauf `clos`.
  - `set_fields(db, number, *, impact: int, urgency: int, assigned_to: str, user, now, tech_admins: Mapping[str, str]) -> Incident` — `assigned_to` vide ou UID de `tech_admins` (UID -> nom), sinon refus ; recalcule `priority`.
  - `move(db, number, state: str, user, now) -> Incident` — transitions permises : `nouveau->en_cours`, `en_cours<->en_attente`, `nouveau|en_attente->en_cours`, `resolu->en_cours` (rouvrir, efface `resolved_*` et `ended_at` si `origin != "veilleur"`) ; autre → refus « Passage impossible de %s à %s. ».
  - `resolve(db, number, code: str, note: str, user, now) -> Incident` — code de `RESOLVED_CODES` ; `ended_at = ended_at or now` ; état `resolu`.
  - `not_an_incident(db, number, code: str, note: str, user, now) -> Incident` — code de `NOT_INCIDENT_CODES`, **note obligatoire** ; tout état sauf `clos` ; `ended_at = ended_at or now`.
  - `add_note(db, number, text: str, user, now) -> IncidentNote` — 4 000 caractères au plus, vide refusé.
  - `close_old(db, now) -> int` — `resolu` dont `resolved_at <= now - timedelta(days=7)` → `clos` (note `etat` par « IA Hub »).
  - `notes_of(db, number) -> List[IncidentNote]`.

- [ ] **Step 1 : tests** (un par fonction, dont)

```python
def test_pas_un_incident_demande_une_raison(db, tech):
    with pytest.raises(AdminError):
        suivi.not_an_incident(db, n, "fausse_alerte", "  ", tech, now)


def test_valider_une_proposition_la_fait_compter(db, tech):
    suivi.validate(db, n, "acces", tech, now)
    assert (row.state, row.category, row.validated_by) == ("nouveau", "acces", "Morgan Petit")


def test_un_incident_clos_ne_bouge_plus(db, tech): ...  # reclassify, move, not_an_incident -> AdminError
def test_resolu_depuis_sept_jours_est_clos(db):
    assert suivi.close_old(db, now) == 1


def test_assigner_un_non_tech_admin_est_refuse(db, tech): ...
def test_chaque_geste_laisse_une_note(db, tech):
    assert [x.kind for x in suivi.notes_of(db, n)] == ["etat", "categorie", "note"]
```

- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation ; appeler `close_old` dans `watching` (`ui_web/app.py`), dans un `asyncio.to_thread`, protégé comme `read_refusals` (une erreur ne casse pas la boucle). **Step 4 :** PASS.
- [ ] **Step 5 : commit** `Incidents : ouvrir, valider, reclasser, résoudre, « pas un incident », notes de travail`.

### Task 5 : Les propositions du hub (accès, erreurs, lenteur)

**Files :**
- Modify : `incidents_suivi.py` (`propose`, `KEY_ACCESS`, `KEY_ERRORS`, `KEY_SLOW`), `ui_web/app.py` (`watching`, après `sample_weather`)
- Test : `tests/test_incidents_suivi.py`

**Interfaces :**
- Produces : `propose(db, now: datetime, names: Mapping[str, str], declared: Callable[[str], bool]) -> int` (nombre créé ; `names` = clé de projet -> nom affiché ; `declared(uid)` vrai quand la personne est déclarée sur Droits d'accès — `access.load_user` ou une requête sur `hub_people`, une seule pour tous les UID).
- Sources et règles (spec, « Le hub lui-même ») :
  - **Accès** : `hub_access_refusals` de prod sur 7 jours, regroupés par `(project, uid or login)` (comme `refus.recent`). Clé `acces:<projet>:<uid>`. Titre `Accès refusé en prod : <nom> sur <application>`. Détail : nombre de venues, première, dernière, raison, puis `Aucun refus en dev sur 30 jours.` ou `Refusée aussi en dev.` (lu dans la même table, env `dev`). Catégorie `acces`, origine `hub`, 2/2/P3, `kind="appli"`, `cause=""`, `env="prod"`, `started_at` = première venue, `seen_at` = dernière.
  - **Erreurs** : `hub_weather_samples` du dernier relevé de chaque projet avec `errors >= vitrine.MANY_ERRORS`. Clé `erreurs:<projet>:prod`, catégorie `erreur`.
  - **Lenteur** : les trois derniers relevés d'un projet tous `ms > vitrine.SLOW_MS`. Clé `lent:<projet>:prod`, catégorie `performance`.
- Pas de doublon : une clé a au plus un incident dans un état autre que `resolu|clos|pas_un_incident` ; s'il existe, `seen_at` avance.
- **Réarmement** : une clé dont le dernier incident est `resolu|clos|pas_un_incident` ne repropose que si le signal a eu un trou : accès → une venue refusée postérieure de **24 h au moins** à la venue précédente et postérieure à `resolved_at` ; erreurs / lenteur → le signal était absent au tour précédent (le dernier incident a `seen_at < now - 6 minutes`).
- **Fermeture seule** des propositions `hub` restées `propose` : erreurs / lenteur absentes ce tour → `resolu` « Revenu seul » ; accès → `declared(uid)` vrai, ou dernière venue il y a plus de 7 jours.

- [ ] **Step 1 : tests**

```python
def test_vanessa_refusee_en_prod_donne_une_proposition_d_acces(db):
    ...
    # 3 refus prod HC Monitoring, aucun en dev -> 1 incident propose, category acces, "Aucun refus en dev sur 30 jours." dans detail


def test_ecartee_elle_ne_revient_pas_tant_que_le_signal_continue(db, tech):
    ...
    # not_an_incident ; refus toutes les 5 min pendant 2 h ; propose -> 0


def test_elle_revient_apres_24_h_de_silence(db, tech): ...
def test_declaree_sa_proposition_se_ferme_seule(db): ...
def test_erreurs_et_lenteur_se_proposent_puis_se_ferment_seules(db): ...
def test_deux_tours_ne_font_pas_deux_propositions(db): ...
```

- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation + branchement dans `watching` (`read_proposals`, `asyncio.to_thread`, `try/except Exception` + `LOG.exception("Proposals not made")`, `LOG.info("Incidents: %d proposal(s)", n)` si n). **Step 4 :** PASS.
- [ ] **Step 5 : commit** `Incidents : le hub propose les accès refusés, les erreurs et les lenteurs de la prod`.

### Task 6 : L'utilisateur ouvre un incident depuis « Besoin d'aide ? »

**Files :**
- Modify : `espace.py` (`_ask_help`), `ui_web/espace_routes.py` (rien si `/aide` ne lit que `HelpRequest`)
- Test : `tests/test_espace.py` (ou le fichier des tests de la porte 14 : `grep -l "_ask_help\|/health/espace" tests/`)

**Interfaces :**
- Consumes : `Incident`.
- Règle : `kind == "problem"` et pas `trial` → un `Incident` : origine `utilisateur`, état `nouveau`, catégorie `a_classer`, 2/2/P3, `key = "<projet>:<env or 'prod'>"`, `project`, `env`, `path`, `version`, `opened_by = who["login"]`, `opened_by_name = name`, `title` = 120 premiers caractères du mot sur une ligne, `detail` = le mot (+ l'écran), `kind="appli"`, `cause=""`, `started_at = seen_at = now`. **Aucune `HelpRequest`** pour ce cas. `problem` en essai → `HelpRequest` comme aujourd'hui. `question` inchangée. Limite `A_DAY` : la somme des `HelpRequest` et des incidents `origin="utilisateur"` de cette personne depuis minuit. La réponse à l'application ne change pas (pas de numéro renvoyé : le kit ne sait pas l'afficher).

- [ ] **Step 1 : tests** — `test_un_probleme_signale_devient_un_incident` (aucune ligne `HelpRequest`, un `Incident` à `a_classer`, `path` sans `?`) ; `test_une_question_reste_une_demande_au_po` ; `test_la_limite_du_jour_compte_les_incidents`.
- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation. **Step 4 :** PASS avec les tests existants de la porte 14.
- [ ] **Step 5 : commit** `Besoin d'aide : un problème signalé devient un incident`.

### Task 7 : Les écrans du tech admin

**Files :**
- Modify : `ui_web/app.py` (`incidents_screen`, nouvelles routes), `ui_web/templates/incidents.html`
- Create : `ui_web/templates/incident_fiche.html`
- Modify : `langue.py` (`EN_TEXTES`), `site/assets/hub.css` seulement si une classe du portail manque
- Test : `tests/test_incidents_ecrans.py` (nouveau), `tests/test_query_budget.py` (`PAGES` : `/admin/incidents/1`)

**Interfaces :**
- Consumes : tout `incidents_suivi` (Tâche 4), `incidents_choices()`.
- Routes (toutes : 404 en ligne, CSRF, tech admin seul via `incidents_change`, retour sur la fiche ou la liste avec `?message=`) :
  - `POST /admin/incidents/ouvrir` → `open_incident` → fiche.
  - `POST /admin/incidents/{n}/valider` (champ `categorie`), `/reclasser`, `/ecarter` (champs `code`, `note`) → liste.
  - `GET /admin/incidents/{n}` → fiche (404 si inconnu).
  - `POST /admin/incidents/{n}/champs` (`impact`, `urgence`, `assigne`), `/etat` (`etat`), `/resoudre` (`code`, `note`), `/pas-un-incident` (`code`, `note`), `/note` (`texte`) → fiche.
  - `POST /admin/incidents/{n}/clore` existant : devient `resolve(..., "corrige", note)` (garde l'URL pour les pages déjà ouvertes).
- `incidents.html` : en tête `<section id="propositions">` (une `.card` par proposition : catégorie en badge, source, titre, détail, trois formulaires Valider [liste des catégories, la proposée choisie] / Reclasser / Écarter [code + note, `data-confirm`] ; pour `acces`, lien `/admin/acces?declarer=<uid>&nom=<nom>` (UID tiré de la clé)) ; puis « En cours » (tableau : n°, priorité `P1..P5` en badge danger/warning/neutral, catégorie, application / env, titre lié à la fiche, origine, assigné, depuis) ; puis l'historique existant avec une colonne État et un filtre CSS par état ; bouton « Ouvrir un incident » qui ouvre une fenêtre du kit (`data-open`) avec le formulaire. Les blocs veilleur et maintenances ne changent pas.
- `incident_fiche.html` : en-tête (n°, titre, état, priorité, catégorie, origine, ouvert par, assigné), description, fenêtre d'impact, actions et messages du veilleur (comme la liste aujourd'hui), notes (`notes_of`, de la plus récente à la plus ancienne), puis les formulaires des gestes ; variable `lecture` (bool) qui cache tous les formulaires (sert à la Tâche 8).

- [ ] **Step 1 : tests** — `test_ouvrir_un_incident_mene_a_sa_fiche` ; `test_valider_ecarter_reclasser_une_proposition` ; `test_un_po_ne_gere_pas` (403 sur chaque POST) ; `test_en_ligne_404` ; `test_les_mots_de_l_ecran` (chaque libellé a son anglais : reprendre `test_the_words_of_the_screen`) ; budget de requêtes de la fiche plat.
- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation. **Step 4 :** `uv run pytest tests/test_incidents_ecrans.py tests/test_incidents.py tests/test_query_budget.py -q` → PASS ; regarder l'écran (`hub-local`) aux largeurs 1440, 1280, 1024 avec `caravelio/tools/controle-ecrans.js`.
- [ ] **Step 5 : commit** `Incidents : propositions à valider, incidents en cours, fiche et gestes du tech admin`.

### Task 8 : Ce que voit le PO

**Files :**
- Modify : `tools/build.py` (après `<!--hub:avis:...-->` du Résumé : `<!--hub:incidents:%s--><!--/hub:incidents-->`), `portail.py` (`INCIDENTS = re.compile(r"<!--hub:incidents:([\w-]+)-->.*?<!--/hub:incidents-->", re.S)` et la ligne du docstring), `ui_web/app.py` (`incidents_part` à côté de `feedback_part`, route `GET /incidents/{n}`)
- Create : `ui_web/templates/incidents_projet.html`
- Test : `tests/test_incidents_ecrans.py`, `tests/test_query_budget.py` (Résumé déjà dans `PAGES` : vérifier qu'il reste plat avec 2 puis 20 incidents)

**Interfaces :**
- Produces : `incidents_suivi.of_project(db, project: str, shown: int = 5) -> Tuple[List[Incident], List[Incident]]` (en cours dans `OPEN` ; les `shown` derniers `resolu|clos` par `resolved_at`), une requête.
- `incidents_part(db, user, project, lang) -> str` : `""` en ligne ou si `not user.may_edit(project)` (le tech admin passe : PO de tous) ; sinon le gabarit (n°, catégorie, titre, état, depuis ; lien `../incidents/<n>` pour le PO, `../admin/incidents/<n>` pour le tech admin). Rien d'écrit quand les deux listes sont vides.
- `GET /incidents/{n}` : 404 en ligne, inconnu, `project == ""`, ou `not user.may_edit(project)` ; le tech admin est renvoyé (303) vers `/admin/incidents/<n>` ; sinon `incident_fiche.html` avec `lecture=True`. Un lecteur : 404.

- [ ] **Step 1 : tests** — `test_le_po_voit_les_incidents_de_son_projet_sur_le_resume` ; `test_le_po_d_un_autre_projet_recoit_404` ; `test_un_incident_sans_projet_n_est_vu_que_du_tech_admin` ; `test_la_fiche_du_po_n_a_aucun_formulaire` ; `test_un_lecteur_ne_voit_rien`.
- [ ] **Step 2 :** FAIL. **Step 3 :** implémentation ; relancer `.venv/bin/python tools/build.py` pour poser la marque (les pages anglaises et françaises), puis rattraper les libellés manquants (`build.py` les liste). **Step 4 :** PASS.
- [ ] **Step 5 : commit** `Incidents : le bloc du Résumé et la fiche en lecture pour le PO`.

### Task 9 : Tableau de bord, exigences et notes

**Files :**
- Modify : `tableau_de_bord.py` (« À traiter maintenant » : `("%d proposition(s) d'incident à valider", incidents.proposals_count(db), "info", "/admin/incidents#propositions")`), `langue.py`, `docs/exigences.md`, `CLAUDE.md`, tests existants à marquer
- Test : `tests/test_tableau_de_bord.py`

- [ ] **Step 1 :** test du tableau de bord : une proposition donne la ligne, zéro n'en donne pas.
- [ ] **Step 2 :** exigences du hub, persona Tech admin sauf mention, une ligne chacune au format de `docs/exigences.md` :
  - EX-285 catégorie, état, priorité de chaque incident (Tâches 1-2) ;
  - EX-286 le veilleur ouvre les pannes franches de prod et propose le reste, sans toucher un geste humain (Tâche 3) ;
  - EX-287 ouvrir, valider, reclasser, écarter, résoudre, « pas un incident », notes (Tâches 4, 7) ;
  - EX-288 propositions du hub : accès, erreurs, lenteurs (Tâche 5) ;
  - EX-289 (persona Tous les utilisateurs) signaler un incident depuis « Besoin d'aide ? » (Tâche 6) ;
  - EX-290 (persona PO) voir les incidents de son projet (Tâche 8).
  Marquer les tests des tâches 1 à 9 avec ces numéros.
- [ ] **Step 3 :** `CLAUDE.md`, section « Le veilleur et les incidents » : un paragraphe « Le suivi des incidents (07/12/2026) » qui dit les états, les origines, les propositions et leurs règles de réarmement, la Météo technique seule, le PO en lecture, `incidents_suivi.py`, migration `0044`, EX-285 à EX-290, et « Pas fait : export ServiceNow, suivi par l'utilisateur, Teams ».
- [ ] **Step 4 :** `uvx ruff@0.16.0 format .` ; `make check` → vert ; `python3 ~/IADev/Perso/caravelio/tools/ci-banque.py . --etat /tmp/ci` → vert.
- [ ] **Step 5 : commit** `Incidents : tableau de bord, exigences EX-285 à EX-290, notes de travail`.
