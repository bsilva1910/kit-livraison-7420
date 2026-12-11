# Gestion des incidents : propositions, catégories, ouverture par tous (07/12/2026)

## Pourquoi

Bruno : « il faut avoir une gestion pour la création d'incidents pour avoir un suivi propre. In fine ils devront aller
dans ServiceNow, mais pour l'instant on gère notre propre façon. » Exemple du jour : Vanessa n'accède pas à HC Monitoring
en prod alors que tout va bien en dev. Aujourd'hui, rien ne le dit comme un incident.

Ce qui existe : seul le veilleur Jenkins ouvre des incidents (`hub_incidents`, `POST /health/incidents`) et la passerelle
LLM ouvre ceux des modèles (`passerelle.incidents_of`). Le tech admin ne peut que les clore (`incidents.close`). Pas
d'ouverture à la main, pas de catégorie, pas d'état, pas de suivi.

## Ce que veut Bruno (ses mots, ses décisions)

- **Le veilleur ouvre** un incident pour une panne franche, et **propose** un incident déjà **catégorisé** pour le reste.
- On doit pouvoir dire **« finalement ce n'était pas un incident »**.
- Le **tech admin ouvre un incident directement**.
- **Un utilisateur ouvre un incident** aussi.
- **Les PO voient** les incidents de leurs projets ; **les tech admins de la plateforme les gèrent**.
- Approche retenue : une seule liste, l'état « Proposé » en tête (voir Approches).

## Objectifs

1. Un incident a une vie : catégorie, état, priorité, assigné à, notes de travail, résolution.
2. Trois origines : **veilleur** (et passerelle), **utilisateur**, **tech admin**.
3. Les détections non franches arrivent en **propositions** que le tech admin valide, reclasse ou écarte.
4. Requalifier tout incident en **« Pas un incident »**, avec une raison ; il reste à l'historique, sort des chiffres.
5. Des champs calqués sur ServiceNow pour que la bascule soit un simple export.

## Non-objectifs

- Pas d'envoi à ServiceNow, pas d'export dans ce lot (les champs sont prêts, c'est tout).
- Pas de Teams, pas de mail (le canal manque toujours).
- Pas de SLA calculé, pas de problème / changement au sens ITIL.
- Pas de nouvelle variable d'environnement.

## Anti-objectifs (échec même si « ça marche »)

- Une proposition qui fait passer une application en Perturbée sur la Météo avant d'être validée.
- Un incident supprimé, ou une requalification qui efface la trace.
- Le veilleur qui clôt un incident ouvert par un utilisateur ou le tech admin.
- Un PO ou un utilisateur qui modifie un incident.
- Une ligne de plus dans `docs/exigences.md` d'une autre application, ou une nouvelle version de bnp-shared exigée.

## Approches

1. **Retenue : une seule table, l'état « Proposé » en tête.** `hub_incidents` gagne origine, catégorie, état, priorité,
   assigné, résolution. Une proposition est un incident à l'état `propose`. Un seul écran, un seul historique ; Météo,
   tableau de bord, compteur du menu, journal « Quoi de neuf ? » et veilleur continuent de lire la même table, avec un
   filtre sur l'état.
2. Écartée : une table de propositions à part, l'incident créé à la validation. Deux circuits, une proposition écartée
   laisse moins de trace.
3. Écartée : les pannes comme événements techniques, les incidents métier à part (découpage ServiceNow événement /
   incident). Deux mondes, la Météo lirait les deux.

## Le modèle

Migration `0044` (n'ajoute que des colonnes qui acceptent NULL ou ont un `server_default`, règle de `tests/test_schema.py`).
Colonnes ajoutées à `hub_incidents` :

| Colonne | Valeurs | ServiceNow |
|---|---|---|
| `origin` | `veilleur` (défaut, le stock), `passerelle`, `hub` (ses propositions), `utilisateur`, `tech_admin` | contact_type |
| `category` | voir Catégories | category |
| `state` | voir États ; le stock : `resolu` s'il a un `ended_at`, `nouveau` sinon | state |
| `impact`, `urgency` | 1 haut, 2 moyen, 3 bas | impact, urgency |
| `priority` | calculée (matrice ServiceNow : 1+1=P1 ... 3+3=P5), gardée pour l'export | priority |
| `project` | clé du projet (`contenu/projets.py`), vide pour serveur / hub | cmdb_ci (approché) |
| `opened_by`, `opened_by_name` | UID et nom ; `veilleur` pour lui | caller_id / opened_by |
| `assigned_to`, `assigned_name` | UID et nom d'un tech admin | assigned_to |
| `title` | une ligne | short_description |
| `resolution_code`, `resolution_note` | voir Résolution | close_code, close_notes |
| `resolved_at`, `resolved_by` | | resolved_at |
| `validated_at`, `validated_by` | passage de Proposé à Nouveau | |
| `path`, `version` | l'écran et la version, pour un incident d'utilisateur | |

Le `detail` existant devient la description. `started_at` / `ended_at` gardent leur sens : **la fenêtre d'impact** (la
panne, pour la Météo et le temps de rétablissement) ; l'état dit où en est le traitement. Pour un incident ouvert à la
main, `started_at` = l'heure déclarée (par défaut maintenant), `ended_at` posé à la résolution.

Nouvelle table `hub_incident_notes` (incident, quand, qui, texte, `kind` : `note` | `etat` | `categorie` | `assigne`) :
les notes de travail et chaque changement, jamais effacées (work_notes de ServiceNow). Les colonnes `actions` et `told`
du veilleur restent telles quelles ; les notes tracent les gestes humains et les changements d'état.

### États

`propose` → `nouveau` → `en_cours` ↔ `en_attente` → `resolu` → `clos`, et `pas_un_incident` depuis n'importe quel état
sauf `clos`.

- `propose` : détecté, à valider. N'apparaît ni sur la Météo, ni dans les tuiles, ni dans le compteur rouge du menu
  (un compteur à part, voir Écrans).
- `resolu` : le tech admin (ou le veilleur pour une panne qu'il voit revenue) a résolu. `clos` : figé, après relecture
  du tech admin, ou d'office 7 jours après `resolu` (tâche `watching`) — **mon choix**, comme ServiceNow.
- `pas_un_incident` : avec une raison obligatoire et une catégorie de requalification (voir Résolution). Sort de la
  Météo, des tuiles, du temps de rétablissement, de « Quoi de neuf ? ».

### Catégories

`disponibilite` (Disponibilité), `acces` (Accès), `erreur` (Erreur applicative), `performance` (Lenteur),
`modele_ia` (Modèle IA), `donnees` (Données), `deploiement` (Livraison / déploiement), `autre` (Autre), `a_classer`
(À classer, celui d'un utilisateur qui n'a pas choisi). Le stock : déduit de `cause` (`injoignable`, `pas-demarre`,
`http` → disponibilite ; `lente` → performance ; `environnement` → deploiement ; `degradee` → erreur ; kind `modele` →
modele_ia).

### Résolution (close_code)

Pour `resolu` : Corrigé, Contourné, Revenu seul, Doublon (de tel incident). Pour `pas_un_incident` : Fausse alerte,
Demande d'accès, Question, Évolution demandée, Doublon. Texte libre en plus, obligatoire pour `pas_un_incident`.

## Qui ouvre, et comment

### Le veilleur (et la passerelle)

- **Panne franche → ouvert d'office** à l'état `nouveau`, origine `veilleur` : causes `injoignable`, `pas-demarre`,
  `http` en **prod** ; modèle IA en panne confirmée (passerelle). Comme aujourd'hui.
- **Le reste → proposé** : les mêmes causes hors prod, `degradee`, `lente`, `environnement`. Origine `veilleur`, état
  `propose`. Décision sur prod / hors prod : **mon choix** (une panne de dev la nuit n'a pas à réveiller la Météo de la
  prod ; elle reste visible en proposition).
- `incidents.record` ne clôt plus que les incidents **d'origine veilleur** encore ouverts qu'il n'envoie plus, et une
  proposition qu'il n'envoie plus se ferme seule en `resolu` « Revenu seul » si personne ne l'a validée (son `ended_at`
  posé comme aujourd'hui). Un incident validé qu'il voit revenu passe `resolu` « Revenu seul », pas `clos`.
- **Un geste humain gagne toujours** : quand le veilleur renvoie un incident (même clé, même début) que le tech admin a
  validé, requalifié, mis en attente ou résolu, `record` ne met à jour que `seen_at`, `actions`, `told` et `ended_at` ;
  il ne touche ni l'état, ni la catégorie, ni la priorité. Un « Pas un incident » qui dure reste « Pas un incident ».
- **Rattachement au projet** : `project` se déduit de la clé au même endroit que `vitrine.incident_keys` ; `hub` et
  `serveur:*` n'ont pas de projet (tech admin seul) et comptent comme prod pour le tri ouvert / proposé ; une cible de
  `HUB_MONITORING` sans projet reste sans projet.
- Le veilleur (`deploy/veilleur/veilleur.py`) **ne change pas** : le tri ouvert / proposé se fait dans le hub, à la
  réception. Rien à redéployer sur Jenkins.

### Le hub lui-même (nouvelles propositions)

À chaque tour de `watching` (5 minutes), après ses lectures, `incidents.propose` crée au plus une proposition par clé
encore ouverte (pas de doublon tant que la précédente n'est pas résolue, écartée ou close) :

- **Accès refusé en prod : retiré le 07/12/2026** (Bruno : « un accès refusé en prod n'est pas un incident », c'est une
  demande à vérifier, suivie côté droits d'accès). Les refus restent dans `hub_access_refusals` (`refus.py`, tableau de
  bord) ; les propositions `acces:<projet>:<uid>` déjà en attente passent `pas_un_incident` (« Demande d'accès », raison
  « Accès refusé : suivi dans les droits d'accès ») à chaque `init-db` (`incidents_suivi.dismiss_access`). Ce qui suit sur
  les accès (fermeture seule, 24 h de silence, « entre en dev ») ne vaut plus.
- **Erreurs** : une application de prod dont `/health/details` compte au moins `vitrine.MANY_ERRORS` erreurs sur 24 h,
  catégorie `erreur`. Clé `erreurs:<projet>:prod`.
- **Lenteur** : prod au-delà de `vitrine.SLOW_MS` sur trois relevés horaires de suite (`meteo_heures`), catégorie
  `performance`.

Ces seuils sont ceux qui existent déjà ; aucun nouveau réglage. Origine `hub`, clés ci-dessus.

- **Fermeture seule** : une proposition `hub` jamais validée dont le signal n'est plus vu au tour suivant passe `resolu`
  « Revenu seul » (erreurs, lenteur) ; une proposition d'accès, quand la personne est déclarée sur Droits d'accès ou
  après 7 jours sans nouvelle venue refusée.
- **Pas de retour en boucle** : une clé écartée (« Pas un incident ») ou résolue ne refait une proposition que si son
  signal a disparu puis revient (pour un accès : une nouvelle venue refusée après au moins 24 h sans venue). La date du
  dernier signal vu est gardée sur l'incident (`seen_at`).
- **« Entre en dev »** : on ne dit que ce que `hub_access_refusals` sait : « aucun refus en dev sur 30 jours » ou « refusée
  aussi en dev ». Rien de plus (aucun accès réussi n'est tracé pour les autres applications).

### L'utilisateur

La fenêtre « Besoin d'aide ? » des applications a déjà deux sortes : `problem` (Problème signalé) et `question`
(Question au PO). **Le hub transforme désormais un `problem` en incident** (origine `utilisateur`, état `nouveau`,
catégorie `a_classer`, `project`, `env`, `path`, `version` repris de la demande, `opened_by` = la personne). Le `problem` **ne crée plus** de
`HelpRequest` : il devient l'incident (les tech admins gèrent, le PO voit). Les problèmes déjà en base restent sur `/aide`
jusqu'à ce que le PO les traite. La `question` reste une demande d'aide au PO, comme aujourd'hui. La limite de 20 par jour
compte les deux tables. Aucune application ni bnp-shared à relivrer : c'est le
hub qui décide à la réception (`espace._ask_help`). La réponse à la personne dit « Incident n° N ouvert ».

Sur le hub, son propre « Besoin d'aide ? » fait de même. Les essais d'avant le 14 (`trial`) restent des essais : pas
d'incident.

Limite des 20 demandes par jour et par personne : gardée.

### Priorité par défaut

| Cas | Impact / urgence | Priorité |
|---|---|---|
| Panne franche en prod (veilleur) | 1 / 1 | P1 |
| Modèle IA en panne (passerelle) | 2 / 1 | P2 |
| Proposition (veilleur hors prod, hub) | 2 / 2 | P3 |
| Incident d'utilisateur | 2 / 2 | P3 |
| Ouvert par le tech admin | saisi | calculée |

Le tech admin la corrige sur la fiche.

### Le tech admin

Bouton « Ouvrir un incident » sur l'écran Incidents : application et environnement (liste), catégorie, impact, urgence,
titre, description, début (maintenant par défaut). État `nouveau`, assigné à lui-même d'office.

## Écrans

### Tech admin > Incidents (`/admin/incidents`, existant, revu)

- En tête, **« Propositions à valider (N) »** : une carte par proposition avec catégorie, source, ce qui a été vu, et
  trois gestes : **Valider** (devient `nouveau`, catégorie modifiable au passage), **Reclasser** (autre catégorie, reste
  proposée), **Écarter** (`pas_un_incident`, raison obligatoire). Refait le 07/12/2026 avec les pièces du kit : une
  `.card` par proposition dans une `.card-grid`, la catégorie en champ, les trois boutons dans `.card-foot` ; « Ouvrir un
  incident » et la fiche (`.kv`, « Qualification » en `.form-grid` : catégorie, assigné, impact, urgence ; les gestes
  d'état en tête de page) pareil.
- Puis **les incidents en cours** (nouveau, en cours, en attente), triés par priorité puis début : n°, priorité,
  catégorie, application / env, titre, origine, assigné, depuis.
- Puis l'historique (résolus, clos, pas un incident, filtre par état et catégorie), les tuiles, le dernier passage du
  veilleur et les maintenances : comme aujourd'hui. Les tuiles ignorent `propose` et `pas_un_incident`.
- Le bouton « Ouvrir un incident ».

### La fiche d'un incident (`/admin/incidents/<n>`, nouvelle)

Tout le contenu, les actions et messages du veilleur, les notes de travail et l'historique des changements. Gestes du
tech admin : changer catégorie, impact, urgence, assigné (un tech admin de `TECH_ADMINS`), état ; ajouter une note ;
résoudre (code + note) ; **« Pas un incident »** (code + raison) ; rouvrir un `resolu` (pas un `clos`).

### Les PO

- Sur le **Résumé** de leur projet, un bloc « Incidents » : ceux en cours, les cinq derniers résolus (n°, catégorie,
  titre, état, depuis). Lecture seule. Le tech admin le voit aussi.
- **La fiche en lecture** : `/incidents/<n>` pour le PO du projet de l'incident (404 sinon), sans les gestes. Les notes
  de travail sont visibles du PO — **mon choix** ; à revoir si certaines notes doivent rester internes.
- Un lecteur ne voit rien. L'utilisateur qui a ouvert l'incident ne le suit pas dans ce lot (voir Laissé au builder).

### Menu et tableau de bord

- Le compteur rouge de Tech admin > Incidents compte les incidents en cours (pas les propositions) ; un second
  compteur `info` compte les propositions. `COUNTS_SECONDS` inchangé.
- Le tableau de bord Tech admin : « À traiter maintenant » ajoute « N propositions d'incident à valider ».

## Ce qui lit les incidents (à filtrer sur l'état)

`incidents.under_way`, `lived_since`, `history`, `tiles` ; `tableau_de_bord.py` ; `journal.py` (Quoi de neuf ? :
lit toujours la fin d'impact `ended_at`, pas l'état `clos`, avec le filtre d'état) ; `vitrine` / Météo (`under_way`, `lived_since`) ; `passerelle.incidents_of`. Règle commune :
**compte comme incident** un état parmi `nouveau`, `en_cours`, `en_attente`, `resolu`, `clos`. Une seule fonction
(`incidents.COUNTED`) pour ne pas l'écrire cinq fois.

**La Météo ne prend que les catégories techniques** (`disponibilite`, `performance`, `modele_ia`, `erreur`,
`deploiement`) : un accès refusé à une personne ou une donnée fausse ne rend pas une application Perturbée pour tous —
**mon choix**.

## Contraintes

- Jamais en ligne (comme Incidents aujourd'hui). Jamais un mot de texte d'incident dans le journal technique (les
  nombres seulement).
- Rien ne se supprime. Une migration n'ajoute que.
- Français et anglais : tout libellé dans `EN_TEXTES` ; le texte saisi reste dans sa langue.
- `tests/test_query_budget.py` : `/admin/incidents`, la fiche et le Résumé (bloc incidents) plats en requêtes.
- Kit UI : badges, cartes, `data-confirm`, aucune couleur dans `hub.css`.
- Exigences du hub : nouvelles EX dans `docs/exigences.md` (à partir de EX-285), tests marqués.

## Laissé au builder

- La mise en page exacte des cartes de proposition et de la fiche, dans le kit.
- La forme de `hub_incident_notes` et des index.
- Le texte exact des titres de proposition.

## Plus tard

Export ServiceNow (CSV ou API, champs déjà alignés), suivi de son incident par l'utilisateur dans le menu du compte,
notification Teams, SLA par priorité.
