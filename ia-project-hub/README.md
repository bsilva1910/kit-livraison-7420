# IA Project Hub

Le portail interne des projets conduits avec l'IA : pour chaque projet, ce qui a été demandé, ce qui a été
construit, ce qui tourne et où. Aucune adresse ni donnée réelle de la banque dans ce dépôt.

À la différence des pages du kit, **ce portail ne contient aucun bloc de code à coller** : il se lit.

## Un projet, pas un dépôt

TPRM a un prototype qui a fait parler le métier et une implémentation qui tourne dans la banque : deux
dépôts, un seul sujet. Le portail est donc organisé par **projet**, et chaque projet montre ses étapes.

**L'architecture décrite est celle de l'implémentation.** Un prototype n'en a pas à défendre : c'est une
maquette, faite pour montrer des écrans, pas pour tenir en production. Un projet sans implémentation le dit,
plutôt que d'afficher une pile qui n'engage rien.

## Ce qu'il affiche

- **L'accueil** : le portefeuille en tuiles (en prototypage, en développement, en production), qui filtrent les
  fiches ; chaque fiche dit le statut du projet, son sujet, son avancement, et un bouton « Accéder à... » ouvre ses
  environnements.
- **Un projet, des onglets** : Résumé (statut, boutons Prototype, Développement, UAT et Production, PO et co-PO avec
  Teams, builds par environnement, chiffres des exigences, usage de la production, santé), Spécifications (Besoin, Specs
  fonctionnelles et détaillées, KSI, Conduite du changement), Exigences (une grille : tri, filtre, regroupement),
  Livraisons, Architecture (le flux du projet et ses connecteurs), Usage IA, Release (tech admin). On choisit le projet
  dans l'entrée **Projets** du menu, qui déroule leur liste.
- **Les spécifications en entier**, telles qu'elles ont été remises : le texte n'est pas réécrit, la mise
  en forme ne fait qu'ajouter la structure. L'en-tête du document (titre, version, date, contexte) devient
  des repères au lieu de s'afficher comme du texte.
- **L'architecture** : la pile des implémentations.
- **La méthodologie** : la AI Product Engineering Methodology, le texte remis, rendu tel quel avec son
  sommaire (`contenu/methodologie.md`).
- **Méthodologie** : un menu qui déroule la méthodologie, l'architecture, le design system, l'usage de l'IA et les
  carrousels **Présentation de la méthode** (la démarche en diapositives) et **Onboarding PO** (à projeter en préambule
  d'un atelier). Ils sont produits par `ai-driven-delivery` et jamais
  réécrits ici ; la relève les recopie.
- **Snow Certif et Power BI** : Snow Certif est relevé comme les autres projets. Power BI n'a pas de dépôt :
  le portail embarque son mode opératoire et le modèle de données de chaque rapport réalisé, sans les
  scripts (ils restent sur le site du kit).
- **Les réglages, projet par projet** : au crayon du Résumé de chaque projet, **quatre liens** (21/10/2026) : Proto
  (le prototype), Dev, UAT et Prod (l'implémentation sur le serveur de dev, de recette et en production ; Prod est
  l'ancien Int (Prod)). Proto et Dev partent de localhost ; UAT et Prod sont vides tant qu'il n'y en a pas. Gardés **dans la base du portail** depuis le 16/10/2026 : réglés une fois, ils valent pour tout le monde sur ce
  serveur, quel que soit le navigateur ou le poste, et une nouvelle livraison ne les efface pas (avant, chaque navigateur
  les gardait pour lui et tout revenait à localhost au premier stockage vidé). Un champ vidé revient à l'adresse du poste.
  Les boutons du Résumé et le menu « Accéder à... » de l'accueil mènent à ces liens (UAT et Prod dès qu'ils sont réglés) ;
  un lien Prod réglé fait passer le projet « en production ».
- **Le logo de la banque** en en-tête, posé sur le poste par la page « Tous les projets » ; le logo neutre sinon.
  Deux logos comme dans les applications : `logo.*` pour fond blanc, `logo-dark.*` pour le mode sombre (sinon celui
  pour fond blanc, sinon le logo neutre pour fond sombre).
- **Le design system** des applications (onglet Design system) : leurs couleurs avec leur usage, la
  typographie, chaque composant tel qu'il s'affiche avec son code, et les règles d'écran. La page vient du kit UI
  commun (dépôt `bnp-ui`) ; le portail prend aussi ses couleurs, donc il suit tout changement de teinte.
- **La santé de chaque application** (onglet Infos) : la version du kit UI qu'elle utilise, et si elle est en retard
  sur la version courante ; l'audit du style ; les pages contrôlées sur cinq largeurs d'écran et les écarts trouvés ;
  les tests réussis et la couverture ; la dernière livraison. Ce qui n'a pas encore été relevé l'est dit, jamais deviné.
- **Le monitoring de toutes les applications** (entrée Monitoring du menu, visible par tout le monde) : sur le serveur
  de la banque, l'état de chaque application lu à l'instant à son adresse `/health/details` : son état d'ensemble, sa
  version et celle du socle, ses connecteurs en erreur et ses sources en retard, ou pourquoi elle ne répond pas. Le
  nom de chaque application mène à son propre écran Monitoring (réservé à l'APS et à l'administrateur technique).
  Deux réglages : `HUB_MONITORING` (`Nom=https://...,Nom=https://...`, dans l'ordre de la page) et `MONITORING_TOKEN`,
  le jeton partagé par toutes les applications du serveur (24 caractères au moins). Pas de Monitoring sur la démo en
  ligne.
- **Une nouvelle exigence challengée par l'IA** (19-20/10/2026) : sur le formulaire d'ajout, « Vérifier avec l'IA »
  donne au modèle de langage de la banque la demande initiale du projet, ses documents de spécification et ses
  exigences, pour qu'elle puisse être développée sans se poser de questions. Il dit si elle **existe déjà**, si elle
  **s'oppose** à une exigence existante, ou s'il faut la **compléter** (les questions qu'un développeur poserait). Puis :
  garder la nouvelle (les existantes cochées sont annulées), garder l'existante (rien n'est enregistré), réécrire ou
  compléter (la proposition du modèle est dans le formulaire). Le bouton n'apparaît que si `LLM_ENABLED=true` (voir
  plus bas).

## Le principe : rien n'est saisi

Les chiffres et la chronologie sont **relevés sur les dépôts voisins**, jamais écrits à la main :

- les documents de spécification sont **copiés** dans `contenu/specs/`, pour que le site posé sur
  le poste soit complet sans les dépôts à côté de lui ;
- la chronologie vient des livraisons enregistrées (`tools/delivery/history`) et de leurs notes
  (`tools/delivery/notes`) ;
- les chiffres viennent des dépôts eux-mêmes (tests, écrans, lignes, commits) ;
- la santé vient de la fiche que chaque livraison écrit dans le site du kit ; tant qu'une
  livraison ne l'a pas écrite, la version du kit est lue dans l'application et le reste s'affiche « pas encore relevé » ;

Une livraison sans note apparaît quand même, avec sa date seule et la mention « Apport non consigné ».
C'est voulu : un trou visible vaut mieux qu'un historique reconstitué après coup.

Seul `contenu/projets.py` est écrit à la main, et seulement pour ce que la relève ne peut pas deviner :
à quoi sert un projet, sur quel port il répond, ce qui le relie aux autres. Les résumés sont repris des
README des dépôts, sans reformulation.

## Produire le site

Les pages se fabriquent sur le poste de développement, à partir des dépôts voisins :

```bash
.venv/bin/python tools/mesurer.py     # relève les dépôts voisins, écrit contenu/releve.py
.venv/bin/python tools/build.py       # écrit les pages dans site/
```

## Une application comme les autres

Depuis la livraison 43, le portail n'est plus un dossier de pages à ouvrir : c'est une application, installée,
lancée et déployée exactement comme les autres applications du kit. Elle sert les pages fabriquées sur le poste de développement, telles
quelles, à chacun selon ses droits.

- **Sur le poste** : la page d'installation (`caravelio.net/kit-apps/ia-project-hub/`) ou la page « Tous les
  projets » posent le portail dans `%USERPROFILE%\ia-project-hub` ; il se lance par
  `tools\local\lancer-local.ps1` (dans le Terminal : `tools/local/lancer-local.sh`) et s'ouvre sur `http://localhost:8801`. Au démarrage, le lanceur affiche le fichier `.env` qu'il lit, la commande pour l'ouvrir et celle pour relancer après un changement (lu au démarrage seulement : Ctrl+C puis relancer). `-Reset` met l'ancienne base de côté dans `data\backups`, jamais effacée. Le logo de la banque se range dans
  `config\branding\`, qu'aucune livraison ne touche Le modèle PowerPoint de la banque (un `.potx`) s'y range aussi : le bouton
  PowerPoint de chaque carrousel du showcase s'en sert (sans lui, un modèle neutre) ; `ia-project-hub check` dit les
  dispositions qu'il y a retenues (ligne « PowerPoint template »).
- **Sur le serveur de la banque**, d'où tout le monde s'y connecte : le zip fait par `tools\local\zip-livraison.ps1`
  suit le format du serveur de la banque (29/09/2026) : la chaîne de l'intégrateur construit l'image avec le
  `Dockerfile` et la pousse dans l'Artifactory, puis `docker-compose.yaml` la lance :

  ```bash
  export ARTIFACTORY_USER='<identifiant Artifactory>' ARTIFACTORY_PWD='<jeton Artifactory>'
  docker build --secret id=ARTIFACTORY_USER,env=ARTIFACTORY_USER --secret id=ARTIFACTORY_PWD,env=ARTIFACTORY_PWD -t <image du compose> .
  docker compose up -d
  docker exec ia-project-hub.<suffixe> ia-project-hub check
  ```

  Aucune adresse hors de la banque : le zip écrit dans le `Dockerfile` (Python 3.14) les dépôts PyPI et les images
  Python et uv de l'Artifactory, et dans `docker-compose.yaml` le registre de l'image, le nom du conteneur et le port
  (8801, un port différent par application), tous tirés de `deploiement-bnp.psd1` du poste (déduits de l'hôte de
  l'Artifactory) ; il refuse toute adresse publique. `uv.lock` ne part pas (ses adresses sont celles du poste) : la
  construction le recalcule depuis l'Artifactory ; l'identifiant et le jeton sont des secrets de construction, jamais
  écrits dans l'image. `docker-compose.yaml` est au format de l'intégrateur : `user 1000:1000`, `read_only`,
  `cap_drop ALL`, `no-new-privileges`, `.env-dev`, `/tmp` en tmpfs, volume `data` (`/app/data`, à sauvegarder),
  `ENVIRONMENT=DEV` (le nom de la banque ; `APP_ENV` n'existe plus) : le portail démarre en serveur de dev.
  Le logo de la banque (`config/branding/`, posé sur le poste) part dans le zip et entre dans l'image : le
  `.gitignore` du zip n'écarte pas ce dossier, celui du dépôt si (le logo n'entre jamais dans le dépôt).
  Le zip ne vérifie plus les paquets dans l'Artifactory et ne demande ni identifiant ni jeton (08/10/2026) ; il
  porte `VARIABLES-A-REPORTER.txt` : les variables de `.env.example` apparues ou retirées depuis le zip précédent, et
  les valeurs sans secret du `.env` du poste, que l'intégrateur recopie dans le `.env-dev` du serveur. L'image n'écrit que dans `/app/data` (sa base) et `/tmp`.

  **Le modèle de langage de la banque**, comme GovCo : par **cto-office**, la librairie du CTO Office, qui n'existe que
  sur l'Artifactory. Le dépôt désigne une doublure pour le poste de développement (`libs/cto-office-standin`, ne
  répond jamais) ; le `Dockerfile` la retire avant `uv lock` et installe le vrai paquet (`--extra llm`). Éteint par
  défaut : `LLM_ENABLED=true` dans le `.env-dev` l'allume, avec les variables de cto-office, **préfixées `LLM_CIB_`
  depuis le 21/10/2026** (sous les anciens noms, sans préfixe, cto-office ne démarre plus le modèle) :
  `LLM_CIB_API_URL`, `LLM_CIB_MODEL`, `LLM_CIB_TOKEN_URL`, `LLM_CIB_CLIENT_ID`, `LLM_CIB_CLIENT_SECRET`,
  `LLM_CIB_CERT_FILE_PATH` et `LLM_CIB_TLS_PRIVATE_KEY` (les deux certificats, fichiers montés dans le conteneur,
  qui tourne en lecture seule), et si besoin `LLM_CIB_MODELS_URL`. Le hub ne les lit jamais : cto-office les prend dans
  l'environnement. `ia-project-hub check` dit, ligne « Language model », si le paquet est là, quelles variables
  manquent (leurs noms), si un certificat n'est pas au chemin donné, et si le service répond. Modèle absent ou en panne : l'écran le dit, l'exigence s'enregistre quand même.

  **Le SSO de la banque**, comme GovCo : OpenID Connect par **sso_cib**, la librairie du CTO Office, elle aussi sur
  l'Artifactory seulement (doublure `libs/sso-cib-standin` pour le poste de développement, retirée par le `Dockerfile`,
  qui installe le vrai paquet par `--extra sso`). Le serveur de dev démarre sans lui (`AUTH_MODE=choose`). Pour
  l'allumer, dans le `.env-dev` : `AUTH_MODE=sso`, `OIDC_ISSUER_URL`, `OIDC_CLIENT_ID` et `OIDC_CLIENT_SECRET` (donnés
  par l'équipe du SSO à l'enregistrement de l'application), `SECRET_KEY`, et `APP_BASE_URL` = l'adresse du portail
  telle que les navigateurs l'ouvrent. L'adresse de retour à faire enregistrer auprès du SSO est `APP_BASE_URL` +
  `/sso/callback` (ou `OIDC_REDIRECT_URI` si l'équipe en a enregistré une autre ; le portail répond à son chemin).
  Facultatifs : `OIDC_SCOPES`, `OIDC_USE_PKCE`, `OIDC_AUTHORIZATION_ENDPOINT`, `OIDC_TOKEN_ENDPOINT` (voir
  `.env.example`). Un réglage obligatoire manquant arrête le démarrage en le nommant. `ia-project-hub check` dit, lignes
  « Sign-in » et « SSO discovery », si le paquet est là, si le SSO répond, l'adresse à enregistrer et l'adresse de
  description que `sso_cib` interroge (à comparer avec celle que donne l'équipe du SSO si la connexion échoue).
- **Sur le poste de développement**, pour le regarder : `uv sync --frozen -p 3.14 --extra web --extra dev`, puis
  `.venv/bin/uvicorn ia_project_hub.ui_web.app:create_app --factory --port 8801`. `make check` passe tout : style,
  types, tests (Python 3.14, comme le poste et les serveurs).

## Kit UI 0.8.0 (10/10/2026)

Demande de Bruno : « mets à jour le kit UI avec ce qu'on a fait dans GovCo et applique-le partout ». Pour le portail :

- la page **Design system** montre le kit 0.8.0 (grille de données, fenêtres, confirmation, bouton de fichier, barre
  de filtres, nouvelles règles d'écran), dans les deux langues ;
- **supprimer une exigence ajoutée sur le portail** se confirme dans la fenêtre du kit (titre, phrase et bouton
  « Supprimer définitivement » / « Delete for good » dans la langue de la page), plus par la boîte du navigateur ;
- **le logo pour le mode sombre** s'affiche enfin dans l'en-tête (avant, le mode sombre n'en montrait aucun) ;
- l'état d'une exigence et les repères de santé sont des **badges du kit** ; le contenu défile dans `main.page` du kit ;
  la phrase sous le nom d'un projet est la `.lead` du kit ;
- plus de phrase d'explication sous les titres de l'accueil et de l'usage IA (« enlève moi tout le baratin »).

Restent tels quels : les filtres Métier / Technique / Tout et À faire / À valider / Validées / Tout (boutons radio en
CSS : les pages sont du HTML statique, ouvrable sans serveur ; la barre `.filters` du kit est lue par un serveur et la
grille du kit écrit ses menus en anglais seulement), et les étiquettes des fiches de l'accueil (`.tag`, dont le badge
cliquable voulu par Bruno le 30/09/2026, que la `.pill` grise du kit ne sait pas dire).

## Livrer une application par le hub (21/10/2026)

Sur le hub de production (`ENVIRONMENT=PROD`, ou `HUB_RELEASE=1` pour un essai), le tech admin dépose le zip de
`zip-livraison.ps1` (menu **Tech admin > Release**) : le hub y lit le dépôt et la version, en déduit le projet, et montre
la version qui tourne dans chaque environnement (monitoring). **Demander en dev**, puis **en prod**. Le job Jenkins de
l'intégrateur lit le disque du serveur, dans le volume des données (`/app/data/releases/`, plus aucune adresse depuis
le 26/10/2026) : un sous-dossier par dépôt avec ses zips (`tprm-platform/tprm-platform-0.79.0.zip`) et, à côté,
`a-livrer.json`, réécrit à chaque dépôt, demande ou mise en service :

    {"genere_le": "2026-10-28T09:30:00",
     "a_livrer": [{"projet": "tprm", "depot": "tprm-platform", "version": "0.79.0", "environnement": "dev",
                   "zip": "tprm-platform/tprm-platform-0.79.0.zip", "sha256": "...", "taille": 1234567,
                   "demandee_le": "2026-10-28T09:30:00", "demandee_par": "Morgan Petit", "en_service_le": null,
                   "po": [{"uid": "a12345", "prenom": "Camille", "nom": "Durand", "email": "camille.durand@..."}]}]}

Pour chaque dépôt et environnement, la dernière version demandée, listée jusqu'à ce qu'une autre le soit : le job la
compare à la version en service (la même = déjà livrée, sinon il livre). `po` nomme le PO du projet et ses co-PO,
déclarés sur Droits d'accès : UID, prénom, nom (ceux que le SSO donne à la connexion ; sinon le nom déclaré, coupé au
premier espace) et e-mail (`""` s'il n'est pas connu) : l'intégrateur les prévient de la mise à jour (demande de
Baptiste Cuchet, 28/10/2026). La mise en service se lit au monitoring (`en_service_le`). Chaque
demande et chaque mise en service est tracée ; les trois derniers zips d'un dépôt restent sur le serveur.

## Revenir à une version précédente (30/10/2026)

Le hub de la banque ramené de la livraison 262 à la 257 ne démarrait plus : la base était en révision 0017, la 257 ne
la connaissait pas, `alembic upgrade head` s'arrêtait sur « Can't locate revision » et le conteneur avec. Le hub étant
celui qui livre, plus rien ne pouvait être livré, lui compris.

- **Une version plus ancienne démarre sur une base plus récente** (`schema.py`) : `init-db` voit que la base est à une
  révision inconnue de cette version, ne migre rien, ne supprime rien et démarre ; `ia-project-hub check` le dit (ligne
  « Database schema »). Revenir à la version récente retrouve la base telle quelle. Jamais de `alembic downgrade` pour
  revenir en arrière : il retirerait les colonnes ajoutées, et leurs données.
- **Une migration n'ajoute que** (une table, une colonne qui accepte NULL ou qui a sa valeur par défaut) :
  `tests/test_schema.py` refuse une migration qui retire, renomme ou modifie. Retirer se décide à part, quand plus
  aucune version en service ne lit ce qui part.
- **La fenêtre de la demande prévient** quand la version demandée ne connaît pas toutes les migrations de celle en
  service (lues dans les deux zips) ; l'audit garde « Retour en arrière : base en ... ».
- **Une livraison ratée ou faite à la main se note** : sur l'onglet Release du projet, **Noter une intervention** sous
  l'état de la demande (« Livrée à la main » ou « Échec », quand, ce qui s'est passé). La demande sort de
  `a-livrer.json` (le job relivrerait sinon la version qui plante) ; l'audit et `historique.json` (`statut` `echec`,
  `a_la_main`, `note`) le gardent. Ne pas modifier `a-livrer.json` à la main : le hub le réécrit toutes les 30
  secondes.

**Si une application ne démarre plus après un retour en arrière** (le hub jusqu'à la livraison 262, les autres
applications tant que leur socle ne le fait pas) :

1. Relivrer la dernière version qui marchait. Pour une application : **Redemander** sa release depuis le hub. Pour le
   hub lui-même, l'intégrateur relance l'image précédente à la main (`IA_PROJECT_HUB_VERSION` du `.env` à côté du
   compose, puis `docker compose up -d`) : la base est intacte, rien à restaurer.
2. Une fois le hub revenu, noter l'intervention sur la demande restée en suspens (« Échec », avec ce qui s'est passé),
   puis sur la relivraison faite à la main (« Livrée à la main ») si elle avait été demandée.

## Exigences : le hub de production fait foi (12/11/2026)

- Seules les exigences du hub de **production** comptent. Sur tout autre hub (dev, poste de développement), la page qui
  ajoute ou modifie une exigence le dit en tête : ce qui y est saisi ne sera pas pris en compte.
- Un texte saisi sur le portail sous un numéro que le dépôt tient est toujours la même exigence, reformulée : elle garde
  ses tests et son état, le texte tapé reste dans son historique. Plus rien à arbitrer à la main.
- Les EXPO créées autrefois par « Autre exigence » reviennent seules à leur EX au démarrage de chaque hub. Le rattachement
  part avec l'export de Tech admin > Synchronisation : l'import le refait sur l'autre hub (ligne « Rattachement » de
  l'aperçu), et un fichier plus ancien ne ramène pas l'EXPO.
- Les deux serveurs ne se parlent pas : passer un changement du dev à la prod reste un export puis un import par le tech
  admin.

## Qui voit quoi

**Tout le monde voit tout** : tous les projets, l'usage de l'IA et ses coûts. **Ce qu'on peut changer dépend du rôle**
(20/10/2026) :

- **Lecteur** : lit, ne change rien. Une personne que le SSO reconnaît et que personne n'a déclarée est lectrice.
- **PO** : ajoute, reformule, annule et **valide** (en masse) les exigences **de ses projets** ; une exigence saisie
  dans une langue est traduite dans l'autre à l'enregistrement, et chaque version est gardée dans son historique.
- **Tech admin** : PO de tous les projets ; gère les droits d'accès (menu **Tech admin**, écran **Droits d'accès** :
  déclarer une personne par son **UID** de la banque, celui que le SSO donne et sur lequel il la reconnaît, son e-mail
  pour le lien Teams, changer son rôle et ses projets, la retirer), voit le **Monitoring** (toutes les applications des
  projets, à leurs liens), livre par **Release** (hub de production) et règle les liens des projets (crayon du Résumé,
  à lui seul). Dans le menu du compte, « Agir en tant que » le fait agir en PO de tous les projets ou en lecteur, puis revenir.
  Un tech admin ne se nomme **que** sur le serveur, par `TECH_ADMINS` (UID de la banque, séparés par des virgules,
  dans le `.env-dev`) : l'écran ne donne que PO et Lecteur, et une personne restée tech admin en base devient lectrice
  au démarrage (30/11/2026). Son UID dans `TECH_ADMINS` suffit : aucune ligne en base n'est nécessaire, et sa
  connexion n'y écrit rien (01/12/2026).

**Connexion** : sur le poste et sur le serveur de dev de la banque (`ENVIRONMENT=DEV`, `AUTH_MODE=choose`), **View as**
choisit parmi les UID de `TECH_ADMINS` (en tête) et les personnes déclarées ; le portail s'ouvre sur le premier UID de
`TECH_ADMINS`, sinon en lecteur (sur le poste et au premier démarrage du serveur de dev, des personnes fictives : deux
PO, un lecteur ; aucun tech admin).
Avec le SSO de la banque (`AUTH_MODE=sso`, seul accepté en production `ENVIRONMENT=PROD`), une page ouverte sans être
connecté passe par le SSO et y revient ; la personne qu'il reconnaît s'affiche dans le menu du compte (son nom, puis ce
que le SSO a donné : identifiant, UID de la banque, adresse) et signe les modifications d'exigences et d'adresses. Le
SSO nomme ; les droits sont ceux déclarés sur le portail. La connexion dure `SESSION_HOURS` (8 h par défaut), puis
repasse par le SSO.

**Langue** : le portail s'ouvre en **English** ; chacun peut choisir **Français** dans le menu du compte, sous le thème ; le choix est gardé par
le navigateur et la page reste la même. Les écrans du portail existent dans les deux langues ; les textes remis
(méthodologie, specs, exigences, notes de livraison, besoins repris des dépôts) restent dans leur langue d'origine.

## Les dépôts relevés

| Projet | Étape | Dépôt | Sur le poste |
|---|---|---|---|
| TPRM | Prototype | `tprm-platform-proto` | 8796 |
| TPRM | Implémentation | `tprm-platform` | 8797 |
| E2E Mapping | Prototype | `e2e-mapping-proto` | 8798 |
| GovCo | Prototype | page de l'atelier, retirée du portail le 27/11/2026 | — |
| GovCo | Implémentation | `govco` | 8012 |
| Snow Certif | Prototype | `snow-certif-proto` | 8000 |
| Snow Certif | Implémentation | `snow-certif` | 8799 |

Ils doivent être posés à côté de ce dépôt (`~/IADev/BNP/`). Un dépôt absent est ignoré, avec un message.

## Ce qui viendra ensuite

La suite des droits, étape par étape : la validation des exigences par le PO de chaque projet, leur ajout et leur
modification (les adresses de chaque livrable sont posées une fois pour tout le monde depuis le 16/10/2026). La copie sur caravelio reste une vitrine, en lecture seule.

## Version

La version de `pyproject.toml` est le numéro de la livraison (`0.<livraison>.0`), écrite par le script de livraison.
Un zip corrigé de la même livraison porte le numéro suivant (`0.<livraison>.1`, `.2`...), dans le zip seulement : le
hub refuse un numéro déjà déposé.
Elle s'affiche en bas du menu du compte, à côté de la version du kit UI : on voit tout de suite quelle livraison tourne.

## Le nombre de requêtes d'une page (26/11/2026)

Socle commun bnp-shared 0.24.0. `tests/test_query_budget.py` ouvre chaque page principale avec peu de lignes en base,
puis avec dix fois plus, et vérifie que le nombre de requêtes ne grandit pas (`bnp_shared.queries`). Une nouvelle page
principale s'ajoute à la liste du test ; une requête dans une boucle se corrige (lire une fois, ranger par clé), jamais
en relevant la marge.

## Kit UI 0.9.0 (12/10/2026)

La copie du kit UI est à jour (0.9.0, tableaux à la manière d'un tableur) ; l'application n'a pas de tableau de ce
type, aucun écran ne change.
