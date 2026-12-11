# L'Atelier IA (AI Atelier) : conception (10/12/2026)

## Pourquoi

Bruno, 09 et 10/12/2026 : l'accès à Claude Code est difficile à la banque ; opencode tourne sur le poste BNP, branché sur
un modèle Qwen de la passerelle, et atteint le Bitbucket. Mais le but n'est pas de travailler dans un terminal :

1. « À travers le IA Project Hub, on définit des exigences et on demande une implémentation technique pilotée et
   réalisée là-dessus » : committer, tester, lancer en local, « tout le harnais que fait Claude Code ».
2. Un document de retours (texte et images) arrive : le découper en exigences, en créer, en modifier, en supprimer.
3. « Attention, je vais intégrer des données, voici le fichier d'exemple » : un Excel de plusieurs onglets, ses en-têtes,
   les types de ses colonnes, pour proposer ce qu'il faut dans le code.
4. Une photo d'un bout de process, analysée.
5. « Monitorer finement les tokens utilisés pour chacun des projets, des demandes » (opencode affiche « contexte 20 % »).
6. Les contextes envoyés au modèle sont ceux qu'on utilise pour faire les applications aujourd'hui, **maîtrisés** : leur
   réglage revient aux développeurs, avec leurs indicateurs, à part.
7. Un outil **pour le PO, le super PO**, « un peu moins orienté dev ». Le bonhomme du hub, après ses questions, doit pouvoir
   lancer la création d'une application et de son squelette, puis on y injecte les exigences.

## Décisions de Bruno (10/12/2026, après la première version)

1. **Pas de modèle hybride.** Un code qui vit à la banque ne se retravaille plus ici : les deux dépôts divergeraient. Les
   projets de l'Atelier **naissent à la banque** et y restent. Le premier essai est donc un **nouveau projet monté de bout
   en bout** : le dépôt créé sur Bitbucket, le squelette, l'entrée dans le hub, puis Jenkins.
2. **L'Atelier crée le dépôt Bitbucket** et l'initialise (README, structure technique, kit UI, socle), puis prépare le plan
   des fonctionnalités minimales, avec tout ce qu'on applique aujourd'hui sans y penser.
3. **Le projet créé entre dans le hub** comme nouveau projet : c'est indispensable.
4. **Pull requests** : pas forcément relues par un développeur, mais **une revue du code automatique** dans l'Atelier, en
   plus de celle de la chaîne DevOps de la banque (Sonar).
5. **Bitbucket et Jenkins sont à analyser** pour que tout s'enchaîne : création du dépôt, du job, du déploiement.

## En une phrase

Le PO apporte ce qu'il a (un document, des données, une photo, une idée) ; l'Atelier en tire un **plan** (des exigences à
créer, modifier ou annuler, un contrat de données) ; le PO le valide ; un **établi** posé là où sont le code et les
données le construit avec opencode, exigence par exigence, et rend des tests, un écran à essayer et un diff ; le PO
accepte, l'établi pousse. Rien ne part sans une décision humaine, et chaque jeton consommé est compté.

## Les personnes

| Qui | Ce qu'il fait dans l'Atelier |
| --- | --- |
| **PO, super PO** | Dépose, relit le plan, décide, suit la construction, essaie, accepte ou renvoie. Ne voit jamais de terminal. |
| **Développeur** | Règle les contextes, les agents, les modèles, les budgets ; lit les indicateurs ; relit les diffs quand il le veut (pull request). |
| **Tech admin** | Les établis (en ligne, version d'opencode), les droits, les incidents, comme pour les applications. |

Les droits suivent ceux du hub : un PO agit sur ses projets ; le rôle Développeur est à ajouter (Lecteur, PO, Développeur).

## Les trois pièces

```
   PO, dev (navigateur)
          |
   IA Project Hub  (serveur)  -- écrans de l'Atelier, plan, décisions, exigences, jetons, indicateurs
          ^   les tâches sont demandées par l'établi (il appelle, le hub n'appelle jamais)
          |
   L'établi  (poste BNP, puis une VM)  -- dépôt Bitbucket, données d'exemple, opencode serve,
          |                               make check, appli lancée, captures
          v
   Passerelle LLM de la banque (cto-office)  -- Qwen pour le code, un modèle « vision » pour images et documents
```

- **Le hub** garde tout ce qui se décide et se mesure. Il n'exécute aucun code.
- **L'établi** est une petite application (socle bnp-shared) qui tourne là où sont le dépôt et les données. Il demande
  ses tâches au hub avec un jeton personnel (comme Cockpit, `POST /api/releases/dev`), lui renvoie le déroulé, et pilote
  **opencode en serveur** (`opencode serve`, son API HTTP : sessions, messages, événements en direct, fichiers modifiés,
  jetons par message). On ne recode pas l'agent : on écrit un client d'opencode.
- **La passerelle** : les modèles sont choisis par tâche, depuis le catalogue que le hub tient déjà (`/passerelle`).

## Le parcours d'une demande

Une **demande** (D-12) est l'unité de travail du PO : ce qu'il apporte et tout ce qui en sort. Elle a un état visible
d'un coup d'oeil, et ses jetons.

1. **Déposer** : un document (docx, pdf, pptx, md), des images ou photos, un Excel ou un CSV, un transcript, du texte
   libre. Plusieurs pièces par demande. Une consigne du PO (« ce sont les retours de la recette de novembre »).
2. **Lire** : d'abord sans modèle tout ce qui se calcule (texte et images d'un document, profil d'un Excel), puis le modèle
   sur ce qui reste (une image, un schéma, une phrase ambiguë). Voir « Les entrées ».
3. **Proposer le plan** : une liste de lignes, chacune avec **sa source** (page, paragraphe, image, onglet) :
   - créer une exigence (persona, écran, je veux, pour, résultat attendu) ;
   - modifier une exigence existante (l'ancien et le nouveau texte côte à côte) ;
   - annuler une exigence (avec sa raison) ;
   - une question au PO (ce que le document ne dit pas) ;
   - un contrat de données proposé (voir l'Excel).
   Le rapprochement avec les exigences existantes reprend ce que fait déjà la vérification par l'IA (doublon, opposition,
   liées, questions), sur toute la liste du projet et ses specs.
4. **Décider** : le PO coche, corrige, écarte chaque ligne. Ce qu'il garde passe dans les exigences par le chemin d'aujourd'hui
   (`modifications.py` : numéros `EXPO`, historique, « issue de la demande D-12 »). Puis il choisit ce qui part en
   construction et dans quel ordre : un **lot**.
5. **Construire** : l'établi prend le lot, **une exigence par session opencode** (ou un petit groupe sur le même écran),
   sur une branche à lui. Le PO suit en direct : l'étape, les fichiers touchés, les tests, le remplissage du contexte.
6. **Vérifier** : l'établi lance lui-même `make check` (il ne croit pas l'agent sur parole), démarre l'application en local,
   prend les captures avant / après des écrans touchés (le mécanisme existe déjà). Le PO essaie l'écran, lit le résultat
   attendu face à ce qui est fait.
7. **Accepter ou renvoyer** : « Accepter » fait pousser la branche et ouvrir une pull request sur Bitbucket ; « Renvoyer »
   relance avec la remarque du PO ; « Abandonner » laisse une trace. La pull request est fusionnée quand tout est vert :
   tests, revue automatique, Sonar de la chaîne de la banque (voir « La revue du code »). Ensuite, le chemin des releases.

## La revue du code

Pas de développeur obligatoire sur chaque pull request (décision du 10/12/2026), mais deux revues automatiques :

- **La revue de l'Atelier**, avant la pull request : un agent `relecteur`, sur **un autre modèle** que celui qui a écrit le
  code (`gpt-oss-120b` ou `qwen3.8-27b`), relit le diff face aux règles de la maison (kit, socle, perf, sécurité, tests de
  l'exigence, rien hors du sujet). Il classe ses remarques (bloquante, à corriger, détail). Bloquante : l'établi relance la
  construction avec elle, deux fois au plus, puis le PO voit le blocage. Ses remarques sont posées en commentaires sur la
  pull request : la trace reste dans Bitbucket.
- **La chaîne DevOps de la banque** : Sonar (et ce qu'elle impose d'autre), lancé par Jenkins sur la pull request. L'établi
  en lit le résultat (porte de qualité) ; refusée, même boucle que la revue.
- Fusion par l'établi seulement si : tests verts, revue sans bloquante, porte Sonar passée, PO a accepté. Un développeur
  peut toujours relire et bloquer (réglage par projet).
- Les remarques et les refus alimentent les indicateurs du développeur : une remarque qui revient devient une règle du
  contexte (et passe le banc d'essai).

## Bitbucket et Jenkins : ce que l'analyse doit dire

À vérifier à la banque avant d'écrire l'établi (avec le compte qui servira à l'établi, jamais un compte personnel en
dur) :

- **Bitbucket** (serveur de la banque, API REST `/rest/api/1.0/...`) : un jeton d'accès (personnel ou de projet) peut-il
  créer un dépôt dans le projet Bitbucket de l'IA Factory ? Poser les droits de branche (`main` protégée), les relecteurs
  par défaut, ouvrir une pull request, y poser des commentaires, la fusionner ? Les modèles de dépôt existent-ils déjà
  côté banque (nommage imposé, fichiers obligatoires) ?
- **Jenkins** : un nouveau dépôt est-il découvert seul (dossier d'organisation, plugin Bitbucket Branch Source) ou faut-il
  créer le job (API, Job DSL, ou demande à l'équipe DevOps) ? Ce que doit contenir le `Jenkinsfile` (bibliothèques
  partagées de la banque, étapes imposées : Sonar, analyse des dépendances, image) ; qui pousse l'image et comment elle
  arrive sur le serveur de dev (le job de l'intégrateur lit aujourd'hui `a-livrer.json`).
- **Sonar** : projet créé seul au premier passage ? Porte de qualité de la banque ; lire son résultat par l'API.
- **Le serveur de dev** : un nouveau port, un nouveau conteneur, une base PostgreSQL (schéma) : qui les crée, avec quel
  délai ? C'est sans doute là que le « tout automatique » s'arrêtera au début.
- **opencode** : la version installée, l'API de `opencode serve` joignable en local, les permissions configurables.

Le résultat de l'analyse s'écrit dans une suite de ce document, point par point : possible seul, possible avec un droit à
demander, ou à faire par une équipe de la banque. La grille à dérouler : `2026-12-10-atelier-ia-analyse-banque.md`, avec
le script en lecture seule `tools/atelier/analyse-banque.zsh`.

## Les entrées

### Un document de retours (texte et images)
- Texte et images extraits sans modèle (python-docx, pymupdf, python-pptx), dans l'ordre du document, chaque image à sa place.
- Chaque image passe au modèle vision avec le texte qui l'entoure : « que montre cette capture, quel écran, quel défaut ».
  Un document scanné passe par le modèle OCR de la passerelle.
- Le document est découpé en **points de retour** numérotés, chacun cité, puis rapproché des exigences (mots en commun
  comme `questions.similar`, ou un modèle d'embedding de la passerelle, `bge-m3`, si c'est mieux à l'essai).

### Des données d'exemple (Excel, CSV)
- Tout ce qui se calcule est calculé sans modèle (openpyxl) : chaque onglet, la ligne d'en-tête trouvée (pas toujours la
  première), cellules fusionnées, et pour chaque colonne le type deviné (texte, nombre, montant, pourcentage, date, booléen,
  code, identifiant), les vides, le nombre de valeurs distinctes, les valeurs d'une liste fermée, la clé candidate, les liens
  entre onglets.
- Le modèle ne reçoit que **ce profil et quelques lignes** (5 par défaut, réglage du développeur), jamais le fichier. Le
  fichier reste sur l'établi.
- Il propose : le contrat de données (nom métier de chaque champ, type, obligatoire, règle de contrôle, lignes à mettre de
  côté), la déclaration de source au format de la maison (`config/sources/<code>.txt`), les exigences de chargement et de
  contrôle, et le lien avec la Data Platform (charger une fois, s'abonner) quand la source y est.

### Une photo d'un process
- Le modèle vision rend une description structurée : étapes, acteurs, décisions, entrées et sorties. Le PO la corrige
  avant qu'elle serve, puis elle devient des exigences comme un document.
- Honnêtement : un tableau blanc mal éclairé ou une écriture manuscrite donneront des erreurs ; la relecture est obligatoire.

### Une idée, un transcript
- Le texte libre et les transcripts d'atelier suivent le même chemin que le document.

## Les modèles, par tâche

D'après le catalogue de la passerelle (07/12/2026), à confirmer par l'essai de faisabilité :

| Tâche | Modèle proposé | Pourquoi |
| --- | --- | --- |
| Écrire le code (opencode) | `qwen3-coder-next` (256 k jetons, texte) | fait pour le code et l'appel d'outils |
| Lire les images, proposer le plan | `qwen3.8-27b` (texte et vision, 262 k) | le meilleur score du catalogue, voit les images |
| Document scanné | `mistral-ocr-4-ITG` | OCR |
| Rapprocher des exigences | `bge-m3` (embedding) | sans appel de conversation |

Le choix se fait par tâche dans l'écran du développeur, jamais en dur ; un modèle en panne se voit déjà dans la Météo.

## Le contexte, réglé par les développeurs

C'est le coeur de la qualité. Aujourd'hui, ce qui fait marcher les applications est écrit dans les instructions globales,
le `CLAUDE.md` de chaque dépôt, les skills `ui-quality` et `python-perf-audit`, le kit et le socle. L'Atelier le rend
explicite, versionné et mesuré.

- **Trois couches** :
  1. **Les règles de la maison**, communes à toutes les applications : socle, kit UI, tests et marques `EX-nnn`, perf,
     écrans, langue, la liste « à ne jamais faire ». Transcrites depuis ce qu'on utilise aujourd'hui.
  2. **Les règles du dépôt** : son `AGENTS.md`, tiré de son `CLAUDE.md` (opencode lit `AGENTS.md`).
  3. **La demande** : l'exigence, les extraits de specs et du document, le profil de données, les fichiers visés.
- **Versionnées** dans un dépôt `atelier-contexte` ; chaque session note la version utilisée. Côté opencode : la liste
  `instructions` de sa configuration, des **agents** à part (`analyste`, `implementeur`, `relecteur`) avec leurs
  permissions, des commandes prêtes.
- **Un budget par couche** : la taille de chaque couche est mesurée ; au départ d'une session, le contexte ne doit pas
  dépasser un seuil (30 % proposé) pour laisser de la place au travail.
- **Le banc d'essai** (les « tests de chaîne ») : rejouer N exigences déjà livrées sur le commit d'avant elles, et noter
  tests verts, nombre d'essais, taille du diff, jetons, durée. **Un changement de contexte ou de modèle ne passe en service
  que s'il ne fait pas moins bien** sur le banc. C'est aussi ce qui permet de comparer deux modèles ou une nouvelle version
  de cto-office.
- **L'écran du développeur** : proposer un changement de contexte, lancer le banc, comparer, mettre en service, revenir à
  une version d'avant.

## Les jetons

- **D'où ils viennent** : l'API d'opencode donne les jetons de chaque message (entrée, sortie, cache lu, cache écrit) et
  le remplissage du contexte ; l'établi les remonte. Les appels faits par le hub lui-même (lecture, plan) passent par
  `llm.py`, qui les compte.
- **Ce qu'on en montre** : par demande, par exigence, par projet, par personne, par modèle, par jour ; le remplissage du
  contexte de chaque session (alerte au-delà de 70 % : opencode va résumer et perdre des détails).
- **Des budgets** réglés par le développeur : par demande et par exigence. Dépassé, la session s'arrête et le PO le voit.
- Dans la continuité de la page Usage IA d'aujourd'hui.

## Les indicateurs du développeur (à part du PO)

Réussite au premier essai, nombre d'itérations, tests verts, durée, jetons par exigence, renvois du PO et leurs raisons,
régressions trouvées après coup, résultats du banc par version de contexte, établis (en ligne, version d'opencode,
modèle), et les déploiements, qui existent déjà (Release, Météo, tableau de bord).

## L'établi, techniquement

- Une application du socle (Python 3.14, bnp-shared), avec un écran local minimal (état, journal), **v1 sur le poste
  BNP**, cible : une VM avec plusieurs établis (un par projet, ou une file commune).
- Elle n'accepte aucune connexion entrante : elle appelle le hub (`/api/atelier/...`, jeton personnel de l'établi), prend une
  tâche, renvoie les événements.
- Pour chaque tâche : `git fetch`, un **worktree** sur `atelier/D-12-EX-345`, la configuration d'opencode posée
  (contexte, agents, permissions), une session par l'API, les événements relayés, puis `make check`, l'application
  démarrée sur un port libre, les captures (`bnp_ui.responsive`), le diff et ses chiffres.
- **Permissions d'opencode** : écrire dans le worktree seulement ; commandes permises : `uv`, `make`, `pytest`,
  `git status`, `git diff` ; interdites : `git push`, la suppression hors du worktree, tout accès réseau hors de la
  passerelle. **Seul l'établi pousse, après « Accepter ».**
- Aucun secret dans un prompt ; les fichiers de données restent sur l'établi ; au hub ne remontent que le profil et ce que
  le PO a validé.
- opencode **figé à une version**, copiée dans l'Artifactory : si l'accès public se ferme, rien ne change.

## Pour tous les PO : l'Atelier côté serveur (10/12/2026)

Bruno : « c'est bien que ça marche sur mon poste, mais il faudra que ça marche pour n'importe qui ». **Le PO n'installe
rien** : il n'utilise que le hub, dans son navigateur. opencode tourne sur un serveur, piloté par l'établi.

```
PO (navigateur) --SSO--> IA Project Hub (serveur actuel)
                              ^  l'établi vient chercher les tâches
                              |
                  VM « Atelier » (dédiée)
                  +- établi (toujours allumé)
                       +- tâche D-12 : conteneur jetable (dépôt cloné, opencode serve, make check, appli lancée)
                       +- tâche D-13 : autre conteneur (autre PO, autre projet)
                       +- file d'attente au-delà de N tâches en parallèle
                  --> Bitbucket, Jenkins, Sonar (compte de service)
                  --> passerelle LLM, comme nos applications
```

- **Une VM dédiée**, jamais celle qui sert les applications : un agent qui compile et lance des tests ne doit pas pouvoir
  gêner le dev ou la prod. Une des VM du plan d'infrastructure 2027.
- **Un conteneur jetable par tâche** : image avec git, uv, Python 3.14, opencode à une version figée, Chrome (captures),
  PostgreSQL de test. Chaque tâche est isolée et détruite à la fin : deux PO ne se gênent pas, une tâche qui déraille ne
  laisse rien. Au-delà de N tâches en parallèle (réglage), une file d'attente, visible du PO.
- **Pas de GPU** : le modèle est sur la passerelle ; la VM compile et teste. Ordre de grandeur pour quatre tâches en
  parallèle : 8 processeurs, 32 Go (à mesurer à l'essai).
- **Identités** : le PO, par le SSO du hub ; Bitbucket, Jenkins et Sonar voient un **compte de service** « Atelier IA » ;
  chaque commit porte le nom du PO (trace de qui a décidé).
- **Le modèle** : la VM appelle la passerelle avec les identifiants de cto-office (certificats), comme nos applications.
- **Les données d'exemple** : déposées par le PO dans le hub, posées dans le conteneur de la tâche, parties avec lui.
  Leur présence sur cette VM est à faire valider (classification des données).
- **Essayer l'écran** : d'abord les captures, puis le dev après fusion ; ensuite un aperçu en direct par tâche, servi par
  la VM derrière le SSO (un flux réseau de plus, à négocier).
- **Le même établi, deux modes** : sur un poste (l'essai de Bruno) il lance opencode directement ; sur la VM, un conteneur
  par tâche. Le hub ne voit pas la différence : il distribue les tâches.
- **À demander à la banque** : la VM, Docker dessus, le compte de service, l'accès à la passerelle depuis la VM, la
  validation des données d'exemple sur la VM.

## Un projet né dans l'Atelier, de bout en bout

C'est le premier essai (décision du 10/12/2026). L'ordre : **d'abord une application vide qui tourne et se déploie**, puis
le plan. Une coquille qui passe toute la chaîne (Bitbucket, Jenkins, dev) prouve le circuit avant d'y mettre une ligne
de métier.

1. **L'entretien** : le bonhomme pose ses questions (existant) ; le projet est créé en cadrage. Le PO le complète dans
   l'Atelier : nom, clé courte, sujet, personas, sources de données connues.
2. **« Créer l'application »** (PO, validé par le tech admin au début) : une tâche pour un établi.
3. **Le dépôt** : l'établi crée le dépôt sur Bitbucket (API REST du serveur Bitbucket de la banque, dans le projet
   Bitbucket de l'IA Factory), branche `main` protégée (fusion par pull request seulement).
4. **Le squelette**, copié sans modèle de langue depuis le **dépôt modèle** (`modele-appli`, sur le Bitbucket de la
   banque) puis renommé (nom, clé, port) :
   - le socle `bnp-shared` et le kit `bnp-ui` recopiés, comme dans toutes les applications ;
   - FastAPI, Jinja, connexion View as en dev et SSO prêt, rôles (Lecteur, PO, tech admin par `TECH_ADMINS`), `/health`,
     `/health/info`, `/health/details`, `/health/logs`, page de secours, journal technique ;
   - un écran d'accueil au kit (en-tête, menu, menu du compte, repère d'environnement), vide ;
   - Alembic et sa première migration, PostgreSQL pour l'implémentation (règle du 07/12/2026) ;
   - Dockerfile, `docker-compose.yaml` au format du serveur de la banque, `.env.example`, `Jenkinsfile` ;
   - `Makefile` (`make check` : ruff, mypy, tests, couverture), tests de départ marqués, `docs/exigences.md` vide ;
   - `README.md` (ce que fait l'application, la lancer, la livrer), `AGENTS.md` (ses règles pour opencode).
   L'établi lance `make check` et démarre l'application avant de pousser : un squelette qui ne passe pas ne part pas.
5. **Le hub connaît le projet** (décision 3, voir plus bas) : clé, nom, dépôt Bitbucket, port, PO, statut « en
   développement ». Il apparaît à l'accueil, avec ses onglets.
6. **Jenkins** : le job de l'application est créé ou découvert (à analyser), un premier build tourne, l'application vide
   est déployée en dev. Son lien Dev est réglé dans le hub ; la Météo et le monitoring la voient.
7. **Le plan des fonctionnalités minimales** : à partir de l'entretien, l'Atelier propose personas, écrans et premières
   exigences (le MVP), en appliquant ce qu'on fait sans y penser : écrans au kit, droits par rôle, données fictives en dev,
   écran People, aide, contact de l'équipe, deux langues si le projet le demande. Le PO valide ; ce sont les premières
   exigences de `docs/exigences.md`.
8. Ensuite, la construction normale (le parcours d'une demande).

### Le dépôt modèle

- Écrit et éprouvé **ici**, à partir des applications existantes (TPRM Platform, HC Monitoring, le hub) : c'est le seul
  morceau qui part d'ici vers la banque, une fois, puis à chaque nouvelle version (versionné, `modele-appli` v1, v2...).
- Il porte aussi les règles de la maison pour opencode (la couche 1 du contexte) : un seul endroit.
- Le socle et le kit continuent d'évoluer ici. Pour un projet de l'Atelier, leur mise à jour arrive par une pull request
  de l'établi (« recopie bnp-shared 0.41.0 »), relue par les tests et la revue, comme toute autre.

### Le hub connaît les projets nés à la banque

Aujourd'hui, un projet du hub est écrit dans `contenu/projets.py` et relevé sur le poste de développement
(`tools/mesurer.py`). Un projet né à la banque n'y passera jamais. Il faut donc une deuxième sorte de projet :

- **Déclaré en base** (comme les projets en cadrage, `hub_new_projects`), avec son dépôt Bitbucket, son port, ses PO.
- **Relevé par l'établi**, plus par le poste de développement : après chaque fusion, l'établi envoie au hub ce que
  `mesurer.py` relève pour les autres (exigences de `docs/exigences.md`, marques `EX-nnn` des tests, livraisons, README,
  santé : tests, couverture, version du kit), par l'API, au jeton de l'établi.
- Ses pages sont dessinées par l'application du hub à partir de ce relevé, avec les mêmes onglets que les autres
  (Résumé, Spécifications, Exigences, Livraisons, Architecture, Release, Atelier IA). C'est le plus gros chantier côté hub.

## Ce qui existe déjà et sert

Exigences (`EXPO`, historique, validation, fiche, mini-éditeur), vérification par l'IA (doublon, opposition, questions),
captures avant / après, releases et `a-livrer.json`, catalogue et surveillance de la passerelle, jetons personnels et API,
bonhomme et cadrage, transcripts, droits par projet, Usage IA, tableau de bord du tech admin.

## Où vivent les écrans

Dans le hub, où le PO est déjà : un onglet **Atelier IA** dans chaque projet (ses demandes) et une entrée de menu (toutes
mes demandes). L'écran du développeur rejoint la console Tech admin (ou une famille « Atelier » à elle). Attention au nom :
l'onglet **Ateliers** existe déjà (les workshops et leurs transcripts) ; il faudra renommer l'un des deux.

## Les étapes proposées

Réordonnées le 10/12/2026 : le premier essai est un nouveau projet de bout en bout.

0. **L'analyse à la banque** (Bitbucket, Jenkins, Sonar, serveur de dev, opencode) et l'essai d'opencode en serveur avec
   Qwen : une session envoyée par l'API modifie un fichier, les jetons remontent.
1. **Le dépôt modèle**, écrit et éprouvé ici depuis les applications existantes, puis posé sur le Bitbucket de la banque.
2. **Les projets nés à la banque dans le hub** : déclarés en base, relevés par l'API, pages dessinées par l'application.
3. **L'établi, première version** : créer le dépôt, copier le modèle, `make check`, pousser, déclarer le projet au hub,
   déclencher Jenkins. Une application vide en dev : le circuit est prouvé.
4. **Le plan des fonctionnalités minimales** (entretien, personas, écrans, premières exigences) et la lecture des entrées
   (document, Excel, photo).
5. **Construire une exigence** : opencode, `make check`, captures, revue automatique, pull request, Sonar, fusion ; jetons
   et budgets.
6. **Le contexte versionné et le banc d'essai**, l'écran du développeur et ses indicateurs.
7. **Des établis sur une VM**, partagés par plusieurs PO.

## À trancher

Tranché le 10/12/2026 : pas de modèle hybride ; l'Atelier crée le dépôt Bitbucket ; le projet entre dans le hub ; pas de
relecture humaine obligatoire, revue automatique et Sonar.

1. L'établi : le poste BNP d'abord (proposé), ou une VM dès le départ ?
2. Combien de lignes de données le modèle peut-il voir, et le hub garde-t-il les profils (ils contiennent des exemples) ?
3. Les modèles par tâche, après l'essai.
4. Ce que l'analyse Bitbucket, Jenkins, Sonar et serveur de dev dira possible seul, avec un droit, ou par une équipe.
5. « Créer l'application » : le PO seul, ou validé par le tech admin (proposé au début) ?
6. Le nom : « Atelier IA » / « AI Atelier », et le renommage de l'onglet Ateliers.
7. La présentation à la gouvernance : un agent qui lance des commandes sur un poste de la banque et crée des dépôts.

## À ne surtout pas faire

- Laisser l'agent (opencode) pousser, fusionner ou déployer : seul l'établi le fait, après les portes.
- Retravailler ici le code d'un projet né à la banque : les deux dépôts divergeraient.
- Faire écrire le squelette par le modèle de langue : il se copie depuis le dépôt modèle.
- Envoyer un fichier de données entier au modèle.
- Écrire une exigence sans la décision du PO.
- Changer un contexte ou un modèle sans passer le banc d'essai.
- Juger la qualité à l'impression : le banc et les indicateurs.
