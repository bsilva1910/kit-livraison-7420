# Atelier IA : grille d'analyse à la banque (10/12/2026)

Suite de la conception (`2026-12-10-atelier-ia-design.md`, « Bitbucket et Jenkins : ce que l'analyse doit dire »). But : savoir,
point par point, ce que l'établi pourra faire **seul**, ce qui demande **un droit**, et ce qui reste **à une équipe de la
banque**, pour monter un projet de bout en bout (dépôt, squelette, hub, Jenkins, Sonar, dev).

À dérouler sur le poste BNP, par Bruno. Rien ne s'ouvre ni ne se mesure depuis le poste de développement.

## Avant de commencer

- **Les jetons** : un jeton d'accès HTTP Bitbucket, un jeton d'API Jenkins, un jeton Sonar. Pour l'analyse, les siens ;
  pour l'établi, à terme, **un compte de service** (question G1). Ils se saisissent masqués, jamais dans un fichier, un
  historique ou une conversation.
- **Trois temps** : (1) le script en lecture seule, qui ne crée rien ; (2) les essais d'écriture, dans un dépôt d'essai
  `atelier-essai`, avec l'accord du responsable du projet Bitbucket, supprimé à la fin ; (3) les questions aux équipes.
- **Ce qu'on rapporte** : les codes et les réponses (« 403 sur la création de dépôt »), jamais d'adresse interne ni de jeton.

## 1. Le script en lecture seule

`tools/atelier/analyse-banque.zsh` (à copier sur le poste BNP). Il demande les adresses et les jetons, interroge Bitbucket,
Jenkins, Sonar et opencode, et écrit un rapport dans `~/atelier-analyse-<date>/` (avec le `Jenkinsfile` d'un dépôt existant,
la configuration du dossier Jenkins et la description de l'API d'opencode).

```bash
zsh analyse-banque.zsh
```

Ce qu'il établit :

| Réf. | Question | Ce qui répond |
| --- | --- | --- |
| B0 | Le jeton Bitbucket est accepté, quelle version | `application-properties`, projets visibles |
| B1 | Le jeton administre-t-il le projet de l'IA Factory (créer un dépôt l'exige souvent) | droits du projet : 200 ou 401/403 |
| B2 | Conventions des dépôts existants : fichiers à la racine, `Jenkinsfile` | `browse`, `raw/Jenkinsfile` |
| B3 | Protection de `main`, relecteurs par défaut, contrôles avant fusion | `branch-permissions`, `default-reviewers`, `settings/hooks` |
| B4 | Ce qui prévient Jenkins (webhooks) et ce qui revient sur un commit (statuts de build) | `webhooks`, `build-status` |
| J0 | Le jeton Jenkins est accepté, quels droits | `whoAmI` |
| J1 | Les dépôts sont-ils **découverts seuls** (dossier d'organisation Bitbucket) | type du dossier, `BitbucketSCMNavigator` dans sa configuration |
| J2 | Extensions présentes : Bitbucket Branch Source, Job DSL, Sonar, bibliothèques partagées | `pluginManager` |
| J3 | Bibliothèques partagées et étapes imposées | `@Library` et `stage` du `Jenkinsfile` relevé |
| S0 | Le jeton Sonar est accepté ; peut-il créer un projet (`provisioning`) | `users/current` |
| S1 | La porte de qualité de la banque, son état sur une application existante | `qualitygates` |
| O0 | Version d'opencode, modèles, l'API de `opencode serve` (sessions, événements) | `opencode models`, `/doc`, `/config/providers` |
| O1 | Pour chaque modèle : taille du contexte, appel d'outils, images | `/config/providers` |

## 2. Les essais d'écriture (dépôt `atelier-essai`)

Seulement avec l'accord du responsable du projet Bitbucket, de préférence dans un projet d'essai. Les commandes partent des
variables posées dans le terminal (le jeton saisi masqué) :

```bash
read "BB_URL?Bitbucket : "; read "BB_P?Projet : "; read -rs "BB_TOKEN?Jeton : "; echo
```

**B5. Créer un dépôt** (l'essai qui décide de tout) :

```bash
curl -sS -w '\n%{http_code}\n' -X POST -H "Authorization: Bearer $BB_TOKEN" -H "Content-Type: application/json" -d '{"name":"atelier-essai","scmId":"git","forkable":false}' "$BB_URL/rest/api/1.0/projects/$BB_P/repos"
```

201 : l'établi pourra créer les dépôts. 401/403 : noter le message (droit à demander, ou création par une équipe).

**B6. Pousser un premier commit** (le jeton passe par un en-tête, jamais dans l'adresse) :

```bash
mkdir /tmp/atelier-essai && cd /tmp/atelier-essai && git init -b main && echo "# atelier-essai" > README.md && git add . && git commit -m "Premier commit"
```

```bash
git -c http.extraHeader="Authorization: Bearer $BB_TOKEN" push "$BB_URL/scm/$BB_P/atelier-essai.git" main
```

**B7. Protéger `main`** (pas de poussée directe, fusion par pull request) :

```bash
curl -sS -w '\n%{http_code}\n' -X POST -H "Authorization: Bearer $BB_TOKEN" -H "Content-Type: application/vnd.atl.bitbucket.bulk+json" -d '[{"type":"fast-forward-only","matcher":{"id":"refs/heads/main","type":{"id":"BRANCH"}}},{"type":"no-deletes","matcher":{"id":"refs/heads/main","type":{"id":"BRANCH"}}}]' "$BB_URL/rest/branch-permissions/2.0/projects/$BB_P/repos/atelier-essai/restrictions"
```

**B8. Une pull request, un commentaire, la fusion** : pousser une branche `atelier/essai` avec un fichier modifié (comme
B6), puis :

```bash
curl -sS -w '\n%{http_code}\n' -X POST -H "Authorization: Bearer $BB_TOKEN" -H "Content-Type: application/json" -d '{"title":"Essai de l Atelier","fromRef":{"id":"refs/heads/atelier/essai"},"toRef":{"id":"refs/heads/main"}}' "$BB_URL/rest/api/1.0/projects/$BB_P/repos/atelier-essai/pull-requests"
```

Avec le numéro rendu (`id`) et sa `version` :

```bash
curl -sS -w '\n%{http_code}\n' -X POST -H "Authorization: Bearer $BB_TOKEN" -H "Content-Type: application/json" -d '{"text":"Remarque de la revue automatique (essai)"}' "$BB_URL/rest/api/1.0/projects/$BB_P/repos/atelier-essai/pull-requests/1/comments"
```

```bash
curl -sS -w '\n%{http_code}\n' -H "Authorization: Bearer $BB_TOKEN" "$BB_URL/rest/api/1.0/projects/$BB_P/repos/atelier-essai/pull-requests/1/merge"
```

La dernière dit si la fusion est permise et ce qui la bloque (relecteurs, build, Sonar) : c'est la liste des portes que
l'établi devra attendre. La fusion elle-même : `POST .../pull-requests/1/merge?version=<version>`.

**J4. Jenkins voit-il le dépôt ?** Si le dossier découvre seul (J1) : relancer sa recherche (bouton « Scan » du dossier,
ou `POST <dossier>/build?delay=0` avec le jeton anti-CSRF) et regarder si `atelier-essai` apparaît. Il faut un `Jenkinsfile`
dans le dépôt : copier celui relevé en B2, réduit à la construction et aux tests. Sinon : peut-on créer un job (droit
`Job/Create`, `POST /createItem`) ou faut-il le demander ?

**J5. Le build tourne-t-il jusqu'au bout** : construction de l'image, Sonar, et le statut revient-il sur le commit dans
Bitbucket (B4) ?

**S2. Sonar crée-t-il le projet au premier passage**, et la porte s'applique-t-elle d'office ?

**O2. opencode en serveur, une vraie session** (dans une copie de `atelier-essai`) :

```bash
cd /tmp/atelier-essai && opencode serve --port 4096 --hostname 127.0.0.1
```

Dans un autre terminal, créer une session, lui demander une petite modification, lire la réponse :

```bash
curl -sS -X POST -H "Content-Type: application/json" -d '{"title":"essai"}' http://127.0.0.1:4096/session
```

```bash
curl -sS -X POST -H "Content-Type: application/json" -d '{"parts":[{"type":"text","text":"Ajoute au README une section Lancer avec la commande make run."}]}' http://127.0.0.1:4096/session/<id>/message
```

Noter : le fichier est-il modifié, la réponse donne-t-elle les jetons (entrée, sortie, cache), combien de temps. La forme
exacte des routes est dans la description de l'API relevée par le script (`opencode-api.json`).

**O3. Les interdits d'opencode** : dans un `opencode.json` du dépôt d'essai, interdire `git push` et autoriser `make` et
`uv`, puis lui demander de pousser : il doit refuser.

**O4. Une image** : joindre une photo de process à un message, sur un modèle vision (`qwen3.8-27b`) : la décrit-il ?

À la fin : supprimer le dépôt d'essai (`DELETE .../repos/atelier-essai`, ou le responsable du projet), le job Jenkins et le
projet Sonar créés, `/tmp/atelier-essai`.

## 3. Les questions aux équipes

**Serveur de dev (l'intégrateur, Marc Poisson)**
- D1. Pour une nouvelle application : qui ouvre le port, crée le conteneur, la base PostgreSQL (schéma, compte), pose son
  `.env-dev` ? Avec quel délai ? Peut-on le faire par une demande outillée (ticket, API, Jenkins) ?
- D2. Le job qui lit `a-livrer.json` : prend-il une application nouvelle sans changement de son côté ?
- D3. L'image est-elle construite par la chaîne à partir du `Jenkinsfile` du dépôt, ou par le job de l'intégrateur ?
- D4. Le SSO : enregistrer l'adresse de retour d'une nouvelle application (`OIDC_REDIRECT_URI`), qui et quel délai ?

**DevOps (Jenkins, Sonar)**
- D5. Le `Jenkinsfile` attendu : bibliothèque partagée, étapes imposées (Sonar, analyse des dépendances, signature d'image).
- D6. Un nouveau dépôt du projet IA Factory est-il pris d'office par Jenkins et Sonar ?

**Gouvernance**
- G1. Un compte de service pour l'établi (Bitbucket, Jenkins, Sonar), plutôt que les jetons d'une personne ?
- G2. Un agent qui modifie du code et lance des commandes sur un poste de la banque, et crée des dépôts : à qui le présenter ?
- G3. opencode figé à une version et copié dans l'Artifactory : possible ?

## 4. Les résultats

À remplir, une ligne par référence : **Seul** (l'établi le fera), **Droit** (à demander, lequel), **Équipe** (laquelle, quel
délai), **Non**.

| Réf. | Résultat | Note |
| --- | --- | --- |
| B0 – B4 | | |
| B5 Créer un dépôt | | |
| B6 Pousser | | |
| B7 Protéger `main` | | |
| B8 Pull request, commentaire, fusion | | |
| J1 Découverte seule | | |
| J4 Job pour un nouveau dépôt | | |
| J5 Build complet | | |
| S0 – S2 Sonar | | |
| O0 – O4 opencode | | |
| D1 – D4 Serveur de dev | | |
| D5 – D6 DevOps | | |
| G1 – G3 Gouvernance | | |

Avec ces résultats, le dépôt modèle (étape 1) prend le `Jenkinsfile` de la banque, et l'établi (étape 3) sait quoi faire
seul et quoi demander.
