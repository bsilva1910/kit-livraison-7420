# Surveiller la passerelle LLM de la banque (07/12/2026)

## Pourquoi

Une note de l'équipe, le 23/11/2026 : un modèle de la passerelle LLM (compatible OpenAI, `/models`) a disparu d'un jour à
l'autre, et on ne s'en est aperçu que quand les analyses ont échoué (403 incompréhensible pour l'utilisateur). Aujourd'hui,
on ne voit rien de ce qui se passe sur la passerelle.

Bruno, 07/12/2026 :
1. **Un modèle qu'utilise une de nos applications et qui ne répond plus doit lever une alerte dans la Météo.**
2. **La page sert à voir ce qui est disponible et à choisir un modèle selon le cas d'usage.**

## Objectifs

- Savoir **quels modèles utilise chaque application** sans rien saisir : l'application le dit elle-même (approche A, choisie
  par Bruno).
- Lire la passerelle toutes les 5 minutes : la liste `/models` et sa latence, puis un petit appel à chaque modèle utilisé.
- Garder l'historique : arrivées, retraits, retours, latences.
- Un modèle utilisé qui disparaît ou ne répond plus : l'application passe en **Perturbée** dans la Météo, avec la raison, et
  un incident `modele` est ouvert (écran Incidents, sept derniers jours de la Météo).
- Une page catalogue pour choisir un modèle : type, cas d'usage, contexte, taille, note, latence mesurée, applications qui
  l'utilisent, présence dans le temps.

## Hors périmètre

- **Teams** : le flux Workflows de la banque ne s'active pas. L'alerte passe par la Météo et l'écran Incidents.
- **Appeler tous les modèles** : seuls ceux qu'utilisent nos applications reçoivent un appel. Les autres sont seulement
  listés (pas de charge inutile sur la passerelle).
- **Lire les scores publics** (Artificial Analysis...) : le serveur n'a pas internet. La note se saisit à la main.
- La latence vue par les utilisateurs dans chaque application (le trafic réel) : plus tard, par le comptage d'usage.

## À ne surtout pas faire

- Lever une alerte sur une seule lecture ratée : un faux orage dans la Météo coûte la confiance dans la page.
- Inventer une caractéristique de modèle : un champ inconnu reste vide, « non renseigné ».
- Ajouter une variable d'environnement pour la déclaration des modèles (règle de la maison) : la liste se donne dans le code.
- Envoyer le texte d'une erreur de la passerelle dans une page publique : la Météo dit « ne répond plus », jamais la cause.

## Contraintes

- Le hub parle à la passerelle **seulement par cto-office** (`llm.py`, seul module qui l'importe), avec ses réglages
  `LLM_CIB_*`. Sans `LLM_ENABLED` ou avec la doublure (poste de développement), rien n'est lu : la page le dit et **aucune
  alerte n'est levée** (on ne sait pas, ce n'est pas une panne).
- Interroger un modèle précis : `ModelManager(settings, session).set_model(nom)` puis `LLMClient(settings, session).call_llm`,
  comme TPRM Platform (`services/llm.py`). Lister : `ModelManager.fetch_available_models()` (`llm.available_models`).
- La Météo ne regarde que les applications **en production** (`vitrine.shown`). L'alerte suit la même règle.
- Migrations qui n'ajoutent que (`tests/test_schema.py`). Kit UI, deux langues, jamais en ligne, nombre de requêtes
  constant (`tests/test_query_budget.py`), écrans d'ordinateur seulement.

## Approches considérées

- **A. Chaque application dit ses modèles dans `/health/details`** (bnp-shared). Automatique, sans saisie ; couvre une
  application à partir de sa prochaine livraison. **Choisie par Bruno.**
- B. Le tech admin déclare les modèles de chaque application sur un écran : immédiat, mais à la main et vite périmé.
- C. A, avec B en secours : couverture immédiate, deux chemins à maintenir.
- Écarté : la surveillance par le veilleur Jenkins (il n'a ni cto-office ni les certificats).

## La conception

### 1. bnp-shared 0.38.0 : les modèles dans `/health/details`

- Nouvelle clé `models` du rapport : `[{"name": "gemma-4-31b-ITG", "usage": "Contract reading"}]`, une ligne par usage.
- Source : `LLM_CIB_MODEL` (ce n'est pas un secret) quand le modèle est allumé, usage `default` ; plus ce que l'application
  passe à `monitoring.details(..., models=callable)` : une fonction, parce qu'un modèle peut se choisir à l'écran (TPRM :
  un modèle par usage, en base). Une fonction qui échoue n'empêche pas le rapport (la clé est omise, journal en
  avertissement).
- Modèle éteint : clé `models` absente. `/health/info` ne change pas (rien des modèles n'est public).
- Exigence et test dans bnp-shared ; recopié dans le hub tout de suite, dans GovCo, TPRM Platform, bnp-data et Com'it à leur
  prochaine livraison (TPRM branche sa fonction sur `language_models.in_use`).

### 2. Le hub lit la passerelle (`passerelle.py`)

- Dans la tâche `watching` (toutes les 5 minutes), après `read_healths` : les modèles utilisés sont pris dans les rapports
  de chaque application de la Météo (`models`), plus le modèle du hub lui-même.
- Une lecture : `/models` chronométré, puis un appel de 1 token à chaque modèle utilisé (en parallèle, 20 s au plus chacun,
  message fixe, réponse jamais gardée). Un modèle d'embedding ou un reranker (reconnu par sa fiche, sinon par son nom :
  `bge-`, `e5`, `embedding`, `reranker`) ne reçoit pas d'appel : sa présence dans `/models` seule compte.
- Tables (migration `0040`) :
  - `hub_llm_models` : nom, vu la première fois, vu la dernière fois, retiré le (vide s'il est là), et sa fiche (type, cas
    d'usage, contexte en tokens, note, commentaire, qui et quand).
  - `hub_llm_samples` : quand, modèle (`""` = la liste `/models`), réussi, millisecondes, motif court (`absent`, `lent`,
    `refus`, `erreur`). Gardées 30 jours.
  - `hub_llm_events` : modèle, `arrive` / `retire` / `revient`, quand. Jamais effacées.
- **Confirmation** : un modèle utilisé est en panne après **deux lectures de suite** ratées (absent de `/models`, ou appel en
  échec). Il est rétabli à la première lecture réussie.

### 3. L'alerte dans la Météo

- `vitrine.judged` reçoit les modèles en panne de chaque application : l'état passe en **Perturbée**, raison `modele` (« le
  modèle X ne répond plus » ou « le modèle X a été retiré de la passerelle »). Passerelle entière muette (`/models` en échec
  deux fois) : chaque application qui utilise un modèle est Perturbée, « la passerelle IA ne répond pas ».
- Un incident `kind="modele"` (le type existe déjà dans `incidents.KINDS`) est ouvert par le hub, une clé par application et
  modèle (`modele:<appli>:<nom>`), puis clos au rétablissement (`closed_by` = « IA Hub »). Il paraît dans l'écran Incidents
  et dans les sept derniers jours de la page Météo.

### 4. La disponibilité des modèles dans la page Météo

Bruno, 07/12/2026 : « la dispo actuelle du modèle doit intégrer la page météo ». Sur `/portal/meteo`, après les
applications et avant le serveur, une section **Modèles IA** au même dessin que les prévisions (macros de
`portail_meteo.html`) : chaque modèle utilisé par nos applications, son pictogramme et son badge (Disponible, Lent au-delà
de `SLOW_MS`, Indisponible depuis HH h MM, État inconnu tant que le hub ne lit pas la passerelle), sa latence de la
dernière lecture, les applications qui l'utilisent, ses sept derniers jours (incidents `modele`). En tête, une ligne pour
la passerelle elle-même (`/models`). Les autres modèles disponibles : leur nombre et un lien vers la page Modèles IA. Le
ciel du bulletin (`vitrine.sky_of`) compte aussi les modèles utilisés.

### 5. La page « Modèles IA »

**Visible de toute personne connectée au hub** (Bruno, 07/12/2026) : `/passerelle`, entrée « Modèles IA » du menu de
l'en-tête, jamais en ligne (la démo de caravelio n'a pas de passerelle). Seul le tech admin modifie les fiches. Rien de
technique sur la page : ni texte d'erreur de la passerelle, ni adresse, ni réglage ; le motif court (absent, lent, ne
répond plus) suffit.

```
[ 18 modèles disponibles ] [ 4 utilisés par nos applis ] [ /models : 230 ms (médiane 24 h) ] [ 1 changement en 7 j ]

Cas d'usage : (Tous) (Conversation) (Résumé) (Extraction) (Raisonnement) (Code) (OCR) (Embedding) (Reranking) (Traduction)

Modèle               Type        Contexte  Taille  Note  Latence 24 h  Utilisé par           Présent depuis
gemma-4-31b-ITG      Conversation 128 k    31 B    —     1,4 s         TPRM (lecture)        12/10/2026
mistral-ocr-4-ITG    OCR         —         —       —     non appelé    —                     02/11/2026
...
Retirés : d3-ITG, retiré le 21/11/2026

Latence des modèles utilisés (24 h / 7 j)   [courbes]
Journal : 21/11 d3-ITG retiré · 02/11 mistral-ocr-4-ITG arrivé · ...
```

- La taille se lit dans le nom (`31b`, `120b`, `8b`), sinon vide. Type, cas d'usage, contexte, note, commentaire : la fiche,
  remplie par le tech admin (bouton Modifier, fenêtre du kit). Cas d'usage = liste fixe de cases ; le filtre en CSS seul.
- Les courbes reprennent le dessin de `machine.curve`. Le tableau est la grille du kit (tri).

## Laissé à l'implémentation

Les noms exacts des fonctions et des gabarits, le découpage des tests, le dessin précis des courbes et des tuiles dans le kit.

## Mes choix (à relire)

- Page dans le menu du hub (« Modèles IA »), pas sur le CTO Office Portal ; la Météo du portail y mène.
- Les modèles d'embedding et les rerankers ne sont pas appelés (cto-office ne sait faire qu'un appel de conversation).
- Deux lectures de suite pour confirmer une panne (10 minutes au plus).
- Échantillons gardés 30 jours ; journal des arrivées et retraits gardé à vie.
