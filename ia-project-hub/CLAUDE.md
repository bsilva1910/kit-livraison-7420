# IA Project Hub — notes de travail

Portail interne BNP : l'historique, les liens, l'architecture et les specs des projets conduits avec l'IA.
Des pages produites par un générateur sur le poste de développement (`tools/mesurer.py` puis `tools/build.py`, dans `site/`), **servies
par une application comme toutes les autres** (depuis le 26/09/2026 au soir, demande de Bruno : « exactement comme
toutes les autres applis ») : FastAPI sur le socle de GovCo, port **8801**, `lancer-local.ps1` sur le poste, image
Python 3.14 + `uv sync` sur la VM de la banque, d'où les PO s'y connectent. Voir [README.md](README.md).

## La règle qui tient tout

**Rien n'est saisi à la main dans les chiffres ni dans la chronologie.** `tools/mesurer.py` relève les
dépôts voisins et écrit `contenu/releve.py`, qui ne se modifie jamais à la main. Seul
`contenu/projets.py` est rédigé, et uniquement pour ce que la relève ne peut pas deviner (rôle, port,
résumé repris du README du dépôt, liens entre projets).

Les documents de spécification sont **copiés** dans `contenu/specs/` par la relève : le site posé sur le
poste doit être complet sans les dépôts à côté de lui. Le `README.md` d'un dossier `docs/specs/` est
exclu : il décrit le rangement, ce n'est pas un document remis.

Une livraison sans note s'affiche « Apport non consigné ». **Ne jamais écrire ces notes après coup** :
ce serait inventer un historique. Le prototype TPRM n'en a aucune, c'est visible et c'est normal.

## Un poste BNP standard, jamais la machine du développeur (29/09/2026)

Bruno : « on fait comme si tout se passait sur un poste BNP standard ». **Aucune page du site ne nomme la machine du développeur** : on dit
« le poste de développement ». Les textes rédigés ici l'écrivent ainsi ; les textes recopiés des dépôts (notes de
livraison, contenu du design system) passent par `sans_mac()` de `tools/mesurer.py` à la copie, comme les emoji. Un
test (`tests/test_pages.py`, `PosteStandard`) refuse le mot dans toute page de `site/`.

## Showcase : les carrousels seulement

`tools/mesurer.py` recopie **trois pages** (la troisième, `donnees.html`, depuis le 12/11/2026 : voir « Le menu
Données ») de `../ai-driven-delivery/site/` (produit par `make site` de ce dépôt) vers
`contenu/presentation/` : `presentation.html` (le carrousel de la méthodologie) et `onboarding.html` (l'onboarding des
Product Owners, à projeter en préambule d'un atelier) ; `build.py` les pose dans `site/presentation/`. **Elles ne sont
jamais écrites ici**, à une retouche près faite à la copie : leur lien « Le site » (`index.html`) ramène à l'accueil
du portail. Le reste du showcase (accueil, pages TPRM, E2E, GovCo, architecture) n'entre plus dans le portail depuis
le 26/09/2026 au soir (Bruno) : ce qu'il dit des projets vit dans leurs pages.

Le menu **Showcase** déroule deux entrées, **Méthodologie** et **Onboarding PO**, qui ouvrent les carrousels.
**Stratégie 2027** (17/11/2026, Bruno : « poser la stratégie et se dire voici ce qu'on va faire pour 2027 ») : un
quatrième carrousel, `strategie.html` de `ai-driven-delivery` (`contenu/strategie.py`, quatorze diapositives dessinées en SVG depuis le 07/12/2026 (retouches du PowerPoint présenté et retours de Jean-Fred : gouvernance et portes, ventilation des VM, Intégration de PPM et SAM, Calendrier ; formes `diamond` et `triangle` dans `SHAPES` de `powerpoint.py`), réordonnées le 02/12/2026 : contexte et raison d'être de la CTO Office IA Factory avec la promesse ; du besoin au run ; l'exemple des deux portes ; qui fait quoi et les briques (Innovation Lab, LLM@CIB, Twin, MCP, connecteurs) ; investir dans l'usine ; IA Project Hub ; l'infrastructure cible (1 VM aujourd'hui, une prod propre, 24 VM fin 2027, nos principes) ; les personnes ; la transition ; ce qu'on fabrique ; la donnée chargée une fois ; ce qui vient. Un PowerPoint **modifiable** (formes natives) en sort au clic, assemblé par le hub depuis le plan qu'écrit `make strategie-pptx` d'ai-driven-delivery, pour être collé dans le modèle de la banque), recopié comme les autres (`PRESENTATION_GARDEES`), ouvert depuis le
menu Méthodologie, en tête des carrousels ; son lien du bas ramène à `methodologie.html`. La page
Méthodologie du portail (le texte) reste une entrée à part.

## Les carrousels en PowerPoint (18/11/2026)

Bruno : « transformer mes showcase en présentation PowerPoint aux couleurs de la BNP, ici dans le IA hub mais de manière
générale ». **Le modèle de la banque (`cib-ppt-template-16x9-basic.potx`) ne sort jamais de la banque** : comme le logo,
il se pose à la main dans `config/branding/` (un `.potx` ou un `.pptx`, ignoré par git, parti dans le zip) ; sans lui, un
modèle neutre (celui de python-pptx en 16:9, titres au vert du kit, rien de la banque). Seules des photos du modèle ont
été vues ici : couverture (Date, [TEAM / PROJECT NAME], [STRICTLY CONFIDENTIAL], image UpSlide), « Slide title » avec
[Subtitle / Key messages] et [Footnote], agenda de huit lignes [#] / [Section title], « Section divider », pied du masque.

- **`make diapos` d'ai-driven-delivery** (`tools/diapos.py`, dans `make site`, Playwright et Chrome comme
  `bnp_ui.responsive`) ouvre chaque carrousel écrit et décrit chaque diapositive dans `site/diapos/<carrousel>.json`, en
  français et en anglais : titre, message clé (`chapo`), pied, sommaire, notes de l'orateur, et soit ses points (corps
  qui n'est qu'une liste : liste, final, devise, plan), soit l'image JPEG de son corps sans la tête (tout le reste).
- **La relève** (`_diapos` de `tools/mesurer.py`) recopie ces fichiers dans `contenu/presentation/diapos/` (5,5 Mo) et
  pose le bouton **PowerPoint** dans les commandes de chaque carrousel décrit (`_bouton_powerpoint`, seconde retouche de
  la copie, avec la langue que le carrousel montre au clic) ; `build.py` les pose dans `site/presentation/diapos/`,
  jamais servi tel quel.
- **L'appli** (`powerpoint.py`, extra `web` : `python-pptx`, qui tire Pillow, lxml et XlsxWriter de l'Artifactory) :
  `GET /presentation/<carrousel>.pptx?lang=` (sinon la langue du portail) assemble au clic couverture, sommaire (huit
  lignes par page, un second agenda au-delà) et une diapositive par diapositive : titre, message clé et pied en texte
  modifiable, points avec les puces du thème, image du corps dans l'espace libre, numéro de diapositive, notes. Aucune
  disposition n'est nommée dans le code : reconnue à son nom quand il le dit, sinon à ses zones ; chaque zone à son
  texte d'invite, sinon à sa place ; une zone vide est retirée, une absente dessinée. Un niveau de confidentialité n'est
  jamais écrit par le hub ; ce que la couverture ne peut pas recevoir va aux notes. Modèle illisible : 500 qui renvoie
  à `ia-project-hub check` (ligne « PowerPoint template » : le fichier et les dispositions retenues). EX-152 ; tests
  `tests/test_powerpoint.py` (un faux modèle bâti comme celui de la banque).
- À regarder au premier essai côté banque : la disposition retenue pour chaque rôle, la taille du message clé.
- **Stratégie 2027 : le PowerPoint modifiable assemblé au clic depuis un plan (02/12/2026**, Bruno : celui du bouton
  sortait « à réparer avec tout en image » ; puis le .pptx recopié dans le dépôt, « méga lourd » : « le créer à la volée
  à partir du carrousel ») : `make strategie-pptx` d'ai-driven-delivery (`tools/strategie_pptx.py`, Python seul) écrit
  `site/diapos/strategie-plan.json` : chaque diapositive forme par forme (cadres, textes, traits, l'infini, pictogrammes
  avec leur tracé SVG), en français et en anglais, sans les valeurs par défaut (200 Ko de texte). `_diapos` de la relève
  le recopie à côté de la description (et retire tout ancien `.pptx`) ; `powerpoint.plan_of` le lit (version 1, sinon
  l'assemblage d'images) et `powerpoint.from_plan` fait le PowerPoint au clic (python-pptx, 0,3 s, 80 Ko) : formes
  natives, titres dans l'espace réservé de « Title Only », polices du thème, pictogrammes en SVG (`asvg:svgBlip`, repli
  PNG transparent ; « Convertir en forme » de PowerPoint les rend modifiables). Modèle de la banque ignoré : à coller
  avec « Utiliser le thème de destination ». Un dessin changé dans le carrousel se reprend dans `strategie_pptx.py`.

## La vidéo de l'IA Factory (02/12/2026)

Bruno : sur **Stratégie 2027**, **Ctrl+Shift+B** ouvre et lance la vidéo (1 min 39, présentée par son avatar, voix Thomas).
`_video` de `tools/mesurer.py` (troisième retouche de la copie, `VIDEOS`) pose le raccourci ; le fichier est
`site/presentation/strategie.mp4` (4 Mo, `build.py` n'y touche pas), servi aux personnes connectées seulement, absent : la
fenêtre le dit. Ailleurs, Ctrl+Shift+B reste le bonhomme. Sources : `ai-driven-delivery/out/video-factory/` (hors git).
**Livrée une fois** : partie avec une livraison, la vidéo s'inscrit dans `.gitignore` (chemin exact) et sort de l'index
(`git rm --cached`) ; `build_delivery.py` (`ignored_videos`) ne la livre plus, et `installer-zip.py` de caravelio ne
supprime jamais un `.mp4` déjà posé. Une nouvelle version : retirer la ligne, livrer, la remettre. Le dépôt de la banque
doit la garder dans son git pour que l'image l'embarque. EX-200 ; test dans `tests/test_powerpoint.py`.

## La méthodologie vit ici

`contenu/methodologie.md` est la **AI Product Engineering Methodology**, le texte de Bruno, repris sans
modification (il vivait sous `caravelio.net/methodology/` jusqu'au 24/09/2026). `build.py` le rend dans
`site/methodologie.html` avec le rendu Markdown maison et un sommaire de ses titres (`#` phases, `##`
sections). Pour une nouvelle version : Bruno colle le texte, on remplace le fichier, rien d'autre.

## Snow Certif et Power BI

- **Snow Certif** : un projet comme les autres, relevé sur `../snow-certif-proto` (prototype, port 8000 par
  défaut : l'application tourne sur un serveur, l'adresse réelle se pose dans Réglages).
- **Power BI** n'a pas de dépôt : le mode opératoire et les rapports vivent dans le site du kit
  (`../../Perso/caravelio/kit-powerbi/`). `tools/mesurer.py` (`_powerbi`) recopie dans `contenu/powerbi/` la page du
  mode opératoire, **sans sa navigation du kit** (fil et onglets, qui renvoient au site), et le
  `MODELE_DONNEES.md` de chaque rapport de `RAPPORTS_POWERBI`. `build.py` pose le mode opératoire sous
  `site/powerbi/` et une page par modèle (`projets/powerbi-<rapport>.html`, paragraphes recollés). **Aucun
  script de rapport** : le portail se lit. La liste des rapports affichés est `rapports` du projet `powerbi`
  dans `contenu/projets.py` ; un nouveau rapport s'ajoute là et dans `RAPPORTS_POWERBI`.

## Réglages : les quatre liens d'un projet, Proto, Dev, UAT et Prod

Depuis le 25/09/2026 (Bruno : « le bouton réglages ne devrait pas être générique mais propre à chaque projet ») il
n'y a plus de page Réglages générale. **Depuis l'atelier du 21/10/2026, plus d'onglet Réglages non plus** : un crayon à
côté des boutons des environnements, en tête du Résumé (`details.menu-local.reglages-crayon`, encadré de
`<!--hub:reglages-->`, retiré pour qui n'est pas tech admin et en ligne) ; plus de bouton « Adresses par défaut » (un
champ vidé revient à l'adresse du poste). Le retour se fait sur le Résumé (`?etat=ok`, crayon ouvert avec son message).
Un formulaire n'enregistre que les livrables de son projet : les autres réglages restent. Une nouvelle livraison du hub
n'efface pas les réglages.

**Quatre liens par projet depuis le 21/10/2026** (Bruno : « une entrée prototype, dev, uat, prod. Pour la prod c'est
l'actuel lien int » ; du 16 au 21/10/2026 : Proto, Dev et Int (Prod) ; avant, une adresse de dev et une de prod par
livrable) : **Proto** (le dépôt prototype, env `proto`, défaut `http://localhost:<port>` de `DEPOTS`), **Dev** (le dépôt
implémentation sur le serveur de dev, env `dev`, même défaut), **UAT** (recette, env `uat`) et **Prod** (env `prod`,
l'ancien Int (Prod)), vides tant qu'il n'y en a pas. **Un projet sans implémentation a aussi Dev, UAT et Prod**
(22/10/2026, Bruno : « je viens de déployer HC Monitoring en dev, j'ai aucun endroit pour le mettre ») : sur le dépôt du
prototype (`Site.deployed` : l'implémentation, sinon le prototype), Dev vide et caché d'office (l'adresse du poste serait
celle du Proto) ; réglé, il compte au monitoring et fait passer le projet « en développement » (EX-090). GovCo Proto
(page embarquée) n'est pas réglable. Les liens s'affichent sur l'onglet Infos (ligne « Liens » : Proto, Dev, UAT et Prod
`hidden` tant qu'ils ne sont pas réglés). Sur la fiche de l'accueil, trois badges cliquables : **Prototype** (Proto),
**Dev** (« Implémentation » jusqu'au 21/10/2026, Bruno) et **Prod** (`.tag-prod`, `hidden` tant que Prod n'est pas
réglé). Migrations : `0005` (`prod` devient `int`, la `dev` d'un dépôt prototype devient `proto`), `0006` (`int`
redevient `prod`) ; rien n'est supprimé.

**Case Actif (22/10/2026**, Bruno : « on n'affiche que l'actif », TPRM avait une adresse de prod sans être en
production) : chaque lien du crayon a sa case, cochée d'office. Décochée, le lien est caché (menu « Accéder à... »,
boutons du projet ; le menu disparaît s'il n'en reste aucun), il ne compte plus pour le statut.
**Monitoring et Release lisent quand même tout lien renseigné, actif ou non** (01/12/2026, Bruno : « la partie active,
ça permet juste de savoir si on les affiche en prod sur l'IA Hub ou dans le portal ») : `adresses.monitored`
(Monitoring, Logs, Release, le veilleur par `/health/flotte`) ; un Proto ou Dev éteint sans adresse n'est pas lu (pas de
repli sur l'adresse du poste). L'Architecture et l'usage du Résumé gardent les seuls actifs. EX-195. Colonne `active` de `hub_addresses` (migration `0011`, les adresses d'avant
restent actives) ; une ligne à `url` vide = Proto ou Dev éteint à l'adresse du poste. `adresses.read` rend `""` pour un
environnement éteint (`switched_off`), `adresses.stored` les adresses et l'ensemble des éteints (pour le crayon). Le
formulaire porte la marque `actifs` : sans elle (page d'avant), tout reste actif.

**En base depuis le 16/10/2026** (Bruno : « quand je mets à jour les liens dev / int sur chaque projet, ils restent et ne
reviennent pas à localhost » ; avant, `hub.js` les gardait dans le `localStorage` du navigateur : autre navigateur, autre
poste ou stockage vidé, et tout revenait à localhost). Table `hub_addresses` (migration `0004` : dépôt, env, adresse,
qui, quand ; `adresses.ENVS` = `proto|dev|uat|prod`), module `adresses.py` : `read`, `save` (champs `proto:<dépôt>` /
`dev:<dépôt>` / `uat:<dépôt>` / `prod:<dépôt>` du formulaire,
vide = ligne retirée, bouton `defaut` = toutes retirées, une adresse commence par `http://` ou `https://`), `served`
(la page telle que `build.py` l'écrit, avec les adresses : chaque lien `a[data-adresse][data-env]` envoyé vers la
sienne, libellé gardé, UAT et Prod montrés ; les champs du formulaire remplis ; `<!--hub:csrf-->` remplacé par le
jeton ; le message dans `#etat` ; la marque `data-adresses="serveur"` sur `<main class="page">`). Le formulaire de
`build.py` est `method="post" action="../reglages/<projet>"` ; route `POST /reglages/<projet>` (jeton CSRF, projet
connu, 404 en ligne comme l'onglet), retour sur l'onglet avec `?etat=ok|defaut` ; une adresse refusée rend l'onglet
avec le motif dans `#etat`. `hub.js` ne touche à rien quand la marque est là ; il garde le `localStorage` (clé
`hub-adresses`, `{dépôt: {proto, dev, uat, prod}}` ; une ancienne `dev` d'un prototype est relue comme Proto, une
ancienne `int` comme Prod) pour une page ouverte depuis un dossier, sans l'application. En ligne, `pages.online` retire
UAT et Prod (le badge Prod de l'accueil compris). Tests `tests/test_adresses.py` (migration comprise).

## Les prototypes d'une seule page sont embarqués

**GovCo Proto retiré le 27/11/2026** (Bruno : « on n'en a plus besoin ») : `PAGES_PROTO` est vide, plus de page
`prototypes/govco.html` ni de lien Prototype sur la fiche et l'en-tête de GovCo ; `prototype_retire` de
`contenu/projets.py` garde ses exigences comme tirées d'un prototype. Le mécanisme reste pour un autre prototype d'une
seule page. Ce qui suit décrit ce qu'il faisait.

GovCo Proto n'avait pas de dépôt : c'est la page de l'atelier, servie par le site du kit
(`../../Perso/caravelio/kit-apps/govco/proto/index.html`). Bruno la veut aussi côté banque (24/09/2026) :
`tools/mesurer.py` la copie dans `contenu/prototypes/govco.html` (table `PAGES_PROTO`, clé = projet) et
`build.py` la pose dans `site/prototypes/`. L'onglet Infos du projet la lie (« Ouvrir le prototype », nouvel onglet du navigateur). Comme la présentation, la page n'est **jamais écrite ici**. Le livrable d'atelier contient
des emoji ; la copie du portail n'en garde aucun (Bruno, 26/09/2026 : le portail est aussi servi par le serveur de
dev de la banque) : `sans_emoji()` de `tools/mesurer.py` les retire à la copie, conteneur d'icône compris, et
garde le panneau attention et les flèches et croix typographiques. La page du kit, sur caravelio, reste telle quelle.

## Le thème de saison (kit 0.13.0, 30/10/2026)

Bruno : « on pourrait assigner le thème dans les settings d'IA Hub pour définir le thème associé à seasonal pour tout le
monde ». Chacun choisit **Saison** dans le menu du compte (Clair / Sombre / Saison) ; la saison qu'il montre se règle
sur l'écran **Thème de saison** du menu Tech admin (`/admin/saison`, en ligne aussi) : Automatique (le calendrier du kit,
`bnp_ui.season`), l'une des seize saisons (kit 0.15.0, avec un aperçu de chacune) ou Aucune. Table `hub_settings` (migration `0018`, une ligne par
réglage, clé `saison` ; rien d'enregistré = Automatique), module `saison.py`. **`/saison.json`** la donne, ouvert sans
connexion comme `/health/info` et lisible depuis les pages des autres applications (`Access-Control-Allow-Origin: *`,
rien d'autre dedans que le nom d'une saison ; une base qui ne répond pas dit `auto`). Chaque application le nomme dans
ses pages (`bnp_ui.season.source(HUB_URL)`) ; le hub nomme le sien au moment de servir (`pages.seasoned`, avant
`theme.js` : `build.py` écrit les pages sans lui, comme le repère d'environnement), avec `data-fresh` sur l'écran juste
après un changement pour que `theme.js` relise aussitôt (sinon il garde la saison un quart d'heure). Le `theme.js` du
portail et `seasons.js` (`site/assets/`) viennent du design system recopié par le relevé. Fait le 30/10/2026 sur une
branche à part, fusionné dans `main` le 02/11/2026 (Bruno : « je ne vois aucun écran ») : numéros repris, EX-130, EX-131.


## La documentation d'un projet (30/11/2026)

Bruno, pour la communication de la première version officielle de HC Monitoring et de TPRM Platform : « une présentation
fonctionnelle du MVP assez simple et claire (l'équivalent de deux pages pdf max) et un guide utilisateur pour chaque type
de rôle (GOC seul pour TPRM, Central Finance et Manager pour HC Monitoring), une présentation BNP, sous chaque projet dans
une section dédiée ». Onglet **Documentation** (`-documentation`, juste après Résumé, `ONGLETS_PROJET`), affiché seulement
quand le projet a des documents : une carte par document (public, résumé, version, Ouvrir). Chaque document a **sa page**
(`projets/<projet>-doc-<nom>.html`, l'adresse à mettre dans la communication ; anglais par le cookie de langue comme le
reste) : bandeau au filet vert du kit avec le logo de la banque (`logo-banque.png`, repli neutre), projet, titre, public et
version, puis le texte ; bouton **Imprimer ou enregistrer en PDF** (`data-imprimer` de `hub.js`) ; `@media print` de
`hub.css` en A4 sans en-tête, onglets ni boutons (l'en-tête et le pied : la règle d'impression du kit ; le bandeau DEV du
serveur de dev reste, `.env-banner` étant une pièce du kit). Les textes : `contenu/redaction/<projet>-doc-<nom>.md` et leur
`.en.md`, en-tête entre deux `---` (`titre`, `public`, `ordre`, `resume`, `version`), rédigés par Claude depuis les README,
exigences et gabarits des dépôts, libellés des écrans en anglais comme dans les applications. Présentations : 2 pages A4 ;
guides : 2 à 3 (mesuré avec Playwright). **Des écrans dans chaque document** (Bruno, même jour : « c'est dense en texte, un peu d'écran en exemple serait bien ») : une ligne `![légende](fichier.jpg)` devient une figure (`corps_document`), l'image prise dans `contenu/documentation/<projet>/` (posée par `poser_documentation` dans `site/documentation/`) : captures des applis lancées sur leurs données fictives (configurations `hc-monitoring-doc` et `tprm-platform-doc` de `.claude/launch.json`, le PostgreSQL de test), 1440 px recadrées, JPEG 1200 px, bandeau DEV retiré ; textes raccourcis autour. **Le logo BNP Paribas dans ces captures, à la demande de Bruno (30/11/2026 : « Oui, dans les captures »)** : seule exception à « le logo de la banque n'est jamais dans ce dépôt », et donc aussi sur la démo de caravelio. Il est servi au navigateur de capture à la place de `/brand/logo` (route Playwright), jamais posé dans `config/branding/` des applis ; la source est `bnp-logo.png` du kit Power BI de caravelio, recadré. `documentation()`, `onglet_documentation()`, `page_document()` de `build.py` ; les
annexes d'`ecrire_onglets` portent désormais leur titre. EX-168 ; tests `tests/test_documentation.py`. **Jamais le tech admin ni les administrateurs** dans ces documents (Bruno, même jour : « c'est de la comm pour les vrais utilisateurs »). Un nouveau document :
un fichier de plus, rien d'autre. Une nouvelle version d'une appli : relire son guide (les écrans bougent vite).

## Le calendrier de l'avent de l'IA Factory (30/11/2026)

Bruno : « un calendrier de l'avent de l'IA factory, avec des petites portes qui s'ouvrent et qui affichent des nouveautés
de l'IA factory tous les jours », sur **`/adventcalendar`**, « un truc superbe en HTML5 avec de l'animation et des couleurs
de Noël ». Ouvert à tous, **par le SSO comme toute page** (Bruno, 30/11/2026 : « tout le monde se connecte vu que c'est
du SSO ») : la personne est nommée, ses portes ouvertes sont gardées (`visites.py`, EX-179), son prénom pré-rempli. Les 24 portes sont dans **`avent.py`** (`DAYS`, en
français et en anglais : titre, accroche, texte, pour qui, lien), chacune faisable en un jour ; la 1 = le CTO Office Portal
(`/portal`, Bruno), la 2 = le thème de Noël (Bruno), la 22 = **Data Platform** (Bruno ; le gros morceau, commencé dès le
1er). Une porte peut porter des **étapes** (`etapes`, liste numérotée, `**gras**` du mini-éditeur), un texte après
(`suite`), son **bouton** (`bouton`) et un projet dont elle ouvre le lien **Prod** réglé dans le hub (`prod`, lu au
service par `vitrine.prod_link`, sinon son `lien`) : la 1 présente le portail puis l'« offre » (Ouvrir mon cadeau), la 2
guide en trois étapes vers Saison, la 22 fait la visite guidée de la Data Platform en six temps (validées par Bruno le
30/11/2026 ; les 3 à 23 sont encore à affiner). Une porte s'ouvre **à son jour** (heure de l'image), `avent.doors` : rien d'une porte fermée n'est écrit dans la page ;
`?apercu=1` les ouvre toutes pour un tech admin, **depuis son menu Tech admin** (« Calendrier de l'avent », EX-174) ;
une porte ouverte en aperçu n'est pas gardée (`data-apercu`), la surprise reste entière à la vraie visite. **Aucun lien vers le portail sur le calendrier** (le portail est le cadeau de la porte 1, Bruno :
« pas de blagues ») ; **le portail mène au calendrier à partir du 1er décembre**, tout le mois (`avent.on_portal`). Placées dans le désordre (`PLACES`), 1, 13 et 20 larges, le 24 double
porte nouée d'un ruban. **Un monde à part** : `site/assets/avent.css` (couleurs de Noël en propriétés, Fraunces servie
depuis `site/assets/fonts/`, licence OFL à côté) et `avent.js` (neige en canvas, paillettes à l'ouverture, portes ouvertes
gardées dans `localStorage` « hub-avent ») ; chargés par la seule page, `hub.css` reste aux jetons du kit. Gabarit
`avent.html`, route `advent_calendar` de `app.py` (`advent_day` de `create_app` pour les tests). EX-173 ; tests
`tests/test_avent.py`. Configuration `hub-avent` de `.claude/launch.json` (port 8811, `TECH_ADMINS=TECH`) pour regarder.
**Vingt et une portes depuis le 03/12/2026** (Bruno : « merger les cases du weekend ») : 5-6, 12-13 et 19-20 sont une
seule porte de deux jours (`fin`, large), ouverte le premier ; `BY_DAY`, `label`, `last_day` ; larges aussi : 1, 14, 22.
18 = « L'IA à la banque », 19-20 = « Demande d'accès », 22 = Data Platform, 23 = « Vrai ou faux : l'IA », 24 = la carte de
vœux ; « Votre avis » est au 8. Plateau sans trou sur six colonnes (30 cases) comme sur quatre (32 : la 24 y prend trois rangs), tenu par un test.

## L'élection (porte 11) et Vrai ou faux : l'IA (porte 23), 03/12/2026

- **Écrans et routes à part** : `ui_web/avent_jeux.py` (`Hub`, `parts`, `mount`), `site/assets/avent-jeux.css` et `.js`,
  `app.py` n'a que le branchement. Migration `0034` (`hub_advent_hearts`, `hub_advent_answers`). Jamais en ligne.
- **L'élection** (`election.py`, `avent_election.html`, EX-232) : trois coeurs par personne, un seul par porte, aux portes
  déjà ouvertes jusqu'à la 18, du 11 au 18 compris ; repris, le coeur reste en base sur la porte 0. Avant le 11, essais du
  tech admin (`trial`). Podium (`avent_podium.html`, EX-233) en tête du calendrier à partir du 21, à la place de la
  section ; ex aequo sur la même marche, la suivante sautée (1, 1, 3). Avant le 21 l'aperçu ne compte que ses propres
  essais. Le journal technique ne dit rien d'un vote.
- **Vrai ou faux** (`vrai_faux.py`, `avent_vrai_faux.html`, `/adventcalendar/vrai-ou-faux`, EX-234) : dix affirmations
  (`STATEMENTS`, FR et EN, générales, rien sur la banque), la première réponse reste ; la part des collègues à partir de
  cinq réponses (`FEW`). L'explication n'est dans la page qu'une fois la réponse donnée. Essais du tech admin avant le 23,
  à recommencer.
- Tests `tests/test_avent_jeux.py`.

## La neige à la demande (porte 4, 4 décembre 2026)

Bruno : « il faut pouvoir taper snow ou neige dans n'importe quel écran ou appli déployé en prod ». Le mot est dans le
`theme.js` du kit (0.19.0, du 4 au 24 décembre, `?neige=1` ou `<html data-neige-apercu>` avant) ; depuis le kit 0.21.0 la
neige tombe aussi au-dessus d'une fenêtre ouverte et du plein écran, et une case ou un bouton qui garde le focus ne
l'arrête plus. **Les pages recopiées n'ont pas `theme.js`** (carrousels, mode opératoire Power BI) : `pages.snowed` leur
pose au service `assets/neige.js` (la part neige de `theme.js`, tirée par `neige()` de `build.py`, jamais écrite à la main)
et `assets/neige-page.js` (couleurs des flocons ; touches s et n du carrousel défaites une fois le mot fini). Rien ne
bouge avec `prefers-reduced-motion`. EX-208 ; tests `tests/test_neige.py`.

## Votre avis en un clic et le sondage du mois (porte 8, 8 décembre 2026)

- **Pouces** (`avis.py`, `portail_avis.html`, EX-212) : sur chaque carte du CTO Office Portal, pouce levé ou baissé
  enregistré au clic, un mot (300 caractères) dans une fenêtre ; un avis par personne et par application
  (`hub_feedback`, migration `0027`), retiré = la ligne reste. Pour tous à partir du 8 décembre ; avant, le tech admin
  seul en aperçu, ses avis sont des essais (`trial`) que personne d'autre ne voit (en production, la bascule Aperçu /
  Vue des utilisateurs les cache).
- **Lecture** (EX-214) : bloc « Avis des utilisateurs » du Résumé (`<!--hub:avis:clé-->`, `avis_recus.html`), au PO du
  projet et au tech admin ; les autres ne voient rien.
- **Sondage du mois** (Bruno, 03/12/2026 : « un avis qui soit régulier », « les 5 premiers jours du mois, à chaque
  connexion » ; `sondage.py`, EX-213) : du 1er au 5, en décembre 2026 du 8 au 12. Trois questions de 1 à 5 étoiles et un
  champ libre, une réponse par personne et par mois (`hub_survey_answers`). La fenêtre s'ouvre seule sur l'accueil du hub
  et le portail (`with_survey`), une fois par jour (cookie) tant que la personne n'a pas répondu.
  **Fermée** (bouton, Échap, voile), elle ne revient plus du mois ; **Répondre plus tard** la repropose le lendemain (Bruno,
  même jour) : `hub_survey_choices` (migration `0028`), valable dans toutes les applications. `?sondage=1` la rouvre.
- **Dans les autres applications** (EX-259, Bruno le même jour) : `theme.js` du kit (0.22.0, `<meta name="bnp-ui-survey">`)
  demande `/survey` à son application, qui passe au hub (`bnp_shared.survey` 0.36.0, `POST /health/sondage` au
  `MONITORING_TOKEN`, à `HUB_URL`) ; une réponse donnée quelque part vaut partout, colonne `source` (migration `0028`) et
  moyennes par application au compte rendu. Branchées : TPRM Platform, GovCo, HC Monitoring.
- **Compte rendu** (EX-215) : Tech admin > Avis du mois (`/admin/avis`) : moyennes par mois et écart, réponses, pouces
  par application. `?sondage=1` l'essaie hors de ses jours, sans compter.
- Jamais en ligne, jamais un mot dans le journal technique. Tests `tests/test_avis.py`.

## Le personnage de Noël dans le badge (porte 9, 9 décembre 2026)

Bruno : « le quiz personnage, et ça crée une tête d'avatar qui remplace les initiales du badge ». `/adventcalendar/personnage`
(`ui_web/personnage.py`, gabarit `personnage.html`, `personnage.css` et `.js`) : six questions, huit personnages
(`avatars.py`, `HEADS` et `QUESTIONS` ; 2 points et 1 point par réponse, chacun trois fois, réponses jamais gardées), « Adopter
cette tête », répartition de l'équipe sans les noms. Dessins originaux dans **`site/assets/tetes.svg`** (un `<symbol>` par tête,
sans jeton ni identifiant partagé), chacune à `/avatars/<clé>.svg`, ouverte sans connexion. Badge : `visage` de
`menu_compte.html` (`.avatar-tete` de `hub.css`, sans le bonnet de saison) ; menu du compte : refaire le quiz, revenir aux
initiales. Table `hub_advent_characters` (migration `0031`, une ligne par personne, essais du tech admin à part avant le 9).
Pour la carte du 24 : `avatars.participants(db)`. Une page au monde du calendrier : `advent_page` de `app.py`. Jamais en ligne.
EX-224 à EX-226 ; tests `tests/test_personnage.py`. **Le 09/12/2026** (Bruno) : la répartition montre le descriptif de chaque tête (`.perso-desc`) ; le `/hub` du hub n'envoie plus `avatar` (le serveur dessine déjà le badge, `img.avatar-head` : le kit en posait une seconde, et gardait 5 minutes une tête retirée) ; les autres applications la reçoivent toujours.
## Une question au PO et la demande d'accès (portes 10 et 19, décembre 2026)

- **Question** (`questions.py`, EX-227 à EX-230, `hub_questions`, migration 0032) : depuis la carte du portail,
  `/portal/<clé>/questions` ; avant l'envoi, les questions déjà répondues qui ressemblent (`similar` : mots en commun, sans
  modèle ; publiées ou siennes). Rien n'est public d'office : le PO publie la paire dans la FAQ, reformulée, sans l'auteur.
  **Dépôt réutilisable** : `questions.ask(db, login, nom, projet, texte, quand, trial, source)` (appelant : qui demande est
  prouvé par lui, et `trial=questions.trying(jour)`).
- **Demande d'accès** (`acces_demandes.py`, EX-231, `hub_access_requests`, 0033) : carte qui dit « pas encore accès » (sans
  SSO : toutes) ; attente, acceptée (à ouvrir par le PO, lien `SCREENS`), refusée, ouverte (notée par le PO). Le hub n'ouvre rien.
- **PO** : `/demandes` (`ui_web/demandes.py`, `Tools` prêtés par `create_app`), compteur « n en attente » dans l'en-tête.
  Avant le jour : essais du tech admin seuls ; jamais en ligne, aucun mail. Tests `tests/test_demandes.py`.
## Ce que le hub apporte à chaque écran (portes 14, 16, 17 et 21)

Un seul canal (`espace.py`, `ui_web/espace_routes.py`, bnp-shared 0.37.0 `hub.py` et `usage.py`, bnp-ui 0.23.0) : chaque
application sert `/hub` (GET, POST) et pose `<meta name="bnp-ui-hub">` ; elle demande au hub **`POST /health/espace`**, au
`MONITORING_TOKEN`, ce qu'il a pour la personne connectée. Le hub décide seul de ce qui est ouvert (`espace.opened` : la
porte, ou un UID de `TECH_ADMINS` en aperçu), jamais en ligne ; ses pages passent par son propre `/hub`. EX-240.
- **Aide** (14, EX-241) : « Besoin d'aide ? » en bas de l'écran et au menu du compte ; `/aide` au PO et au tech admin
  (`hub_help_requests`, 0038) ; l'adresse sans `?`, jamais de capture ; 20 par personne et par jour ; avant le 14, essais.
- **Préférences** (16, EX-242, `hub_preferences`, 0039) : thème et langue. Le dernier choix gagne ; un choix pas encore dit au
  hub reste dans le navigateur. Les autres applications sont en anglais seulement : la langue n'y touche que les fenêtres
  du kit (aide, nouveautés).
- **Nouveautés** (17, EX-243, `hub_news_seen`) : exigences fonctionnelles livrées depuis la version vue, trois lignes ; une
  exigence qui dit « à partir du N décembre » attend ce jour. Non traduite, elle paraît en français.
- **Usage** (21, EX-244) : chaque application compte (`DATA_DIR/usage.db`, des marques à clé) ; `/portal/usage` et le
  Résumé, montrés le 21. Après un changement de `SECRET_KEY`, une personne compte deux fois.
- **Tête** (EX-245) : `Tools.head` d'`app.py` (`espace.no_head` en attendant) donne le SVG ; hub le 9, partout le 16.
## Quoi de neuf ? et L'IA à la banque (portes 17 et 18, 17 et 18 décembre 2026)

Deux pages du CTO Office Portal, pour les personnes connectées ; avant leur jour, le tech admin seul en aperçu ; jamais en
ligne. Routes dans `ui_web/pages_portail.py` (`register`, appelé par `create_app` avant `/portal/{key}`).

- **Quoi de neuf ?** (`/portal/nouveautes`, `journal.py`, EX-253) : un jour et une application par entrée ; une mise en
  production (releases vues en service en prod) dit les exigences **fonctionnelles** passées en production depuis la
  précédente, coupées à leur premier aparté (parenthèse, point-virgule) ; la première suivie ne liste rien ; les
  incidents clos de la prod, leur durée, jamais leur cause. Rien n'est saisi. Une exigence non validée par son PO n'y
  est pas. `journal.of_version(db, site, projet ou dépôt, version, langue)` (EX-254) : la seule fonction que lit la
  fenêtre des nouveautés des applications.
- **L'IA à la banque** (`/portal/ia`, `outils_ia.py`, EX-255 ; écran `/admin/ia`, EX-256) : outils, règles d'or et nos
  applications qui utilisent l'IA (modèle allumé d'après leur monitoring, lu en arrière-plan, ou texte du tech admin).
  **Aucun outil ni règle n'est jamais semé ni inventé** : la page part vide, Bruno donne la liste. Français et anglais
  ensemble ou rien. Tables `hub_ai_tools`, `hub_ai_notes` (migration `0037`) ; retiré = la ligne reste.
- Tests `tests/test_pages_portail.py`.
## La carte de vœux (porte 24, 24 décembre 2026)

Bruno : « un petit mot pour souhaiter bonnes fêtes via une jolie carte de vœux, et sur 2027 avec l'IA ». `/adventcalendar/voeux`
(`voeux.py`, `voeux.html`, `voeux_paysage.html`, `site/assets/voeux.css` et `voeux.js`), du 24 décembre, aperçu du tech
admin avant (`?apercu=1`), jamais en ligne, rien en base. Deux volets se rabattent : le mot (`MESSAGE`, validé par
Bruno le 03/12/2026) à gauche et à droite, le paysage au milieu, avec les vraies boules de `sapin.placed` (place et couleur seulement).
**Les têtes : une seule fonction à brancher, `voeux.heads(db)`** (chacune l'intérieur d'un SVG 100 x 100, couleurs en
attributs, sans nom ni id) ; vide, un bonhomme de neige et des cadeaux. Le dessin n'a que des couleurs en attributs : le
PNG (canvas, `voeux.js`) n'a pas de feuille de style ; `data-hors-image` et `title` n'y vont pas. EX-257, EX-258 ; tests
`tests/test_voeux.py`.

## La boîte à idées, en mode sapin (porte 7, 7 décembre 2026)

Bruno : « la boîte à idées, en mode sapin ». Page `/portal/idees` du CTO Office Portal (entrée « Boîte à idées » de son
menu), `idees.py`, `ui_web/idees_page.py` (routes, `Hub` = ce que `app.py` prête), `portail_idees.html`, `idees.css`
et `idees.js` (chargés par cette page seule). Redessinée le 03/12/2026 (Bruno) : les idées à gauche en colonne (24 par
page), à droite un grand sapin illuminé (`idees.tree`) ; une idée = une boule de la couleur de son application (or :
nouvelle, argent : toutes), à une place gardée (`idees.balls`, 600 places) ; cliquer l'une balance ou montre l'autre.
Déposer, « Moi aussi », réponse du PO (tech admin pour une nouvelle application), retirer ; les lignes restent
(`hub_ideas`, `hub_idea_supports`, migration 0030). Répondue, une idée ne change plus d'application. Connecté seulement,
jamais en ligne, jamais un mot au journal technique ; avant le 7, essais du tech admin (`trial`). Transformer une idée en
exigence : pas fait. EX-264 à EX-267 ; tests `tests/test_idees.py`.

## La météo des applications (porte 3 du calendrier de l'avent, 03/12/2026)

Sur chaque carte du CTO Office Portal (applications en production seulement, `vitrine.shown`), un badge du kit dans son
en-tête : **Disponible**, **Perturbée**
(fiche `warning`/`error`, erreur serveur, ou incident ouvert), **Indisponible** « depuis 10 h 20 » (503 de la page de secours,
personne n'écoute, ou incident `injoignable`/`pas-demarre`/`http` ; l'heure de l'incident, sinon la première lecture en
panne), **État inconnu** (pas de réponse en 1,5 s). Lu sur `/health/info` sans jeton (`vitrine.read_state`), gardé une minute
par adresse pour tous (`vitrine.States`) ; le hub est lu comme les autres pour son temps de réponse (02/12/2026), mais reste Disponible s'il ne se joint pas lui-même (il sert la page). L'incident en cours (« nous y
travaillons ») et la prochaine maintenance (prod ou `*`) viennent de `hub_incidents` / `hub_maintenances`
(`incidents.under_way`, `incidents.maintenances`), une requête chacune. En tête, la synthèse en badges du kit (des points sur le vert foncé ne se lisaient pas), qui mène à **la page Météo**
(`/portal/meteo`, gabarit `portail_meteo_page.html`, entrée « Météo » du menu du portail) : un tableau, chaque
application, son badge, ce qu'il faut savoir. Badge, synthèse et notes : macros de `portail_meteo.html`, en-tête commun
`portail_entete.html`. Rien de technique.
`tests/conftest.py` imite `vitrine.read_state` pour tous les tests (aucune lecture réseau) ; un test passe
`create_app(..., state_reader=...)`. **Pour tous à partir du 3 décembre 2026** (`avent.revealed(vitrine.DOOR, jour)`, jour
de `advent_day`) ; avant, le tech admin seul (`user.may_switch`), avec la mention « Aperçu : visible de tous le 3 décembre
2026 », et aucune application lue pour les autres (la page Météo répond 404). EX-180 ; tests `tests/test_meteo_portail.py`.

**Ouverte à tous en production le 3 décembre 2026 à 0 h** (Bruno, 01/12/2026 : « le 2 à 0 h », repoussé le 02/12/2026 : « à partir du 3 à minuit ») : `vitrine.WEATHER_FROM`, `weather_in_prod(jour)` (jour = `advent_day` des tests, sinon aujourd'hui) ; avant, aperçu du tech admin (`WEATHER_IN_PROD`, retiré). Les tests en production repoussent la date (`en_production`).

**Bulletin météo et serveur (01/12/2026**, Bruno : « 4 éléments qui disent sévère, c'est un peu léger, ça fait pas très
météo », et « récupérer des indicateurs de la charge machine, de la machine de prod », « la taille de la base »). La page
Météo devient un bulletin : en tête un ciel (`vitrine.sky_of` : le pire état ; soleil, éclaircies, orage, brouillard,
pictogrammes SVG `picto` de `portail_meteo.html`, couleurs du kit) et sa phrase (`ciel_titre`), « n/N applications au
soleil » ; une prévision par application (pictogramme, badge, **temps de réponse** mesuré par `States._timed`, notes, et
les **sept derniers jours** tirés des incidents du veilleur, `vitrine.days_before` + `incidents.lived_since`). Puis **le
serveur** qui sert le hub (`machine.py`) : relevé par la tâche `watching` du `lifespan` (5 s après le démarrage, puis
toutes les 5 minutes, toujours allumée), table `hub_machine_samples` (migration `0026`, gardée 7 jours) : processeur
(`/proc/stat`, moyenne depuis le relevé d'avant), mémoire (`/proc/meminfo`), disque de `DATA_DIR`, durée d'allumage, et la
base (PostgreSQL : `pg_database_size`, connexions de `pg_stat_activity`, lectures en mémoire de `pg_stat_database`, poids
de chaque schéma ; SQLite : la taille du fichier). Dans un conteneur, `/proc` donne la machine, pas le conteneur. Aucune
variable. Jauges Calme / Chargé / Tendu (70 et 90 %), courbes SVG des 24 h (`machine.curve`), la machine allumée depuis quand (heure du relevé retirée le 02/12/2026, elle est en tête de page) ; la page se relit toute seule toutes les 5 minutes (`data-rafraichir` de `hub.js`, pas dans un onglet caché).
Sur le Mac : pas de `/proc`, la mémoire est « non lue », le processeur estimé par la charge. Vérifié sur le PostgreSQL de
test de bnp-data. EX-196, EX-197 ; tests `tests/test_meteo_serveur.py`.

**Les règles de la météo (02/12/2026**, Bruno : « quelques erreurs ponctuelles, léger nuage, grosse erreur gros nuage, appli
indispo orage ») : `vitrine.judged` (`MANY_ERRORS` 10, `SLOW_MS` 1000), état `eclaircies` de plus (badge Disponible). Les
erreurs des 24 h, connecteurs et sources viennent de `/health/details` (jeton), lus en arrière-plan toutes les 5 minutes
(`read_healths`, tâche `watching`), en mémoire, périmés après 15 minutes ; le hub lit son propre journal ; sans jeton, seuls
l'état, la lenteur et les incidents comptent. `/health/info` dit toujours « ok » : avant, seul un incident mettait des
nuages. Les checks du diagnostic ne comptent pas (réglages). Légende dans une fenêtre de la page, tirée des mêmes
seuils. EX-201.

**Le serveur en station météo (02/12/2026**, Bruno : « le monitoring server pourrait être mieux designé version météo ») : un bandeau dit le temps du serveur (le pire état des jauges : ciel dégagé, quelques nuages, orage) ; le processeur en thermomètre, la mémoire en baromètre (arcs Calme / Chargé / Tendu), le disque en pluviomètre, la base en réservoir, le poids de chaque schéma dans une fenêtre ouverte depuis sa carte (macros `instrument` et `station` de `portail_meteo.html`, SVG, couleurs du kit) ; quatre colonnes, deux sous 1280 px. **Sous l'en-tête du portail** (même jour : « le bouton View status est moche », puis « bizarre le bandeau dans le hero ») : une bande sur toute la largeur, du dessin de la station du serveur (pictogramme du ciel, phrase du bulletin, badges de la synthèse, bouton « Voir la météo » ; macro `vignette`).

**Toutes les bases (03/12/2026**, Bruno : « la taille de la base postgre déclarée dans les différents fichiers d'env », « et SQLite aussi, toutes les db ») : le hub ne peut lire ni les mots de passe ni les volumes des autres ; chaque application dit donc sa base dans `/health/details` (`database`, bnp-shared 0.32.0, d'après ses réglages). `machine.merged` additionne (une base PostgreSQL partagée une fois, un fichier SQLite par application) ; lues par `read_healths` avant chaque relevé, la dernière valeur gardée si l'application ne répond pas ; `sky` ne compare que des relevés des mêmes bases. Une application au socle d'avant ne compte que par le schéma d'une base partagée déjà lue. EX-202.

## La passerelle LLM (07/12/2026)

Une note de l'équipe (23/11/2026) : un modèle de la passerelle de la banque (compatible OpenAI, `/models`) a disparu d'un jour
à l'autre, et on ne l'a su qu'aux analyses en échec (403 incompréhensible). Bruno : « un modèle qu'utilise une de nos
applications et qui ne répond plus doit lever une alerte dans la Météo » ; « la page sert à voir ce qui est disponible et à
choisir un modèle selon le cas d'usage » ; « la dispo actuelle du modèle doit intégrer la page météo ». Conception :
`docs/superpowers/specs/2026-12-07-passerelle-llm-design.md`.

- **Chaque application dit ses modèles** (approche A de Bruno, rien saisi) : bnp-shared **0.38.0**, clé `models` de
  `/health/details` (`[{name, usage}]`, `LLM_CIB_MODEL` en usage `default`, plus la fonction `models=` de
  `monitoring.details`, qui peut échouer sans gêner le rapport) ; modèle éteint, clé absente ; `/health/info` ne dit rien.
  Une application n'est couverte qu'**à sa livraison du socle 0.38.0** : fait dans le hub ; **GovCo, TPRM Platform (qui doit
  passer ses modèles par usage par `models=`, depuis `language_models.in_use`), bnp-data et Com'it : pas faits**. EX-271.
- **La lecture** (`passerelle.py`, `llm.available_models` et `llm.probe` seuls à parler à cto-office, `create_app(...,
  gateway=(liste, sonde))` pour les tests) : tâche `watching`, toutes les 5 minutes après `read_healths` (`read_gateway`,
  dernière lecture dans `app.state.gateway_reading`) : `/models` chronométré, puis un petit appel à chaque modèle utilisé, qui
  demande un mot tiré au hasard en JSON (`{"echo": ...}`) et le relit (`llm.NoEcho` sinon), comme `ping()` de TPRM : un mot
  seul revenait `None` de cto-office et chaque sonde aurait été une erreur `json` dans Phoenix (Baptiste Cuchet, 07/12/2026)
  (un modèle partagé par deux applications, appelé une fois ; 20 s ; réponse jamais gardée). **Embeddings et rerankers jamais
  appelés** (fiche, sinon nom) : leur présence seule compte. Tables `hub_llm_models` (fiche : type, cas d'usage, contexte,
  note, commentaire), `hub_llm_samples` (30 jours), `hub_llm_events` (arrive / retire / revient, à vie), migration `0040`.
  **Panne confirmée après deux lectures de suite** ratées, rétablie à la première réussie ; `/models` en échec deux fois =
  clé `*`, toutes les applications qui utilisent un modèle. **Rien n'est lu** sans `LLM_ENABLED`, avec la doublure de
  cto-office (poste de développement) ou en ligne : jamais d'alerte alors (on ne sait pas, ce n'est pas une panne). EX-272 ;
  `tests/test_passerelle.py`.
- **Revue finale (07/12/2026)** : **aucune transaction ouverte pendant les appels** (base lue puis transaction close, appels,
  puis une écriture courte, chaque fois dans un thread ; `card_save` écrit dans un thread) ; **lent = au-delà de
  `MODEL_SLOW_MS` (5 000 ms)**, jeton compris, pas `vitrine.SLOW_MS` ; **une sonde en `AttributeError`, `TypeError` ou
  `ImportError` ne compte pas** (erreur du hub : ni échantillon ni panne, une ligne d'avertissement ; la panne d'avant et l'incident ouvert restent, `Reading.unjudged`) ; sur la liste `/models`, rien n'est écrit ni jugé ; `/models` raté une fois
  garde les modèles en panne de la lecture d'avant ; lecture en erreur = `gateway_reading` à `None` ; la Météo suit la
  lecture aussitôt (`models_down` dans `read_gateway`). `ModelManager.set_model` de cto-office : confirmé par Baptiste
  Cuchet le 07/12/2026.
- **Incidents** : `kind="modele"`, clé `modele:<modèle>` (coupée à 120), ouverts et clos par le hub (`closed_by` « IA Hub »).
  **Le veilleur Jenkins ne clôt plus les incidents `modele`** (`incidents.record`) : il ne les voit pas. Test dans
  `tests/test_incidents.py`.
- **La Météo** (`vitrine.Health.models_down`, `judged`, EX-273 ; `passerelle.weather_of`, section « Modèles IA » de
  `portail_meteo_page.html`, EX-274) : l'application dont un modèle est en panne est **Perturbée**
  (raison « le modèle IA ne répond plus », jamais la cause), la section passe entre les applications et le serveur, **en une carte
  compacte** (Bruno, même jour : « la partie IA prend beaucoup de place pour peu d'info ») : la passerelle et le nombre des
  autres modèles sur la ligne du titre, un tableau d'une ligne par modèle utilisé, sans ses sept jours (un incident de
  modèle se voit dans ceux des applications) ; le ciel compte les modèles. **« Lent » n'a pas de badge à lui : Disponible avec un léger nuage** (comme un échec seul non
  confirmé) ; passerelle non lue = « État inconnu ». `tests/test_meteo_modeles.py`.
- **La page Modèles IA** (`/passerelle`, `ui_web/passerelle_page.py`, `passerelle.catalogue` en trois requêtes, gabarits
  `passerelle.html` et `passerelle_fiche.html`, entrée du menu de l'en-tête du hub, pas du CTO Office Portal) : **toute
  personne connectée** la lit, seul le tech admin (pas en agissant PO) modifie une fiche (`save_card`, `POST
  /passerelle/<modèle>`) ; rien de technique, jamais en ligne. Tuiles, grille du kit (`.table-fit`, une valeur absente = un tiret), filtre des cas d'usage = **une liste du kit dans la
  barre du tableau**, en CSS seul, des seuls cas portés par un modèle (Bruno, 07/12/2026 : les cases « pas ouf »), retirés, courbes 24 h et 7 j, journal. **Les changements sur 7 jours sont comptés sur tous les événements de la semaine, au-delà des 30 du journal affiché.**
  EX-275 ; `tests/test_passerelle_page.py`, `/portal/meteo` et `/passerelle` dans `tests/test_query_budget.py`.
- **Les fiches pré-remplies** (Baptiste Cuchet, 07/12/2026 : « Claude peut pré-remplir les fiches depuis les données
  publiques ») : `modeles_reference.json` à côté de `passerelle.py`, écrit par Claude d'après les fiches des éditeurs,
  Hugging Face et Artificial Analysis (date `checked`, sources de chaque modèle), jamais saisi à la main sans source ; un
  modèle non identifié (`d3-ITG`, `qwen-latest`) est `identified: false` et ne propose rien. `passerelle.reference` (le nom,
  sinon sans `-ITG`), `card_of` : la fiche du tech admin, sinon la proposition (en gris, source en infobulle, placeholder du
  formulaire), jamais écrite en base ; la taille lue dans le nom passe avant la référence. Fiche : taille, cut-off
  (AAAA-MM) et modalités en plus (migration `0043`). Score IA = Artificial Analysis Intelligence Index (v5, échelle basse :
  4 à 20 en décembre 2026). La référence sert aussi à ne pas appeler un embedding ou un reranker (`silent`). Un nouveau
  modèle de la passerelle : relire les sources, ajouter son entrée. EX-284 ; `tests/test_passerelle_page.py`.
- **Pas fait** : Teams (flux Workflows de la banque inactif), import d'une référence depuis l'écran, latence vue par les
  utilisateurs de chaque application.

## Le tableau de bord Tech admin (07/12/2026)

Bruno : « un écran d'accueil tableau de bord pour un pilotage global » (releases et monitoring surtout), et la partie Tech
admin « manque un peu de liant et d'orga ». Conception : `docs/superpowers/specs/2026-12-07-tableau-de-bord-tech-admin-design.md`
(maquette validée sur Claude Design).

- **Page `/admin`** (`tableau_de_bord.py` pour les données, `ui_web/tableau_de_bord_page.py`, gabarit
  `tableau_de_bord.html`, classes `.tb*` de `hub.css`) : tech admin seul (404 sinon, et en agissant avec un autre rôle),
  jamais en ligne, relue toutes les 5 minutes. « À traiter maintenant » (seulement ce qui compte), tuiles Accès, Accès
  refusés en prod, Releases sur 7 jours, Synchro dev / prod ; la prod en direct avec la frise de la journée ; le serveur ;
  les dernières releases ; les applications dont la prod est en retard sur le dev (mise à niveau comme sur Release,
  retour sur `/admin`) ; les accès refusés. Chaque bloc mène à son écran de détail. EX-277 à EX-282.
- **Accès refusés** (`refus.py`, `hub_access_refusals`, migration `0041`, 30 jours) : la tâche `watching` relit toutes les
  5 minutes `/health/logs` de chaque application liée (sauf le hub) et garde les lignes « Came without rights » de
  `logs.no_rights` ; une application sans logs lisibles est nommée « Non lus ». Déclarer (`/admin/acces?declarer=&nom=`)
  et Logs sur chaque ligne. Tuile et bandeau : la prod seule.
- **La météo de chaque heure** (`meteo_heures.py`, `hub_weather_samples`, migration `0042`, 7 jours) : relevée par
  `watching` comme la Météo du portail ; une heure passée sans relevé est « non lue », jamais en vert.
- **La console Tech admin (v2 du 07/12/2026**, Bruno : « sur un 13 pouces, je n'arrive même pas en bas du menu », « bcp mieux
  la V2 », maquette « v2 - Console Tech admin » du canevas Claude Design) : `ui_web/console.py`. Chaque écran du tech admin
  passe dans le module du kit (`.module`, menu latéral `.module-nav` qui défile seul, `console.framed` posé par `screen`) :
  Tableau de bord ; Run (Applications = l'ex-Monitoring, Incidents, Modèles IA) ; Livraisons (Release) ; Utilisateurs
  (Droits d'accès) ; Pilotage (Planning, Avis du mois) ; Portail (L'IA à la banque, Thème de saison, Calendrier de l'avent
  en novembre et décembre seulement) ; Outils (Jetons personnels, Synchro des exigences). Les Logs s'allument sous
  Applications, les demandes de projet sont un onglet de Planning (`planning_onglets.html`) : `console.UNDER`. Une famille
  vide n'est pas écrite (en ligne : Utilisateurs et Portail). L'en-tête : Tableau de bord puis un lien par famille, les
  compteurs additionnés (incidents ouverts, releases en attente, demandes, gardés 30 s, `COUNTS_SECONDS`). Modèles IA
  n'est plus dans l'en-tête du tech admin. EX-283 ; tests `tests/test_console.py`.
- **Le tableau de bord v2** (même jour : « il faut des priorités », « c'est pas au format du UI kit, normalement c'est des
  boutons », plus de Relire) : sous-titre « Hub de DEV : DEV seulement » ; l'état de la prod en une phrase et cinq repères
  (applications, incidents ouverts, serveur, modèles, erreurs 24 h : `tableau_de_bord_page.pulse`) ; **À traiter** par
  priorité (`tableau_de_bord.PRIORITIES` : Haute = incidents ouverts et propositions, Moyenne = prod en retard, exigences
  bloquantes, accès refusés du jour, Basse = releases en attente, demandes de projet, journaux de prod non lus), chaque
  ligne avec ses noms (`why`) et un bouton du kit ; les incidents ouverts (P1 d'abord) ; une tuile par application
  (frise du jour, version, ms, erreurs, Détail et Logs) ; Serveur, Releases (synchro et Mettre à niveau, quatre dernières)
  et Usage et accès en trois cartes ; le tableau des accès refusés en bas. « Ouvrir un incident » ouvre la fenêtre de
  l'écran Incidents (`?ouvrir=1`). L'en-tête du portail : **Référentiel** (Méthode, Données, Présentations) remplace
  Méthodologie et Données (`page()` de `build.py`, Bruno : « oui réunis les »).

## Un hub ne lit que son environnement (07/12/2026)

Bruno : « le dev regarde que la dev et la prod regarde que la prod, pour pas qu'on se trompe ». `Settings.own_env` (PROD
la prod, UAT l'UAT, DEV et DEMO le dev) : `flotte.targets(..., only=)` ne donne que lui à Monitoring, Logs, accès refusés,
liste du veilleur (`incidents.fleet`) ; la météo du portail lit chaque application à son lien de cet environnement
(`read_links` d'`app.py` ; les cartes gardent le lien Prod : le catalogue) ; le Résumé et l'Architecture d'un projet
aussi. **Exceptions** : Release et la synchro dev / prod (les deux), et la comparaison des réglages du conteneur entre
environnements (`/admin/logs/reglages`). `HUB_MONITORING` : partout. Le veilleur : un job Jenkins par hub. Les tests qui
lisent la prod passent le hub en production (`Settings.is_production`). Conception :
`docs/superpowers/specs/2026-12-07-separation-environnements-design.md`. EX-291 ; `tests/test_separation_environnements.py`.

## Les droits de toutes les applications (07/12/2026)

Bruno : chaque application garde ses droits chez elle, mais routes et écrans sont normalisés, et le hub les gère pour
toutes (une personne, plusieurs applications d'un coup, l'arrivée d'un nouveau) ; les accès refusés deviennent des
demandes à vérifier, plus des incidents ; dev et prod séparés (le hub de dev gère le dev, celui de prod la prod).
Conception : `docs/superpowers/specs/2026-12-07-droits-partages-design.md` ; plan :
`docs/superpowers/plans/2026-12-07-droits-partages.md`.

- **Le contrat** (bnp-shared **0.39.0**, `bnp_shared/droits.py`, EX-127 à EX-131 du socle) : sous `/health/droits/`
  (`catalogue`, `valeurs`, `personnes`, `personne` en POST `{uid}`, `attribuer`, `retirer`), au `MONITORING_TOKEN` ; les
  écritures sont **signées** (HMAC-SHA256 de méthode, chemin, environnement, heure, nonce et empreinte du corps ; en-têtes
  `X-Hub-Env/Time/Nonce/Signature`, 120 s, nonce gardé 240 s) et refusées (403) quand `X-Hub-Env` n'est pas l'`ENVIRONMENT`
  de l'application : le hub de dev ne touche jamais la prod. Un rôle a ses dimensions de périmètre : communes (pays ISO,
  régions EMEA, AMER, APAC de `referentiel.json`, validées par Bruno le 09/12/2026) ou propres à l'application
  (liste ou recherche). Les rôles tech admin (`TECH_ADMIN_CODES`) ne sont jamais dans le catalogue : seul `TECH_ADMINS`
  les donne. Un PO passé par le hub ne donne ni ne retire un rôle `admin`. **Attribuer un rôle déjà tenu remplace son
  périmètre** (c'est ce qui permet de le réduire) : chaque `Store` d'application le respecte. Retirer garde la ligne
  (`ended_at`, historique `<préfixe>_role_history`), redonner la rouvre. Kit **0.24.0** : `bnp_ui/droits.html`
  (`people_screen`), l'écran People commun.
- **Le hub lit** (`droits_apps.py`, EX-294 à EX-296) : les catalogues des applications de **son** environnement
  (`settings.env`, jamais une valeur de formulaire), gardés 5 minutes (seuls les 200 et 404), `app.state.rights_apps()` ;
  `acting_as` (tech admin hors changement de rôle, sinon PO du projet, sinon rien), `grant_all` (en parallèle, 10 s par
  écriture, aucune redirection), `revoke_one`, `person_rights`. Chaque résultat est un `Outcome` (fait, refuse,
  injoignable, interdit) dit par `Outcome.said(langue)` : le texte du hub traduit, la raison de l'application telle
  quelle. Un catalogue non lu = injoignable (Réessayer).
- **Les écrans** (`ui_web/droits_apps_page.py`, gabarits `droits_apps.html`, `droits_apps_compte_rendu.html`,
  `droits_onglets.html`, EX-297 à EX-300) : des onglets de **Droits d'accès** (IA Project Hub = l'écran d'avant, puis
  `/admin/droits?vue=personne|nouvelle|application|demandes`). La personne cherchée part en POST
  (`/admin/droits/chercher`) : la page suivante porte un jeton court gardé en mémoire 30 minutes (perdu au redémarrage :
  « La recherche a expiré »), **l'UID jamais dans une adresse**. Aucune case cochée ni pays choisi d'avance (Bruno).
  Compte rendu par application, Réessayer ne renvoie que les injoignables. Tech admin et PO (ses projets seuls, lien
  « Gérer les droits de l'application » du Résumé), 404 sinon et en ligne. `admin_entry` n'est pas touché.
- **À vérifier** (EX-301, EX-302) : les accès refusés (`refus.py`, toutes les applications de l'environnement du hub) et
  les demandes du portail (`acces_demandes.py`, source `portail`) ; une demande se ferme quand la personne a un rôle dans
  l'application (détenteurs relus par `read_rights_holders` de la tâche `watching`, toutes les 5 minutes : avant la
  première lecture, une personne déjà servie compte encore) ou quand on l'ignore avec un mot (`hub_rights_requests_ignored`).
  « Donner des droits » ouvre la vue Nouvelle personne remplie ; des droits donnés notent la demande du portail ouverte
  (`opened_by_rights`). Tuile **« Demandes d'accès à vérifier »** du tableau de bord. Les incidents `acces:` ne sont plus
  proposés (fait sur `main`, `dismiss_access`).
- **Le hub sur le contrat** (`droits_hub.py`, `HubStore`, EX-303) : il sert `/health/droits/*` pour lui-même, rôles PO
  (`admin` : seul un tech admin du hub le donne ou le retire, un PO ne change pas le rôle d'un autre PO) et Lecteur, PO
  limité à des projets. Il se lit lui-même par HTTP comme les autres. Migration `0045` (`ended_at`, `granted_by`,
  `granted_at` de `hub_people`, `hub_role_history`, `hub_rights_requests_ignored`) : **retirer une personne sur Droits
  d'accès termine sa ligne** (lue comme non déclarée), redéclarer la rouvre. 0045 est peut-être pris par une autre
  branche : renuméroter à la fusion.
- **Pas fait : chaque application.** Un plan par application, dans son dépôt, dans cet ordre : HC Monitoring (`team`,
  propre, recherche), GovCo (`group`, propre, liste, dans `GroupMember`), TPRM Platform (ROC → `region`, LOC →
  `country`, Contract Owner → `provider`, Manager sans périmètre), puis Snow Certif (`domain`), bnp-data, E2E, Manager
  Portal (rôles seuls). Chacun : recopie 0.39.0, migration `ddl_droits()`, son `Store`, routes `/health/droits/*`, écran
  People remplacé par `bnp_ui/droits.html`, exigences et tests ; essayé contre le hub de dev. D'ici là, elles disent
  « pas encore branchée ».
- Tests `tests/test_droits_apps.py`, `tests/test_droits_apps_ecrans.py`, `tests/test_droits_demandes.py`.

## Contacter l'équipe (30/11/2026)

Bruno : « toutes les applis doivent avoir en bas à droite et dans le badge en haut à droite l'entrée contact the team ».
Un `mailto:` à **`CONTACT_MAIL`** (réglage de bnp-shared, `contact-team@groupe.example` si vide). Le menu du compte l'avait ;
le pied de chaque page servie le reçoit au service (`pages.contacted`, après `marked`), dans `.foot-actions` : `build.py`
écrit le pied sans lui. EX-175.

## Le bonhomme du hub (18/11/2026)

Bruno : « un petit bonhomme à mon image qui poserait quelques questions sur la nouvelle appli et qui, si c'est valide
comme demande, créerait le nouveau projet dans IA Hub ». **Ctrl+Shift+B** (B comme Bruno) sur n'importe quelle page :
`hub.js` lit `<body data-agent data-agent-csrf>`, posé par l'appli (`with_agent`) **seulement si le modèle de la banque
est allumé** (`LLM_ENABLED` et le vrai cto-office, `agent.available`), jamais en ligne ; sinon le raccourci ne fait rien
(choix de Bruno). Tout le monde peut l'ouvrir. **En surimpression** (Bruno, même jour : « comme on voit dans ChatGPT
avec Codex ») : une fenêtre non modale (`show`), la page reste utilisable ; Bruno monte du bas de l'écran à gauche d'un
panneau de discussion flottant, Échap ou Ctrl+Shift+B le renvoient. **Le panneau se tire par sa barre de titre et le
corps bouge comme celui d'un humain** (Bruno : « pas une translation ») : Bruno est une marionnette, tête, buste,
avant-bras droit et deux jambes, `site/assets/bonhomme-<pièce>.png`, chacune sur un calque de la taille du personnage, aux
pivots de `hub.css` (cou, coude, hanches). `hub.js` anime chaque articulation par un ressort amorti, au pas fixe de 1/60 s :
tiré sur le côté il marche (jambes et bras opposés, buste qui monte à chaque pas) en penchant dans le sens de la marche ;
soulevé, ses jambes pendent ; lâché, il se rattrape ; il atterrit à l'arrivée et acquiesce à chaque réponse ; au repos il
respire (CSS). Double-clic sur la barre : retour dans son coin. `prefers-reduced-motion` : rien ne bouge. Les pièces sont
faites par **`tools/bonhomme.py <portrait>`** (Pillow, `uv run --no-project --with pillow`) : détouré depuis les bords
(`contenu/agent/bonhomme.png`, source du découpage, jamais livré), puis découpé, les jointures en fondu ; un autre dessin
demande de revoir les pivots de `hub.css`.

- `agent.py` : le bonhomme se présente (texte fixe, sans modèle), puis le modèle mène l'entretien une question à la fois
  (`INTERVIEW_SYSTEM`, JSON `say` / `done` / `valid` / `project`), jusqu'au verdict : valide (nom, sujet, besoin rédigé,
  personas) ou refusé (sa raison ; doublon d'un projet du portail compris). « Créer le projet » le crée **en cadrage**
  (statut `cadrage` de `statuts.py`, tuile affichée seulement s'il y en a un) : une ligne de `hub_new_projects`
  (migration `0021`, avec `hub_new_project_transcripts`), **pas** `contenu/projets.py`, que seul le poste écrit. Quand le
  dépôt du prototype existe, le projet s'ajoute à `projets.py` comme les autres.
- Fiche à l'accueil (`framing_cards` de `app.py`, avant `</div><!--/hub:projets-->`) ; page `/cadrage/<clé>` (gabarit
  `cadrage.html`) : le besoin, l'entretien, les transcripts collés ou déposés (.txt, .md) ; son créateur et le tech admin
  modifient. **Le prompt pour le prototype** : `01-transcript-vers-proto.md` de `caravelio/tools/prompts/` (copié par
  `_prompts()` de `tools/mesurer.py` dans `contenu/prompts/`, posé par `build.py` dans `site/prompts/` avec l'annexe du
  kit remplie, **compressé** (`.md.gz` : il cite les jetons du miroir et du proxy du poste, que l'installeur remplirait du
  jeton du miroir et que `build_delivery.py` refuse en clair ; ne jamais les écrire en clair dans un fichier livré, ce
  fichier compris), jamais servi tel quel), le besoin avant « Le transcript de l'atelier », les transcripts à la place à coller ;
  Copier ou `prompt.md`.
- **L'entretien mené par le modèle** (18/11/2026, Bruno : « revoir le questionnaire en se basant sur le llm et non sur 3
  questions finies ») : le modèle rebondit sur chaque réponse, creuse les vagues, et dit les sujets couverts
  (`agent.TOPICS`, `covered` du JSON, gardés en `sujets` sur chaque message de Bruno, montrés en puces dans la fenêtre).
  Un verdict valide sans `ESSENTIAL` (usage, utilisateurs, existant, données, résultat) est renvoyé une fois au modèle
  (`TOO_EARLY`), sauf « J'ai tout dit » (`fin=1`, `CONCLUDE`) ou `MAX_TURNS` (15) atteint.
- **Supprimer** (même jour) : son créateur ou le tech admin, `POST /cadrage/<clé>/supprimer`, état `supprime` : la ligne,
  l'entretien et les transcripts restent en base, la clé reste prise.
- **Il parle, on lui répond à la voix** (24/11/2026, Bruno : « le faire parler, et que la personne réponde aussi en
  vocal » ; Whisper écarté, trop lourd ; son choix : « le pack de langues de Google, sinon il parlera et la personne
  écrira »). Tout dans `hub.js` (`voix`, `dictee`), rien côté serveur : le texte suit le même chemin que s'il était
  tapé, l'entretien en base est donc le transcript. **Voix** : `speechSynthesis` avec une voix **du poste seulement**
  (`localService`, langue de la page ; Thomas sur Mac), les nouvelles bulles de Bruno lues à chaque redessin
  (`data-lues`), la tête bouge pendant qu'il parle (`.agent-parle` de `hub.css`), bouton Voix (`data-agent-voix`,
  `localStorage` `hub-agent-voix`), caché sans voix. **Dictée** : uniquement la reconnaissance **sur le poste** de Chrome
  (`SpeechRecognition.available({langs, processLocally: true})`, puis `processLocally = true`) ; jamais la dictée
  ordinaire de Chrome ou d'Edge, qui envoie le son chez Google ou Microsoft. `available` : bouton Parler
  (`data-agent-micro`) ; `downloadable` : le premier clic installe le pack (`SpeechRecognition.install`, le pack vient
  de Google, le son ne part jamais) ; sinon bouton caché, on écrit. Le texte dicté va dans le champ, relu avant envoi ;
  Bruno se tait quand on dicte. Le navigateur intégré du poste de développement répond `unavailable` (essayé avec une
  dictée imitée). À vérifier sur le poste de la banque : la version de Chrome, et si son proxy laisse passer le pack.
  EX-159, EX-160.
- **La voix retirée, les demandes privées (03/12/2026**, Bruno : « vu la voix comment elle est naze, faut la couper ») : plus
  de `speechSynthesis` (EX-159 annulée), la dictée reste. « Envoyer la demande » crée l'état `demande` (`agent.REQUEST`) :
  vue de son demandeur (« Mes demandes » de l'accueil) et du tech admin (**Tech admin > Demandes**, `/admin/demandes`) seuls,
  404 pour les autres, jamais comparée à l'idée d'un autre ; le tech admin la valide sur sa page (`agent.accept`) : elle
  devient `cadrage`, pour tous. Sans migration. EX-149.
- **Pour toute la banque, porte 15 (15/12/2026)** : `bonhomme.py` (jour, aperçu du tech admin, jamais en ligne),
  `portail_bonhomme.html` sur le CTO Office Portal, bouton `data-agent-bouton`, `/portal?bruno=1` l'ouvre (lien de la porte,
  retour du SSO) ; modèle éteint : le bouton reste et dit une phrase simple (raison technique au tech admin). 8 questions au
  plus, `LAST_TURN` ensuite ; 50 s par réponse, second essai compris (`PATIENCE`) ; réponse illisible redemandée une fois ;
  question manquante posée par le portail (`FALLBACKS`) ; réponse gardée et « Réessayer » ; entretien repris 30 jours
  (`resume`), « Une autre idée » = état `abandonne` ; « Préciser » après le verdict ; projet existant nommé (`existing`) et
  nom voisin signalé (`twin`). Ce que dit la personne part en JSON, ce que dit le modèle est borné et relu
  (`read`, `RECITED`), une réponse à la fois (`agent_busy`). EX-250 à EX-252 ; tests `tests/test_bonhomme.py`.
- Exigences EX-147 à EX-151, EX-153 ; tests `tests/test_agent.py` (le modèle imité). Sur le poste, le modèle n'est pas là : pour
  voir le bonhomme, lancer l'appli avec `create_app(settings, llm_call=...)` et un modèle imité.

## Le menu Données (12/11/2026)

Bruno : « un menu dédié à cette partie et à cette architecture dans l'IA hub, car cette gestion des données est
essentielle ». Le dictionnaire de données à la manière des outils de gouvernance, en trois couches (technique : la
source ; applicative : le jeu de données, socle et extensions ; métier : l'objet consolidé), est **proposé** dans
`docs/specs/architecture-donnees-2026-11-12.md` (spec du hub, relevée comme les autres) : catalogue `bnp-data` de
déclarations seules, chaque projet n'en recopie que ce que nomme son manifeste (Bruno : « chaque projet ne doit
embarquer que ce qui l'intéresse ») ; temps réel ou copie et fraîcheur relevée ; audit des liaisons et correspondances ;
une application qui publie une donnée officielle (HC Monitoring vers Workforce Report). Pilotes : ServiceNow, TPRM en
même temps, puis Clarity. **Rien n'est encore tranché** : la fin de la spec liste les questions.
**Deuxième version le 16/11/2026** (`architecture-donnees-2026-11-16.md`, la page prend la plus récente) : Bruno a choisi
une **application Données** qui charge chaque source une seule fois et gère la donnée de l'intégration à la qualité et à
l'usage (reconnaissance d'un fichier inconnu par le modèle de la banque, essai et lignes mises de côté comme HC
Monitoring, source ajoutée à l'écran, liaison par environnement, abonnements des applications par champs et par lignes).

Le menu **Données** (Data) de `page()` de `build.py` (`DONNEES`) : **Architecture des données** (`donnees.html`, vue
d'ensemble `contenu/redaction/donnees-architecture.md` et `.en.md` ; `donnees-complete.html` = la spec, `spec_donnees()`,
traduite par la mémoire, un paragraphe par ligne) et **Sources déclarées** (`donnees-sources.html`,
`donnees_sources()`) : les `config/sources/<code>.txt` de chaque dépôt, relevés par `_sources()` de `tools/mesurer.py`
dans le dernier commit (clé `sources` de chaque dépôt de `PROJETS`), sans les valeurs inventées ; leurs textes (anglais)
passent par `fr.json`. **Rangées par source, pas par application** (Bruno, 12/11/2026 : « une source c'est une source,
peu importe l'application ») : chaque système (ServiceNow, PWise, OSR, MS List, OPAL...), ses univers de données
(catalogue, demandes, incidents, changements, personnes...) avec leur domaine métier (badge), et sous chaque univers
les applications qui le lisent (`carte_source`), avec leur correspondance quand le dépôt la porte : la requête
`config/queries/<code>.sql` (Snow Certif), relevée par `_requete()`, colonne « Lu dans » = l'expression avant chaque
`AS`. Une correspondance de `config/columns/` reste sur le poste de la banque (ignorée par git) : la page le dit. Le
classement (système, univers, domaine) est rédigé dans **`contenu/donnees.py`** (`SYSTEMES`, `DOMAINES`, `SOURCES`) ;
une source relevée qu'il ne range pas va sous « Sources non classées » et fait échouer `tests/test_donnees.py`. EX-144, EX-145 ; tests `tests/test_donnees.py`. Troisième entrée, **Présentation** : le carrousel
`donnees.html` de `ai-driven-delivery` (`contenu/donnees.py`, dix diapositives, Bruno 12/11/2026 : « un showcase pour
expliquer cette organisation de données »), recopié comme les deux autres (`PRESENTATION_GARDEES`) dans
`site/presentation/`, ouvert dans la langue du portail ; son lien du bas ramène à `donnees.html`. Une spec du hub s'écrit **un paragraphe par
ligne** : le moteur Markdown fait un paragraphe de chaque ligne, et la mémoire de traduction a une entrée par ligne.

## Le design system est embarqué

La page de référence du **kit UI BNP** (dépôt `../bnp-ui`, produite par son `make page`) existe aussi en **contenu
seul** (`site/contenu.html` du kit : ses sections et leur style, sans en-tête ni pied de page). La relève le copie dans
`contenu/design-system/contenu.html` (table `DESIGN_SYSTEM` de `tools/mesurer.py`) ; `build.py` en fait
`design-system.html`, une page du portail comme la méthodologie : le sommaire des sections à gauche, le contenu à
droite, une bascule Clair / Sombre en tête (depuis le 26/09/2026 au soir, demande de Bruno ; avant, la page du kit
était posée telle quelle dans un cadre, avec son propre en-tête). Le contenu n'est **jamais écrit ici**. Les règles de
`hub.css` sur les titres et les tableaux sont en `:where(.page)` pour ne pas écraser celles du kit dans cette page.

La **palette du portail est celle du kit** : la relève copie aussi `bnp_ui/static/tokens.css` dans
`contenu/design-system/tokens.css`, `build.py` la pose en `site/assets/tokens.css`, chargée avant `hub.css`.
`hub.css` n'écrit donc aucune couleur : changer un vert dans le kit le change aussi dans le portail. Sans le dépôt
`bnp-ui` à côté, la relève garde la copie précédente.

## Une application comme les autres (26/09/2026 soir)

- `apps/ia_project_hub/ia_project_hub/` : `ui_web/app.py` sert chaque fichier de `site/` tel que `build.py` l'a écrit
  (`site.page_file` : jamais hors de `site/`), les mêmes pour tout le monde (voir plus bas), `/health`, et
  `/assets/logo-banque.png` = le logo de la banque de `config/branding/` (sinon 404, la page retombe sur son logo neutre),
  `/assets/logo-banque-dark.png` = son `logo-dark.*` (sinon son logo pour fond blanc, sinon 404 et `assets/logo-dark.svg`). `jobs.py` : `init-db`, `seed-demo`, `check`,
  `new-secret`. Socle `libs/shared/bnp_shared` = **copie de bnp-shared** (`python -m bnp_shared.sync .` depuis `../bnp-shared`,
  jamais modifiée ici, migrée le 28/09/2026 : réglages dev/prod via `ia_project_hub/settings.py`, connexion View as /
  SSO avec le cookie `ia_project_hub_session` (avant : `gc_session`, le même que GovCo), journal technique, base ; les
  droits restent ceux du hub, un seul rôle par personne dans `hub_people`) et kit `libs/ui/bnp_ui` recopié ; Alembic avec
  une table de version à part (`alembic_version_ia_project_hub`).
- **Rôles revenus le 20/10/2026** (Bruno : « deux rôles : reader, aucune modif possible, lecture seule, et ensuite PO
  qui peut gérer les exigences », et un menu **Tech admin** pour gérer les droits d'accès, avec le changement de rôle
  comme d'habitude). Voir « Les rôles du portail » plus bas. Du 30/09 au 20/10/2026 : plus aucun rôle, tout le monde
  modifiait tout ; avant (26-29/09/2026) : Admin / PO de ses projets / Lecteur / sans droit. `build.py` écrit encore les
  marques `<!--projet:clé-->`, `<!--hub:projets-->`, `<!--hub:reserve-->` et `pages-projets.json` (qui ne sert plus
  qu'à nommer les projets) : des commentaires, laissés tels quels.
- **Serveur de la banque = serveur de dev** (Bruno, 26/09/2026) : `ENVIRONMENT=DEV`, `AUTH_MODE=choose`,
  `SECRET_KEY` ; les PO s'y connectent sans s'identifier. La production, plus tard, sera en SSO (`ENVIRONMENT=PROD`,
  `AUTH_MODE=sso` et ses `OIDC_*`) : `bnp_shared.config` y refuse `choose`, et ce verrou ne se touche pas.
- Serveur : `Dockerfile` à la racine, `docker-compose.yaml`, `deploy/docker/entrypoint.sh`, comme GovCo (l'ancienne
  image nginx est retirée). Prouvé le 26/09 depuis le zip de `zip-livraison.ps1`, sur le NAS : BuildKit + secrets, « Essai
  réussi », puis `--read-only`, `--user 12345:12345` et `--user 1000940000:0` (santé, pages, base dans `/app/data`).
- **Compose au format du serveur de la banque (29/09/2026, photos de l'intégrateur, repris de TPRM Platform)** : il
  ne construit plus, il lance l'image poussée par sa chaîne : `container_name` `<appli>.<SUFFIXE_CONTENEURS>`, `image`
  `<REGISTRE_IMAGES>/<appli>:${IA_PROJECT_HUB_VERSION:-0.0.1}`, port `"8801:8000"` (uvicorn écoute sur 8000 dans
  l'image), `user 1000:1000`, `read_only`, `cap_drop ALL`, `no-new-privileges`, `env_file .env-dev`, `/tmp` tmpfs,
  volume `data`. **`ENVIRONMENT` se règle dans `.env-dev`, jamais dans le compose** (26/10/2026 : son bloc `environment:
  - ENVIRONMENT=DEV` passait avant `env_file`, et `ENVIRONMENT=PROD` laissait l'icône bleue et le bandeau ; retiré des
  14 applis, l'image démarre en DEV sans réglage ; EX-104). **Jamais dans `.env` non plus** (28/10/2026, prod de la
  banque, livraison 225 : `ENVIRONMENT=PROD` écrit dans le `.env` à côté du compose, qui ne sert qu'à remplacer les
  `${...}` du compose ; le conteneur gardait le DEV de l'image, SSO et Release marchant quand même). Depuis, le hub le
  voit (EX-105, `flotte.misplaced`) : une application liée en dev, UAT ou prod qui répond au monitoring un autre
  `env` porte un badge rouge `ENVIRONMENT=DEV` (Versions en service de Release, page Monitoring, qui passe en Erreur), la
  release y dit « En service avec ENVIRONMENT=DEV » et n'est **pas** notée en service (`running_of(..., placed=True)`
  pour `releases.seen`) ; les demandes, elles, comparent toujours la version lue. Et le **`VARIABLES-A-REPORTER.txt`
  du zip** (EX-106, Bruno : « il devrait apparaître dans une fenêtre où il pourrait copier-coller ») : au dépôt, la page
  Release s'ouvre sur une fenêtre (`variables.html`, `?variables=<id>`, `data-open-on-load` du kit) avec ses lignes
  écrites pour le fichier de `env_file` (`releases.env_file` : le reste en commentaires, la note d'une variable au-dessus
  d'elle, une variable sans valeur commentée pour ne pas vider celle déjà réglée) et un bouton Copier (`data-copier` de
  `hub.js`, sélection et copie à la main hors HTTPS) ; un bouton « Variables à reporter » la rouvre sur chaque release
  dont le zip la porte (onglet Release et menu), rien en base : lu dans le zip, absent une fois purgé. **Fenêtre et
  bouton seulement s'il y a des variables à ajouter** (29-30/10/2026, Bruno) : les nouvelles, écrites avant « Valeurs
  de ce poste... » (`releases.to_add`, `WORKSTATION`) ; ni les valeurs du poste, qui reviennent à chaque zip, ni une
  variable seulement retirée ne les font paraître. **`ENVIRONMENT` est le nom normé de la banque ; `APP_ENV` n'existe plus**
  (bnp-shared 0.4.0 : DEV, DEMO, UAT, PROD...). Le script de démarrage lance `seed-demo --if-empty` sauf si
  `ENVIRONMENT` vaut PROD, PRD, PREPROD ou PPROD (absent = DEV, comme le socle). Registre, suffixe et images sont
  **déduits de l'hôte de l'Artifactory** par le zip (`zip-livraison.ps1`, copie exacte de celui de TPRM Platform) et
  écrits dans `deploiement-bnp.psd1`, où ils se corrigent.
- **Revenir à une version précédente (30/10/2026**, hub de la banque ramené de la 262 à la 257 : base en 0017 inconnue de
  la 257, « Can't locate revision », conteneur arrêté, plus rien de livrable, le hub compris). `schema.py` : `init-db`
  voit une base en avance (`schema.ahead`), ne migre rien, ne supprime rien, démarre ; `check` le dit (« Database
  schema »). **Jamais de downgrade pour revenir** (il retire les colonnes et leurs données). **Une migration n'ajoute
  que** (table, colonne qui accepte NULL ou avec `server_default`) : `tests/test_schema.py` refuse le reste, depuis 0014.
  Les versions jusqu'à la 262 et les autres applis n'ont pas cette tolérance : README, « Revenir à une version
  précédente ». EX-122.
- **L'heure de Paris dans l'image (29/10/2026**, Bruno : un zip déposé à 17h56 affiché 16h56, le conteneur du serveur
  était en UTC) : `TZ=CET-1CEST,M3.5.0,M10.5.0/3` dans l'`ENV` du `Dockerfile` (et de `docker/demo/`), la règle écrite
  en clair, sans les fichiers de fuseaux que l'image de l'Artifactory peut ne pas avoir ; rien à reporter sur le
  serveur. Les dates déjà en base restent en UTC (une heure de moins). EX-113.
- **Aucune adresse hors de la banque (29/09/2026, Bruno)** : la chaîne de l'intégrateur construit avec le Dockerfile
  seul ; ses valeurs par défaut (`python:3.14-slim`, `ghcr.io/astral-sh/uv`) partaient donc sur internet. Le dépôt
  laisse `ARG PYTHON_IMAGE=` et `ARG UV_IMAGE=` vides ; le zip y écrit les images de l'Artifactory de
  `deploiement-bnp.psd1`. Le zip refuse tout registre ou PyPI public et toute image Docker Hub en nom court dans le
  Dockerfile et le compose. **`uv.lock` ne part plus dans le zip** : il porte les adresses des dépôts du poste ; le
  serveur le recalcule (`uv lock` du Dockerfile). Le hub ne lit pas SQL Server : ni pilote ni image Python complète.
- **Serveur : un seul chemin, `docker compose`, paquets de l'Artifactory seulement** (28/09/2026 : `construire.sh`
  supprimé, l'intégrateur n'y comprenait rien ; `zip-livraison.ps1` l'exclut s'il reste sur un poste ; le serveur n'a pas
  internet, plus de repli vers pypi.org ni de `uv.toml` côté serveur) : `export ARTIFACTORY_USER=... ARTIFACTORY_PWD=...`,
  construction par la chaîne de l'intégrateur (`docker build` + secrets), puis `docker compose up -d` ;
  `ia-project-hub check` (diagnostic). `ARG UV_INSECURE_HOST` / `UV_INDEX` vides dans
  le dépôt ; `zip-livraison.ps1` y écrit les valeurs de
  `%USERPROFILE%\deploiement-bnp.psd1` (un fichier pour toutes les applis, jamais dans un dépôt ni un zip ; créé à
  remplir s'il manque) ; `UV_INDEX` vide ou secrets absents = construction arrêtée. Secrets `ARTIFACTORY_USER` /
  `ARTIFACTORY_PWD` insérés dans chaque adresse le temps du `RUN`, jamais dans l'image. `docker-compose.yaml` à la
  racine (service `ia-project-hub`, port `"8801:8000"` réécrit par le zip avec `PORTS['ia-project-hub']` du même
  fichier, doublon refusé ; format de l'intégrateur décrit plus haut).
  Avant le zip, chaque paquet `registry` de `uv.lock` est cherché dans les dépôts de `UV_INDEX`, à sa version, avec
  un fichier Linux x86_64 Python 3.14 (identifiant + jeton saisis masqués, jamais écrits) ; manquant = arrêt ;
  `-SansVerification` la saute. Essais du NAS : compose depuis le zip.
- Livraison : `tools/delivery/build_delivery.py` est celui des applis (blocs, rattrapages, `installer.ps1`). Il livre
  l'appli, `site/`, ses tests, **pas** le générateur (`tools/build.py`, `mesurer.py`, `markdown.py`, `traductions.py`, `usage_ia.py`), ses sources
  (`contenu/`) ni ses tests (`GENERATOR_ONLY`) : le portail se fabrique sur le poste de développement. La numérotation continue (43 = la
  première en appli). Les livraisons 1 à 42 posaient les pages à la racine du dossier : `installer.ps1` (étape 3 bis)
  les retire une fois et range l'ancien `assets/logo-banque.png` dans `config/branding/logo.png` s'il n'y a pas de logo.
- Contrôles : `make check` (ruff, mypy, tests et couverture 90 %, Python 3.14), `tests/test_style.py` (hub.css au kit et
  icône d'onglet), `[tool.bnp-ui] audit` = la seule feuille contrôlée par livrer-tout, `[tool.bnp-ui.demo]` pour la
  vérification des écrans (les blocs de code du mode opératoire Power BI sont acceptés, `allow = ["pre"]`).

## Deux langues (28/09/2026)

Demande de Bruno : le portail en français et en anglais, au choix dans le menu du compte ; **tout** l'habillage dans
les deux langues, **les textes d'origine restent tels quels** (méthodologie, specs, exigences et leur phrase « En tant
que... », notes de livraison, sujets, résumés et besoins repris des dépôts, carrousels, prototypes, contenu du design
system, mode opératoire Power BI).

- **Appli** (`langue.py`) : cookie `hub-langue` (**`en` par défaut** depuis le 30/09/2026, Bruno : « ouvrir en anglais par défaut » ; langue inconnue = anglais ; les tests lisent les pages françaises en posant le cookie `fr`), `POST /langue` (retour sur la même page, jamais vers
  un autre site), `EN_TEXTES` = les textes de l'appli. Une page se cherche dans `site/en/` en anglais, sinon dans
  `site/` (feuilles de style, carrousels, prototypes, mode opératoire : une seule copie pour les deux langues). `/en/...`
  n'est jamais servi directement.
- **Générateur** : `build.py` écrit tout deux fois, `site/` puis `site/en/`, sous les mêmes noms (`ecrire_langue`).
  Tout texte de l'habillage passe par `t()` / `tn()` (nombre variable) de `tools/traductions.py`, table `TEXTES` ;
  dates « 28 September 2026 », nombres « 68,626 ». **Un texte sans traduction fait échouer `build.py`** (il les liste)
  et `tests/test_langues.py`. Les pages françaises ne changent pas quand l'anglais s'ajoute.
- **Textes rédigés** : chaque `contenu/redaction/<nom>.md` a son `<nom>.en.md`, même plan (le test compare les titres).
  Retoucher l'un, c'est retoucher l'autre. Un `.en.md` absent : avertissement de `build.py` (texte français dans la
  page anglaise, le relevé continue), échec de `tests/test_langues.py`.
- `hub.js` choisit ses messages selon `<html lang>`.
- Écrans de l'appli (menu du compte, exigences, refus) : textes en français dans le code et les gabarits, anglais
  dans `EN_TEXTES` de `langue.py` ; `AdminError(texte, *valeurs)` garde le texte à traduire. Un test relève chaque texte
  des gabarits, des refus et des erreurs et refuse celui qui n'a pas son anglais.
- Étapes 1 (sélecteur), 2 (pages) et 3 (écrans de l'appli) faites le 28/09/2026. **Bruno, même jour : « TOUT doit être
  dans les deux langues, rien ne reste juste dans sa langue d'origine »**.
- **Textes d'origine : mémoire de traduction** (option choisie par Bruno le 28/09/2026 : rien ne part vers un service
  extérieur). `contenu/traductions/en.json` (français -> anglais) et `fr.json` (anglais -> français : la méthodologie),
  `{source: traduction}`, une entrée par paragraphe ou par ligne de Markdown. `origine()` / `origine_md()` de
  `tools/traductions.py` : sans traduction, le texte reste dans sa langue et `build.py` le liste dans
  `contenu/traductions/a-traduire.<langue>.json` (avertissement, pas d'échec : le relevé automatique continue).
  **Rattraper** : traduire la liste (même ordre), puis `.venv/bin/python tools/traductions.py en lot.json` (dict source ->
  traduction) et relancer `build.py`. Une source modifiée d'un mot = une entrée nouvelle ; l'ancienne reste (inoffensive).
- Carrousels : ils ont leurs deux langues ; le menu Showcase les ouvre avec `?lang=fr|en`, la langue du portail.
- Specs remises : elles mêlent français et anglais d'une ligne à l'autre, donc `source=None` : chaque ligne a son
  entrée dans les deux mémoires (elle-même quand elle est déjà dans la langue). Codes de statut (TO CONFIRM, DONE...)
  et noms propres restent tels quels.
- Exigences et notes de livraison (françaises) : chaque champ par la mémoire. Phrase anglaise « As a <rôle>, I want
  <veux>, <pour>. » : la traduction du « pour » porte sa conjonction (in order to, so that) ; « a » ou « an » selon le
  rôle traduit. Les écrans en chemin (`/dev/login`) ne passent pas par la mémoire.
- Pages HTML recopiées (`origine_html`) : le mode opératoire Power BI (français ; sa version anglaise est écrite dans
  `site/en/powerbi/`, la française reste la copie de `site/powerbi/`) et le contenu du design system (explications en
  français, composants de démonstration en anglais : `source=None`, les deux mémoires). Une entrée par bloc (paragraphe,
  cellule, titre) avec ses balises en ligne ; scripts, styles, `<pre>` et dessins tels quels ; `title`, `placeholder`,
  `aria-label` et `alt` traduits. Un bloc aux balises déséquilibrées se traduit texte par texte.
- Markdown : un bloc de code sans langage est un schéma, traduit d'un seul tenant ; un bloc avec langage (```dax) jamais.
- **Tout est traduit** (28/09/2026, lots faits dans l'ordre validé : projets, méthodologie, carrousels, specs, exigences
  et notes, Power BI et design system). Restent tels quels par choix : codes de statut (TO CONFIRM, DONE...), noms
  propres, « View as », code.

## Produire

```bash
.venv/bin/python tools/mesurer.py && .venv/bin/python tools/build.py
make check
```

`tests/test_pages.py` (unittest, Python seul) : l'historique se raconte **au jour près, jamais à l'heure** (Bruno,
26/09/2026). `jour()` et `jour_iso()` ne gardent que la date ; le test refuse toute heure dans les pages écrites par le
hub. Les pages recopiées (specs, prototypes, design system, showcase avec son « 6h30 » de tâche planifiée) et le texte
des notes de livraison (une durée « 2h40 ») n'y passent pas : leurs heures appartiennent à leur dépôt.

Le générateur n'a aucune dépendance (Python seul) ; l'application a les siennes (`uv sync --frozen -p 3.14 --extra web
--extra dev`, Python 3.14 comme le poste et les serveurs) ; le générateur tourne avec ce même `.venv`. Les pages restent du HTML ouvrable depuis un dossier ; leurs scripts
sont `assets/theme.js` du kit (thème, menus, fenêtre de confirmation) et `assets/hub.js` (réglages d'adresses).

Page d'installation pour le poste BNP :

```bash
.venv/bin/python tools/delivery/build_delivery.py --record
```

Serveur local pour regarder (poste de développement) : configuration `hub-local` (port 4400) dans `~/.claude/launch.json`.
Le couper après usage, comme partout.

## Charte

Le kit UI BNP, comme les applications : `hub.css` n'ajoute que les classes du portail, sur les jetons du kit, et ne
redessine aucune pièce du kit (onglets d'un projet = `.tabs`, boutons et champs de Réglages = `.btn` / `.input`).
**0 erreur, 0 avertissement** de `bnp_ui.audit`, vérifié par `tests/test_style.py` (ignoré sans le dépôt `bnp-ui` à
côté). Le contenu défile dans `main.page` du kit (`.wrap` du portail jusqu'au 10/10/2026) : le kit bloque le défilement du corps de page (défaut de la livraison 41,
bas des pages longues coupé, corrigé le 26/09/2026). Sur toute la largeur de l'écran. **Pas d'emoji**, pas de texte explicatif superflu sur les écrans, pas de badge
« données fictives ».

- **Logo** : deux logos comme dans les applications (`.appbar-logo-light` / `.appbar-logo-dark`, depuis le 10/10/2026) :
  `assets/logo-banque.png` et `assets/logo-banque-dark.png`, qui retombent sur les logos neutres `assets/logo.svg` et
  `assets/logo-dark.svg` quand ils manquent (poste de développement, site du kit, dossier ouvert sans serveur). Le logo de la banque n'est **jamais dans ce dépôt** : la page groupée du kit
  (`caravelio/tools/mise-a-jour-groupee.py`, `logo_ps`) le pose dans le dossier du poste s'il n'y est pas ; aucune
  livraison du hub ne l'efface (il n'est dans aucun manifeste).
- **En-tête et menu = ceux du kit UI** (`.appbar` de `components.css`, `theme.js`, copiés du kit par la relève) :
  Accueil, **Projets** (déroule la liste des projets), Architecture, Méthodologie, Design system, **Showcase**
  (déroule les deux carrousels) ; `theme.js` referme les menus au clic ailleurs ou sur Échap et range dans « Plus »
  ce qui ne tient pas. Icône d'onglet IA dessinée par le kit (`bnp_ui.icon`), titre « IA Project Hub - page ».
- **Aucun texte coupé ni chevauché** : contrôler chaque page aux 5 largeurs d'ordinateur (1920 à 1024) avec
  `caravelio/tools/controle-ecrans.js` (`controleEcrans.page(url, largeur)`) avant de livrer. **Ni téléphone ni
  tablette** (12/11/2026, Bruno : « toutes ces applis BNP n'iront jamais sur un téléphone, même tablette c'est pas
  sûr ») : aucun contrôle ni retouche pour eux.

## État

- **Lot 1 (fait)** : accueil, une page par projet, page architecture.
- **Lot 2 (fait)** : specs affichées en entier (rendu Markdown maison, repris des générateurs des dépôts,
  sans dépendance) ; portail réorganisé **par projet et non par dépôt** (TPRM = son prototype + son
  implémentation) ; l'architecture décrite est celle de l'implémentation, un prototype n'en a pas.
- **Lot 3 (fait)** : la pose sur le poste BNP. `tools/delivery/build_delivery.py` écrit la page
  d'installation dans `../../Perso/caravelio/kit-apps/ia-project-hub/index.html` ; `--record` enregistre l'état
  dans `tools/delivery/history/`. Le site entier tient dans **un seul bloc** (92 Ko de base64) ; le
  script crée le dossier parent de chaque entrée, sans quoi `assets/` et `projets/` échoueraient —
  c'est la seule différence avec le script de govco.
- **Lot 4 (fait)** : le site de présentation embarqué sous `/presentation/`, et une image nginx pour
  le servir depuis la VM de la banque — le portail devient lisible depuis n'importe quel poste, au
  lieu de n'exister que là où on l'a posé. La livraison 2 porte les deux (17 fichiers, 223 Ko, un
  seul bloc).
- **Lot 5 (fait)** : GovCo Proto embarqué sous `/prototypes/`, lien depuis la page GovCo.
- **Lot 6 (fait, 24/09)** : la méthodologie IA-driven embarquée (`methodologie.html`), le showcase pris
  dans `ai-driven-delivery/site/`, page Réglages pour les adresses des livrables.
- Ensuite : specs modifiables et backlog vivant — bascule en application (FastAPI, SQLite), d'où la
  séparation contenu / présentation dès maintenant.

Dépôt GitHub privé `bsilva1910/ia-project-hub` ; `caravelio/tools/releve.sh` y pousse.

## Accueil : les fiches ouvrent le projet et ses livrables (30/09/2026)

Demande de Bruno : sur chaque fiche de l'accueil, les badges **Prototype** et **Implémentation** ouvrent le livrable
(nouvel onglet), et « on doit bien comprendre que le badge est cliquable » : `.tag-lien` de `hub.css` (bordure, flèche
typographique, fond plein et soulignement au survol) ; les autres étiquettes (« Implémentation à venir », « Rapports
Power BI ») restent de simples mentions, sans bordure pleine ni flèche. Même adresse que l'onglet Infos
(`data-adresse`, réécrite par `hub.js` d'après Réglages, **sans changer le libellé** : `data-garder-texte`) ; GovCo
Proto = la page embarquée `prototypes/govco.html`. Un bouton **Ouvrir** / Open (`.btn-secondary .btn-sm` du kit) dans le
pied de la fiche mène à la page du projet. Le mot est « Implémentation », jamais « MVP » (Bruno). Depuis le 21/10/2026
(Bruno) le badge de l'implémentation s'appelle **Dev** (il ouvre le lien Dev) et un badge **Prod** (`.tag-prod`) ouvre le
lien Prod, caché tant qu'il n'est pas réglé.

## En ligne sur caravelio (30/09/2026)

Demande de Bruno : le hub aussi sur caravelio, et le sommaire du kit qui y mène. **https://caravelio.net/kit-apps/ia-project-hub/web/**
(mot de passe des démos du kit) : conteneur NAS `ia-project-hub-web`, port **8801**, volume `ia-project-hub-data` (les
exigences modifiées), secret `~/DevIA/secrets/ia-project-hub.env`. Image `docker/demo/Dockerfile` (python:3.14-slim,
`ENVIRONMENT=DEMO`, `AUTH_MODE=choose`, pages de `site/` dans l'image), jamais utilisée dans la banque.
**Mise à jour à la demande seulement** depuis le 26/10/2026 (Bruno : « on perd du temps pour rien » ; du 30/09 au
26/10/2026, à chaque `livrer-tout.sh`) : `HUB_EN_LIGNE=1 caravelio/tools/livrer-tout.sh ...` (étape 5), ou à la main
`docker/demo/deploy-nas.sh` (construit sur le NAS depuis le DERNIER COMMIT, `git archive HEAD`, puis vérifie que le
conteneur sert le `site/en/index.html` de ce commit) ;
`RESET_DATA=1` vide les exigences modifiées. Bloc nginx et lien « Démo » de `/kit/` dans caravelio
(`tools/deployer-site.sh`). **Liens des livrables en ligne** : `HUB_LIENS_EN_LIGNE` (`depot=https://...,...`, écrit par
`deploy-nas.sh`, variable `LINKS`) ; l'appli (`pages.online`) envoie chaque lien `data-adresse` vers la démo du livrable
sur caravelio, et retire le lien de ceux qui n'en ont pas (badge sans flèche à l'accueil, « pas en ligne » dans Infos).
En ligne aussi, ni onglet Réglages (Settings ; ses pages répondent 404) ni liens UAT et Prod (« Lien de prod » jusqu'au 16/10/2026, Int (Prod) jusqu'au 21/10/2026 ; Bruno, 30/09/2026).
Vide (poste, serveur de la banque) = pages telles qu'écrites. Une nouvelle démo sur caravelio : l'ajouter à `LINKS`.
En ligne pas de Monitoring non plus (la page répond 404, l'entrée du menu est retirée).

**Monitoring** (01/10/2026 ; **au tech admin seul, dans le menu Tech admin, depuis l'atelier du 21/10/2026**) :
`/monitoring.html`, servie par l'appli (`flotte.py`, gabarit `monitoring.html`). **Remplie toute seule** (Bruno, 21/10 :
« je n'ai aucun projet ») : chaque livrable de chaque projet à son lien réglé, ou à l'adresse du poste pour Proto et
Dev (`flotte.targets`), puis `HUB_MONITORING` en plus. Lit à
chaque affichage, en parallèle, `/health/details` de chaque application de `HUB_MONITORING` (`Nom=url,...`) avec
`bnp_shared.monitoring.read_remote` et le jeton `MONITORING_TOKEN` (socle 0.6.0) ; une application qui ne répond pas
coûte 3 secondes au plus. Une application doit être au socle 0.6.0 et avoir branché le jeton sur son `/health/details`
(Snow Certif : livraison 22) ; sinon la page dit pourquoi (pas de monitoring, jeton différent, injoignable).
**La fiche ouverte à tous (28/10/2026**, Bruno : « voir ce qui est up, les versions de library, sso / pas sso, via une
API qu'on pourrait appeler, dispo dans chaque projet » ; « pas la peine de monitorer les proto ») : bnp-shared 0.16.0,
`monitoring.info`, servie à **`/health/info`** sans jeton ni compte (en marche, version, `ENVIRONMENT`, `auth` et `sso`,
librairies : Python, bnp-shared, bnp-ui et celles de `LIBRARIES` installées, une doublure dit `+standin`, démarrée le) ;
`/health/details` reste au jeton (ou au tech admin), et `read_remote` lit la fiche quand les détails sont refusés,
absents, sans jeton ou derrière une page de connexion (`Remote.detailed` faux, `note` = pourquoi). Le hub sert les deux
(détails : `diagnostics.run_checks(..., model=False)`, le modèle n'y est pas appelé ; un outil n'est jamais envoyé au
SSO). La page Monitoring : colonnes Connexion (SSO / View as), Librairies (les trois premières, les autres repliées),
Démarrée le ; sans détails, « Détails non lus : ... » à la place des connecteurs et sources. **Plus aucun prototype**
(`flotte.targets` : l'implémentation de chaque projet, en Dev, UAT et Prod). EX-107.
**Colonne Modèle IA** (30/10/2026, Bruno : « il faudrait voir dans le monitoring si llm enabled ») : lue dans la ligne « Language model » des détails (`flotte.model_of`) : Éteint (« LLM_ENABLED off », hub et GovCo), Allumé, ou Pas prêt (son motif en infobulle) ; « non dit » sans détails ou sans modèle. Le hub y dit, sans appeler le service (`diagnostics.language_model(..., call=False)`), la doublure, une variable ou un certificat manquant. EX-125.

## Les variables d'une release en service (01/12/2026)

Bruno : « comparer les variables de chaque appli théorique, ce qu'on est censé embarquer, et ce qu'on a vraiment ». À côté
de l'état « En service » (dev, prod) d'une release, onglet Release et page Release du menu : **Variables OK**, **Problème
de variables** (fenêtre : chaque variable, Manquante ou Inutile, pourquoi, son commentaire en infobulle) ou **Variables non
lues** (raison en infobulle). Le théorique = le `.env.example` du zip de la release (`attendues.declared` : note
« (si X=Y) », « facultatif », le bloc de commentaires au-dessus = l'aide) et ses nouvelles de `VARIABLES-A-REPORTER.txt` ;
le réel = `/health/logs` du conteneur (bnp-shared 0.29.0), lu au clic de la page, en parallèle, seulement pour les
releases en service et avec `MONITORING_TOKEN` (`variables_checked` de `app.py`). Manquante : condition vraie et pas
réglée (sauf facultative), nouvelle et écrite active, ou secret écrit actif (SECRET_KEY) pas réglé. Inutile : réglée
alors que sa condition est fausse (OIDC_* en View as, LLM_CIB_* modèle éteint). Une condition sur un secret ou une
variable que le conteneur ne déclare pas n'est pas jugée. Une variable retirée par la version ne se voit pas (le
conteneur ne donne que ce que déclare son `.env.example`). EX-192 ; tests `tests/test_variables_attendues.py`.
**AUTH_MODE=choose est normal hors production** (même jour : « en dev, choose ou SSO ; à partir de la prod, SSO
obligatoire ») : ligne Sign-in du hub OK hors prod, en échec en prod ; au Monitoring, l'avertissement « Authentication »
/ « View as » des autres applications (bnp-shared jusqu'à 0.30.0) est lu OK hors prod et l'état recalculé
(`flotte.view_as_allowed`). EX-193.

## Les logs par environnement (20/11/2026)

Bruno : « j'aimerais qu'on ait les logs par environnement dans le IA hub car tprm ne démarre pas, et je n'ai aucun dev
pour checker, donc je veux être autonome ». Son choix du même jour, pour une application qui ne démarre pas : **la page
de secours** (ni envoi de l'appli vers le hub, ni volume partagé).

- **Socle 0.22.0** (recopié ici ce jour-là, depuis 0.16.0) : le script de démarrage de l'image lance l'application par
  `python -m bnp_shared.rescue --port 8000 -- sh -c '...'`. La sortie part où elle partait ; ses 300 premières et 300
  dernières lignes sont gardées, sans mot de passe, les premières dans `DATA_DIR/logs/startup.log`. Démarrage en échec :
  le conteneur **reste debout**, `/health`, `/health/info` et `/health/details` répondent 503 (contrôle de santé en
  échec, Erreur au monitoring, jamais « en service »), `/health/logs` donne la sortie et la fin du journal technique au
  seul `MONITORING_TOKEN`. Une application en marche sert la même forme (`logs.report`, route `/health/logs` : jeton ou
  tech admin). Aucune variable nouvelle.
- **Écran Logs** (Tech admin > Logs, `/admin/logs?appli=<projet>&env=<dev|uat|prod>&erreurs=1`, gabarit `logs.html`,
  fin de `flotte.py`) : les mêmes applications que Monitoring (`flotte.targets`), une seule lue à la fois, au clic
  (`monitoring.read_logs`, `logs_reader` de `create_app` pour les tests) : En marche / N'a pas démarré (quand, code),
  sortie du démarrage, journal technique du plus récent au plus ancien, Tout ou Erreurs (avec leur trace). Lien « Logs »
  sur chaque ligne de Monitoring. Tech admin seul, jamais en ligne. EX-154, EX-155 ; tests `tests/test_logs.py`.
- **Par application** : il faut le socle 0.22.0, la route `/health/logs` et le démarrage par `bnp_shared.rescue`. Faits
  le 20/11/2026 : le hub et TPRM Platform (EX-274). Les autres répondent « pas de logs dans cette version ».

**L'écran relu le 03/12/2026** (Bruno : « c'est un peu le bordel », sortie du démarrage en tête, pas de filtre, une
utilisatrice introuvable) : trois onglets, Journal technique d'abord (`logs.view` du socle 0.33.0 : Tout, Erreurs,
Avertissements, Informations avec leur nombre, recherche de mots dans la trace aussi, trace repliée), Sortie du démarrage
(ouverte d'office si l'application n'a pas démarré), Réglages du conteneur ; `?vue=&niveau=&q=`. Une venue sans droits
est une INFO (`logs.no_rights`), jamais une erreur avec trace (`refusal` lu par `calls.watch`) : mêmes règles et même
filtre dans l'écran de logs de TPRM, GovCo, HC Monitoring, Data, E2E et Snow Certif. EX-203.

**Le bruit retiré et l'écran refait au kit (07/12/2026**, Bruno : la sortie du démarrage n'était que des `GET /health... 200
OK`, « pas harmonieux, tout est moche ») : `flotte.startup_view` masque les appels **réussis** (2xx, 3xx) à `/health*`,
`/saison.json`, `favicon*` et `/assets/` (`flotte.NOISE`, sous-chemin permis), jamais un 4xx ou 5xx ; l'écran dit combien,
« Tout montrer » (`tout=1`) les rend. La sortie est un seul bloc (`.log-sortie` de `hub.css`). Dessin : barre `.filters`
(application, `.segmented` des environnements, Relire à droite), carte à `.card-head` (nom, repères, état), `.tabs` avec
leur `.count`, une barre `.filters` par vue. EX-292.

## Le veilleur et les incidents (23/11/2026)

Bruno : « des trucs sont tombés sans qu'on le sache ». **`deploy/veilleur/veilleur.py`** (Python seul, livré dans le zip,
`README.md` et `Jenkinsfile` à côté), lancé par Jenkins **depuis un autre serveur** toutes les 5 minutes : le hub d'abord
(`/health`), puis chaque application que le hub lui donne (**`GET /health/flotte`**, au `MONITORING_TOKEN` : `flotte.targets`,
les maintenances, les livraisons de `a-livrer.json` et celles livrées depuis moins de 20 minutes) ; le hub tombé, la
dernière liste lue sert. Panne confirmée par 3 essais en semaine de 8 h à 20 h (Paris), au 2e passage la nuit et le
week-end (un passage toutes les 30 minutes, 15 si suspect) ; rien pendant une maintenance, une livraison ou les 3
premières minutes d'un conteneur. Remise en route **par SSH** (clé `veilleur-ssh` de Jenkins, `--serveur ENV=user@hôte`) :
`docker start`/`restart`, puis `docker compose up -d` (labels du compose), 2 fois au plus en 6 h, **jamais pour une
application qui n'a pas démarré** (503 de la page de secours : ses logs vont dans le message). **Teams pas branché**
(25/11/2026, Bruno : « oublions la notification et activons ce monitoring » ; le flux Workflows de la banque refuse de
s'activer) : sans les secrets, rien n'est envoyé, l'écran Incidents suffit ; `--teams-essai` essaie un flux. Prévu : Teams par deux flux
« Workflows » (secrets `TEAMS_EQUIPE_URL`, `TEAMS_COPIE_URL`, jamais dans le dépôt) : la conversation **CTO IA Factory -
APS Monitoring** (`TITRE`, personnes de `EQUIPE` mentionnées, réglées dans le script), et les usagers avec `COPIE` en copie
(Bruno ; les PO plus tard) : « indisponible », puis « était indisponible, toutes nos excuses ». Le lundi à 8 h, le
récapitulatif du week-end. Mémoire entre deux passages : `--etat` (hors de l'espace de travail du job). Son passage et
ses incidents vont au hub (**`POST /health/incidents`**, au jeton ; gardés pour le passage suivant si le hub ne répond pas ;
un incident ouvert que le veilleur n'envoie plus est clos à son passage). Écran **Tech admin > Incidents**
(`/admin/incidents`, `incidents.py`, gabarit `incidents.html`, migration `0024` : `hub_incidents`, `hub_maintenances` ; le
dernier passage dans `hub_settings`, clé `veilleur`) : tuiles (en cours, 30 jours, rétablissement moyen, dernier passage,
en retard après 70 minutes), incidents avec cause, actions et messages Teams, clore à la main, maintenances déclarées et
annulées. Tech admin seul, jamais en ligne. EX-156 à EX-158 ; tests `tests/test_incidents.py`, `tests/test_veilleur.py`
(HTTP, SSH et Teams imités). Pas fait : les modèles d'IA (disponibles, lents), les PO prévenus.

**Le suivi des incidents (07/12/2026**, Bruno : « une gestion pour la création d'incidents pour avoir un suivi propre. In fine
ils devront aller dans ServiceNow » ; « le PO doit les voir mais c'est les tech admins de la plateforme qui gèrent »).
Conception : `docs/superpowers/specs/2026-12-07-gestion-incidents-design.md`. Une seule table `hub_incidents` (migration
`0044` : origine, catégorie, état, projet, qui l'a ouvert, assigné, titre, impact, urgence, priorité, résolution, chemin,
version ; table `hub_incident_notes`, les notes de travail et chaque changement) ; le stock reçoit catégorie, état et
priorité. États : `propose` → `nouveau` → `en_cours` ↔ `en_attente` → `resolu` → `clos` (7 jours après), et
`pas_un_incident` (avec sa raison). Priorité = matrice impact × urgence de ServiceNow (P1 à P5). Origines : veilleur,
passerelle (modèle, P2), hub (propositions), tech admin, utilisateur. **Le veilleur** ouvre seul une panne franche de la
prod (P1) et propose le reste ; il ne touche jamais ce qu'un tech admin a décidé et ne clôt que ses incidents
(`revenu_seul`). **Le hub propose** (`incidents_suivi.propose`, tâche `watching`) : accès refusés en prod d'une personne
non déclarée (`acces:<projet>:<uid>`, dit si elle entre en dev ; close seule une fois déclarée ou après 7 jours sans
refus ; réarmée après 24 h de silence), erreurs nombreuses (`vitrine.MANY_ERRORS`) et lenteur des 3 derniers relevés
(réarmées quand le signal a manqué un relevé). **Un problème de « Besoin d'aide ? »** devient un incident `a_classer`
(P3) ; une question reste une demande d'aide. **Tech admin** : liste (propositions, en cours par priorité, historique),
fiche `/admin/incidents/<n>` (champs, état, notes, résoudre, pas un incident), « Ouvrir un incident » ; `incidents_suivi.py`.
**PO** : bloc Incidents du Résumé (`<!--hub:incidents:clé-->`), fiche en lecture `/incidents/<n>` (le tech admin y est
renvoyé vers la sienne, les autres 404). La Météo et les nouveautés ne comptent que les incidents techniques et vrais
(`technical_only`, `COUNTED`). Tableau de bord : « n proposition(s) d'incident à valider ». Jamais en ligne. EX-285 à
EX-290 ; tests `tests/test_incidents_suivi.py`, `tests/test_incidents_ecrans.py`. Pas fait : export ServiceNow, suivi
par l'utilisateur de son signalement, Teams.

**Deux retours du même jour** (Bruno) : **un accès refusé en prod n'est pas un incident** (« c'est une demande à vérifier »,
suivie côté droits d'accès) : `propose` ne lit plus que la météo (erreurs, lenteur) ; les refus restent tracés (`refus.py`,
tableau de bord) ; les propositions `acces:` en attente passent « pas un incident » (Demande d'accès, « Accès refusé : suivi
dans les droits d'accès ») à chaque `init-db` (`dismiss_access`, rien supprimé, un incident validé intouché ; EX-293). **Les
écrans refaits avec le kit** (« ne ressemble à rien ») : propositions en `.card` d'une `.card-grid`, catégorie en champ,
boutons dans `.card-foot`, détail coupé à 220 caractères ; « Ouvrir un incident » et les fenêtres en `.form-grid` ; fiche en
`.kv`, gestes d'état en tête, « Qualification » (catégorie, assigné, impact, urgence : `/champs` reclasse aussi). Un
`.grid-2-1` du kit veut aussi `.grid` (sans elle, tout s'empilait). EX-287, EX-288.

## Historique : Métier / Technique / Tout (25/09/2026)

Chaque livraison d'un projet a un type, lu par `tools/mesurer.py` dans `tools/delivery/types.json` du dépôt :
`metier` (ce qu'un utilisateur voit ou fait dans l'application) ou `technique` (installation, poste, serveur, zips,
pages du kit). `caravelio/tools/livrer-tout.sh` l'écrit à chaque livraison ; les livraisons d'avant le 25/09/2026 ont
été typées ce jour-là en relisant chaque note et les fichiers touchés (une déduction automatique d'après les fichiers se
trompait sur 14 livraisons sur 103). `chronologie()` de `tools/build.py` rend trois boutons de même taille (Métier par
défaut, Technique, Tout, avec leur nombre) en HTML et CSS seulement (radios + sélecteurs `~`) : le site garde un seul
script. Une livraison sans type compte comme métier.

## Mise à jour depuis la page « Tous les projets »

Depuis la livraison 43, le hub y est une application comme les autres : même contrôle du poste, même installeur, même
zip pour le serveur, lancé à la fin avec les autres. Livrer : `caravelio/tools/livrer-tout.sh ia-project-hub=technique`
(ou métier) ; le relevé (`releve.sh`) enregistre toujours une livraison quand les chiffres bougent.

## La page d'un projet : des onglets (25/09/2026)

Demande de Bruno : un onglet par sujet plutôt qu'une longue page où tout s'empile (« ça fait trop fouillis »).
`pages_projet()` de `tools/build.py` écrit une page par onglet (`ONGLETS_PROJET`), chacune avec le nom du projet, son
sujet et la barre d'onglets :
1. **Infos** (`<projet>.html`, « Summary » en anglais) : résumé, tableau de l'essentiel avec **les liens du projet, sans
   adresse en clair** (Bruno, 30/09/2026 : « on n'affiche pas de lien localhost ») : ligne « Liens » (Links) avec Proto,
   Dev, UAT et Prod (UAT et Prod `hidden` tant que leur adresse n'est pas réglée ; libellés identiques en anglais ;
   avant le 21/10/2026 Proto, Dev, Int (Prod) ; avant le 16/10/2026 au soir : « Lien », « Lien de dev », « Lien de prod »), puis « Pas encore implémentée » (Not yet
   implemented) sans implémentation ; `a[data-adresse][data-env][data-garder-texte]` que l'application (ou `hub.js`)
   envoie vers les adresses de l'onglet Réglages ; GovCo Proto : sa page embarquée, fiches des livrables, rapports Power BI et mode opératoire, santé ;
2. **Besoin** ;
3. **Specs fonctionnelles** (`-specs`) : ce que le métier attend, les documents eux-mêmes, dépliables ;
4. **Specs détaillées** (`-specs-detaillees`) : comment la demande a été tranchée et construite ;
5. **Exigences** : l'avancement de l'implémentation ;
6. **Indicateurs clés de succès** (`-ksi`, Key Success Indicators) et 7. **Conduite du changement** (`-changement`,
   Change Management), demandés par Bruno le 28/09/2026 : des textes rédigés (`contenu/redaction/<projet>-ksi.md` et
   `-changement.md`, et leur `.en.md`), **le même plan pour tous les projets** (KSI : ce que le projet doit améliorer,
   tableau des indicateurs avec leur cible « à fixer avec le métier » sauf cible écrite dans le besoin, suivi, reste à
   décider ; changement : ce qui change pour chacun, parties prenantes, communiquer, former, basculer, risques
   d'adhésion, reste à décider). Rédigés par Claude depuis les dépôts, aucune valeur inventée ;
8. **Livraisons**, métier et techniques ;
9. **Réglages** : les liens du projet, Proto, Dev, UAT et Prod.

Les onglets **Proto** et **Implémentation** ont été retirés le 26/09/2026 au soir (Bruno : des redites d'Infos) ; ce
qu'eux seuls montraient est remonté dans Infos. La pile est sur la page Architecture.

Un onglet qui n'aurait qu'une phrase « rien ici » n'est pas affiché (Power BI : Infos, Besoin, Livraisons) ; Infos et
Livraisons restent toujours. Il n'y a plus de page `<dépôt>-specs.html` : les
documents sont dans les onglets Specs. Le rangement fonctionnelle / détaillée se décide par série de documents dans
`SPECS_DETAILLEES` de `contenu/projets.py` (aujourd'hui : `e2e-mapping-proto/implementation` et, de `govco`, la seule
fidélité des panoramas : ses revues du prototype et de l'implémentation sont fonctionnelles depuis l'atelier du
21/10/2026 ; une clé à trois éléments range un seul document) ; toute autre série est fonctionnelle. Une nouvelle série de specs dans un dépôt : décider où elle va.

## Avancement de l'implémentation : les exigences (25/09/2026)

Idée de Bruno : tirer du prototype une liste d'exigences « En tant que..., je veux..., pour... » (une par action
utilisateur, rangées par persona puis par fonction) et suivre l'implémentation en pourcentage. La liste vit dans le
dépôt de l'implémentation (`docs/exigences.md`) ; `tools/mesurer.py` (`_exigences`) la lit **dans le dernier commit**,
avec les marqueurs `@pytest.mark.exigence("EX-0NN")` des tests. Double coche, calculée par `etat_exigence()` de
`tools/build.py` : **à valider** = au moins un test la prouve (une livraison ne part que tests au vert), **validée** =
colonne Suivi `validée le ... par ...` et toujours un test, **régression** = validée sans test, **annulée** (`annulée le
... par ... : raison`, l'exigence reste, barrée) = hors du total. Onglet Exigences de la page projet : deux jauges (couvertes, validées), puis la liste par persona repliée, filtre À faire / À valider /
Validées / Tout en HTML et CSS seuls (mêmes boutons que le filtre des livraisons). Une ligne dans le tableau de
l'essentiel. Pilote : TPRM ; les chiffres du jour sont sur la page de chaque projet. Projet avec prototype et implémentation mais
sans liste : la section le dit.

La liste bouge (Bruno, 25/09/2026) : **ajout à la main** (colonne Origine `ajoutée le ... par ...`, affichée sous
l'exigence), **ajout par une mise à jour du prototype** (`caravelio/tools/exigences-proto.py <dépôt>` compare la ligne
`Prototype relu : <dépôt>@<commit>[:<chemin>] le ...` au dernier commit du prototype, `--relu` l'avance ; GovCo, page
unique, se désigne par `caravelio@...:kit-apps/govco/proto/index.html`), **annulation**. Un projet qui n'a qu'un
prototype (E2E, Snow) garde sa liste dans le dépôt du prototype : section « Les exigences de la future
implémentation », rien de couvert ; la liste partira dans le dépôt de l'implémentation quand il existera.

## Le portail, un projet comme les autres (20/10/2026)

Bruno : « ia-project-hub doit devenir lui-même un vrai projet dans le IA Project Hub ». Projet `hub` de
`contenu/projets.py` (implémentation `ia-project-hub`, port 8801, sans prototype), dépôt relevé par `tools/mesurer.py`
(`DEPOTS`) comme les autres : livraisons, santé, usage de l'IA. Il est sorti de l'outillage (`OUTILLAGE` de mesurer.py,
`OUTILLAGE_IA` de projets.py) : le travail fait dans ce dépôt compte pour lui. Textes rédigés `hub-besoin`, `hub-ksi`,
`hub-changement` (et leur `.en.md`).

**Ses exigences** (21/10/2026, Bruno : « tous les projets doivent avoir des requirements (ia hub donc compris) ») :
`docs/exigences.md`, écrite d'après ce que l'application fait déjà (personas : tous les utilisateurs, PO, tech admin,
personne qui présente, intégrateur, personne qui tient le portail). Les tests **de l'application** portent
`@pytest.mark.exigence("EX-0NN")` (marque déclarée dans `pyproject.toml`) ; ceux du générateur restent en Python seul,
et ce qu'ils sont seuls à prouver attend une validation à la main. Rendue comme le socle (`avancement(...,
prototype=False)`). Avec la liste, `livrer-tout.sh` contrôle les livraisons métier du hub comme les autres.

**Power BI aussi** (même jour) : pas de dépôt, sa liste vit dans le kit de caravelio, `kit-powerbi/docs/exigences.md`,
lue par `_powerbi()` de `tools/mesurer.py` dans le dernier commit de caravelio (`POWERBI["exigences"]`). Aucun test
automatique : elle se coche à la main (`validée le ...`), sur un rapport ouvert dans Power BI Desktop. Test
`tests/test_releve_exigences.py`. Les textes de ces deux listes sont dans la mémoire de traduction anglaise.

## Le Portail Manager, un projet du portail (17/11/2026)

Bruno : « il faut intégrer manager portal dans le IA hub ». Projet `manager` de `contenu/projets.py` (implémentation
`manager-portal`, port 8808, sans prototype, comme `data`), dépôt relevé par `tools/mesurer.py` (`DEPOTS`) : livraisons,
exigences (26, personas Toute personne, Tech admin, Application qui publie ses tâches, Intégrateur), santé, usage de
l'IA. Textes rédigés `manager-besoin`, `manager-ksi`, `manager-changement` et leur `.en.md`. Sa spec est une spec du hub
(`docs/specs/portail-manager-2026-11-17.md`, comme celle des données) : elle se lit sur le projet du hub, pas sur le sien ;
le besoin du projet la cite. Le contrat des tâches (`bnp_shared.tasks`, socle 0.19.0) se lit sur le projet du socle.
HC Monitoring (EX-203) et GovCo (EX-281) publient leurs tâches.

## Le socle commun, un projet technique (01/10/2026)

Demande de Bruno : un projet technique qui décrit la librairie partagée `bnp-shared`, ses fonctions, son implémentation
et ses contrats d'interface, avec des exigences techniques. Projet `socle` de `contenu/projets.py` (`"socle": True`, ni
prototype ni application à ouvrir), carte « Projet technique » à l'accueil. **Tout est relevé sauf deux textes** :
`_socle()` de `tools/mesurer.py` écrit `SOCLE` dans `contenu/releve.py` (version, versions publiées = étiquettes
`v<x.y.z>` et leur section du `CHANGELOG.md`, fonctions et classes publiques de chaque module lues par `ast` dans le
dernier commit avec leur ligne d'appel et la première phrase de leur documentation, version embarquée par chaque
application dans `libs/shared/bnp_shared`, exigences techniques de `bnp-shared/docs/exigences.md`). `contenu_socle()` de
`tools/build.py` en fait six onglets (`ecrire_onglets`, commun à tous les projets ; `LIBELLES_SOCLE` renomme deux
onglets) : Infos (essentiel + version par application, « mise à jour au besoin seulement »), Besoin
(`redaction/socle-besoin.md`), **Fonctions** (onglet Specs fonctionnelles, relevé), **Implémentation et contrats**
(onglet Specs détaillées, `redaction/socle-contrats.md` : architecture, réglages, connexion, droits, journal scellé,
journal technique, données, diagnostic, copie et versions), Exigences, Livraisons (= versions publiées). La
documentation du code est en anglais : sa traduction française est dans `contenu/traductions/fr.json`. Après une
nouvelle version du socle : relever, rattraper les traductions, relire `socle-contrats.md` si un contrat a changé.

## Chaque livraison porte ses exigences (01/10/2026)

Bruno : « si on relivre, il y a forcément une nouvelle exigence ». Une exigence est **livrée** quand, depuis la livraison
précédente du dépôt, elle est nouvelle dans `docs/exigences.md`, son texte (rôle, je veux, pour) a changé, ou un test la
déclare prouvée pour la première fois ; une validation ou une annulation n'est pas une livraison. Le calcul est à un
seul endroit, `caravelio/tools/exigences-livrees.py` (git : le commit qui a ajouté `history/NNNN.json`) :
`livrer-tout.sh` refuse une livraison **métier** d'une implémentation qui n'en apporte aucune (pas d'exception ;
hors règle pour l'instant : prototypes, livraisons techniques) et écrit la liste dans `history/NNNN.json` (clé
`exigences`) ; les livraisons passées ont été remplies une fois par `--remplir`. `_livraisons` de `tools/mesurer.py`
la relève, `exigences_livrees()` de `tools/build.py` l'affiche sous la livraison (« N exigence(s) livrée(s) : EX-012... »,
20 au plus, le « je veux » en infobulle), chaque numéro lié à `<projet>-exigences.html#EX-012` quand l'onglet
Exigences montre cette liste. Chaque ligne d'exigence porte `id="EX-012"` ; `hub.js` (`exigenceVisee`) ouvre son groupe
et la met à l'écran, `:target` la surligne.

## Exigences modifiées sur le portail (28/09/2026)

Demande de Bruno : ajouter, modifier et supprimer une exigence depuis l'onglet Exigences (bouton « Modifier » sur
chaque ligne, « Ajouter une exigence » au-dessus de la liste) ; **le PO du projet** depuis le 20/10/2026 (tout le
monde du 30/09 au 20/10/2026 ; avant : administrateur ou PO du projet). La liste relevée ne change pas : les modifications vivent dans la base du hub
(`hub_requirement_changes`, migration 0003), par-dessus elle.

- **Dessin commun** : `apps/ia_project_hub/ia_project_hub/exigences.py` (Python seul) dessine la liste pour `build.py`
  et pour l'appli. `build.py` l'écrit entre `<!--hub:exigences:<projet>-->` et `<!--/hub:exigences-->` et pose
  `site/exigences.json` (et `site/en/`) : chaque exigence déjà dite dans la langue du dossier, avec son état. L'appli
  (`modifications.py`) redessine ce bloc avec les modifications et les boutons. Sans modification, la liste est celle
  du relevé (test). `exigences.json` n'est jamais servi.
- **Ajouter** : numéro suivant (`EX-nnn`), rangée après la dernière de son persona et de sa fonction, note « Ajoutée le
  ... par ... » ; elle se supprime pour de bon. **Modifier** : seuls les champs qui diffèrent du texte relevé (dans la
  langue du formulaire) sont gardés, la même valeur dans les deux langues ; revenir au texte efface la modification.
  **Supprimer** une exigence du dépôt = l'**annuler** avec une raison (méthode : un numéro n'est jamais retiré),
  barrée, hors du total ; « Rétablir » la ramène.
- **Exporter les modifications** (`/exigences/<projet>/export.md`, en français) : les lignes au format de
  `docs/exigences.md`, rangées Ajoutées / Modifiées / Annulées, à reporter dans le dépôt ; une fois reportées et
  relevées, elles sont dans la liste et la modification en base ne change plus rien.
- Limite connue : la ligne « Avancement » de l'onglet Infos reste celle du relevé.

### Challenger une nouvelle exigence avec l'IA (19-20/10/2026)

Bruno, 19/10 : à la création d'une exigence, un LLM vérifie qu'elle ne s'oppose pas à une existante ; s'il y a
opposition, proposer l'une ou l'autre, ou une réécriture. 20/10 : « challenger la demande pour qu'on puisse la
développer sans se poser de questions » : elle existe déjà, elle est opposée, ou il faut la compléter, **en prenant en
contexte l'ensemble des specs et des exigences de l'appli**.

- **Le modèle de la banque, comme GovCo** : `llm.py`, seul module qui importe `cto_office` (librairie du CTO Office ;
  ses réglages sont lus par elle, jamais par le hub ; **préfixés `LLM_CIB_` depuis le 21/10/2026**, message du CTO
  Office : `LLM_CIB_API_URL`, `LLM_CIB_MODEL`, `LLM_CIB_TOKEN_URL`, `LLM_CIB_CLIENT_ID`, `LLM_CIB_CLIENT_SECRET`,
  `LLM_CIB_CERT_FILE_PATH`, `LLM_CIB_TLS_PRIVATE_KEY`, facultatif `LLM_CIB_MODELS_URL` ; sous les anciens noms
  sans préfixe, cto-office ne démarre plus le modèle ; **les deux certificats renommés le 28/10/2026**, message de
  Marc Poisson du CTO Office pour la prochaine version : `LLM_CIB_RESOLVED_CERT_PATH` devient `LLM_CIB_CERT_FILE_PATH`
  et `LLM_CIB_RESOLVED_KEY_PATH` devient `LLM_CIB_TLS_PRIVATE_KEY`, dans le hub et TPRM Platform ; GovCo et Com'it
  restent à faire ; `VARIABLES-A-REPORTER.txt` du prochain zip le dit à l'intégrateur). `llm.REQUIRED` compte les deux certificats et `check` dit aussi
  un certificat absent de son chemin (`llm.missing_files`).
  `LLM_ENABLED` (éteint par défaut) ; extra `llm` ; doublure `libs/cto-office-standin` pour le poste de développement
  (ne répond jamais), retirée par le Dockerfile, le lanceur du poste installe le vrai paquet (étape 3 bis).
  `ia-project-hub check` a sa ligne « Language model ». Rien ne part hors de la banque. 60 s au plus par appel.
- **Le contexte** : `build.py` (`contexte_ia`) écrit `site/contexte-ia.json` (une seule copie, jamais servi) : par
  projet, la demande initiale (`besoin` de `contenu/projets.py`) et les documents de spécification de ses dépôts tels que
  remis, jamais traduits ; d'un document versionné (même famille, même titre), la dernière version seule ; les autres
  du plus récent au plus ancien (TPRM : 4 documents, 82 000 caractères le 20/10/2026). `llm.context` les envoie tant
  qu'ils tiennent dans `CONTEXT_LIMIT` (200 000 caractères) ; l'écran nomme ceux laissés de côté. Avec eux, les
  exigences actives du projet (modifications du portail comprises, annulées exclues).
- **Le verdict** (JSON du modèle) : `duplicates` (existe déjà), `conflicts` (opposée ; une exigence à la fois doublon et
  opposée compte comme opposée), `questions` (ce qu'un développeur devrait encore demander, que les specs et les
  exigences ne disent pas ; 5 au plus), `proposal` (réécrite, gardée seulement s'il y a opposition ou questions). Un
  numéro inconnu de la liste est ignoré.
- **Écran** : bouton « Vérifier avec l'IA » du formulaire d'ajout (seulement si `LLM_ENABLED`, jamais sur une
  modification), `POST /exigences/<projet>/ajouter/verifier` : rien n'est enregistré. L'écran dit avec combien de
  documents et d'exigences il a relu, puis « Rien à redire » ou les cartes Existe déjà, En opposition, À compléter
  (questions numérotées). Choix quand une existante est citée : **Garder la nouvelle** (`/ajouter/garder` : ajoutée ;
  chaque opposée cochée d'office est annulée « En opposition avec EX-nnn », chaque doublon coché (pas d'office) annulé
  « Remplacée par EX-nnn » ; supprimée si ajoutée sur le portail, après confirmation), **Garder l'existante** (retour à
  la liste, rien d'enregistré), **Réécrire** / **Compléter** (la proposition du modèle est dans le formulaire, à
  enregistrer ou revérifier). Modèle éteint, absent, lent ou illisible : l'écran le dit, l'exigence s'enregistre quand
  même. Le journal technique note les nombres, jamais les textes.
- Tests `tests/test_conflits.py` (le modèle imité par `create_app(..., llm_call=...)`).

## Le SSO de la banque (20/10/2026)

Comme GovCo : OpenID Connect par `sso_cib`, la librairie du CTO Office, au travers de `bnp_shared.sso` (socle recopié
en **0.10.0** ce jour-là ; avant 0.6.0, avec un mode `header` que le socle a retiré en 0.7.0). Il nomme ;
les droits sont ceux déclarés sur le portail (« Les rôles du portail ») : une personne qu'il reconnaît et que personne
n'a déclarée lit le portail.

- `AUTH_MODE=sso` + `OIDC_ISSUER_URL`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` (obligatoires, sinon refus au démarrage),
  facultatifs `OIDC_REDIRECT_URI`, `OIDC_SCOPES`, `OIDC_USE_PKCE`, `OIDC_AUTHORIZATION_ENDPOINT`, `OIDC_TOKEN_ENDPOINT`
  (`.env.example`, notes `(si AUTH_MODE=sso)`). Le serveur de la banque reste en `ENVIRONMENT=DEV` + `AUTH_MODE=choose`
  tant que Bruno ne dit pas de l'allumer.
- Extra `sso` ; doublure `libs/sso-cib-standin` (copie de celle de GovCo, ne connecte personne) dans `[tool.uv.sources]`,
  retirée par le Dockerfile (`sed '/-standin"/d'`, `--extra sso`) ; le lanceur du poste installe le vrai paquet
  (étape 3 bis, avec cto-office).
- `ui_web/app.py` : `who()` lit le cookie d'identité signé de bnp-shared (`ia_project_hub_sso`, durée `SESSION_HOURS`) ;
  personne = `access.SignInNeeded` : une page (GET) part vers `/sso/login?then=<page>`, un formulaire répond 401
  « Connexion expirée ». `GET /sso/login` (`sso.start`, cookie du trajet dix minutes) ; le retour à
  `settings.callback_path` (`sso.finish`) pose le cookie d'identité et ramène à la page ; un retour raté relance une fois
  (cookie `_retry`, comme GovCo), puis 401 « Connexion refusée » avec la raison de bnp-shared (en anglais). Hors SSO, ces
  deux adresses répondent 404. Sans connexion restent ouverts : feuilles de style, scripts, logos, `/health`, `/langue`.
  Les cookies du SSO : `httponly`, `samesite=lax`, `Secure` en HTTPS. Le sous-chemin (`APP_ROOT_PATH`) est gardé à
  l'aller et au retour.
- **Le nom** (`access.signed_in`) : prénom et nom du jeton d'identité, sinon le nom affiché par le SSO, sinon
  l'identifiant ; il signe `changed_by` des exigences et des adresses. Le menu du compte le montre, puis une section
  `SSO_LABEL` (« SSO ») avec ce que le SSO a donné : nom reçu, `UID` de la banque s'il y en a un, adresse (`.user-menu-role`
  du kit, aucune classe ajoutée).
- `ia-project-hub check` : lignes « Sign-in » (personne d'identifié en `choose` : avertissement ; SSO : paquet absent,
  doublure, injoignable, ou l'adresse à enregistrer) et « SSO discovery » (l'adresse que `sso_cib` interroge).
- Tests `tests/test_sso.py` (sso_cib imité comme son README le décrit, et la doublure chargée telle quelle).

## Santé des applications (26/09/2026)

Chaque livraison d'une application écrit, par `caravelio/tools/livrer-tout.sh`, une `sante.json` (version du kit, audit
du style, pages contrôlées aux largeurs d'ordinateur (1440, 1280, 1024 depuis le 12/11/2026) et écarts, tests réussis et ignorés, couverture). **Où la chercher : une seule
constante, `SANTE_MOTIF` de `tools/mesurer.py`** (`caravelio/kit-apps/{app}/livraisons/{n}/sante.json`, relatif aux
dépôts voisins, `{n}` avec ou sans zéros). **Plus aucune capture d'écran** depuis le 26/09/2026 au soir (Bruno : « les
images n'apportent pas grand-chose, ça alourdit le process »).

- `sante()` lit la plus récente ; sans elle, la version du kit vient de `libs/ui/bnp_ui/__init__.py` de l'application et
  la dernière livraison de `tools/delivery/history`. Tout champ absent ou mal formé reste `None`, affiché « pas encore
  relevé ». La version courante du kit (`bnp-ui/bnp_ui/__init__.py`) est relevée dans `KIT_COURANT` : une application
  plus ancienne est marquée « en retard ».
- Rendu : `fiche_sante()` (onglet Infos, une fiche par application, même dessin que les étapes).
- Tests : `tests/test_sante.py` (dépôts voisins imités dans un dossier temporaire, avec et sans `sante.json`).


## Fichiers du portail versionnés (26/09/2026)

Chaque page charge `assets/*.css|js` et l'icône avec `?v=<empreinte>` (`empreinte()` de `build.py`, 8 caractères du
SHA-1 du fichier) : sur le poste, une livraison du portail ne vide aucun cache, un navigateur rechargerait sinon
l'ancienne feuille de style. `poser_design_system()` tourne donc en premier dans `main()`.

## Textes rédigés et deux niveaux (26/09/2026 soir)

Demande de Bruno : Architecture, Méthodologie et Specs se lisent sur **deux niveaux**, une vue d'ensemble puis la
version complète, avec **le même dessin** : le sélecteur « Vue d'ensemble / Version complète » du kit (`.segmented`,
`niveaux()` de `build.py`) sous le titre, puis le texte avec son sommaire à gauche (`texte_a_sommaire()`). Le besoin
d'un projet est enrichi de la même façon, la demande initiale et sa source restant affichées dessous.

Les textes rédigés vivent dans **`contenu/redaction/`**, en Markdown (moteur `tools/markdown.py` : `##` devient un titre
de niveau 3, un paragraphe par ligne) : `architecture.md` et `architecture-complete.md`, `methodologie.md` (la vue
d'ensemble ; la version complète reste `contenu/methodologie.md`, le texte de Bruno, intact), `<projet>-besoin.md`,
`<projet>-specs.md` et `<projet>-specs-detaillees.md` (la vue d'ensemble d'un onglet de specs ; les documents remis
passent en `<onglet>-complet.html`). **Rédigés par Claude à partir des dépôts et des textes remis, sans mention**
(choix de Bruno, 26/09/2026) : rien d'inventé, pas de valeur réelle de la banque. Un fichier absent = la page garde un
seul niveau. Tests : `tests/test_niveaux.py`.

- **Image du serveur, retours de l'intégrateur du 28/09/2026** : le serveur de la banque est un **serveur de dev**, sans `.env`
  ni authentification unique configurée. En `ENVIRONMENT=PROD`, l'image s'arrêtait au démarrage (`AUTH_MODE=password needs
  an APP_PASSWORD`). L'image démarre donc en `ENVIRONMENT=DEV` + `AUTH_MODE=choose` (personne d'identifié), sans aucun réglage ; la
  production donnera `ENVIRONMENT=PROD`, `AUTH_MODE=sso` (ses `OIDC_*`) et `SECRET_KEY` dans son `.env` (le verrou prod de
  `bnp_shared.config` ne change pas). Sans `.env`, `docker compose up` démarre l'image sans aucun réglage, comme ce serveur.
- **Utilisable dès le lancement en dev (28/09/2026, Bruno)** : les rôles sont en base, une base neuve est vide.
  Au premier démarrage de l'image en View as, le script de démarrage déclare les mêmes personnes que
  `tools/local/lancer-local.ps1` sur le poste (TPRM/E2E/Snow Certif : `init-db --people-per-role`, une personne par
  rôle ; GovCo et le hub : `seed-demo --if-empty` hors production). Derrière le SSO, rien n'est inventé. **Hub : `seed-demo`
  déclare un tech admin, deux PO et un lecteur fictifs** sur une table vide (voir « Les rôles du portail »).

## Atelier du 21/10/2026 : la refonte du portail

Bruno, 21/10/2026 (« fais tout » après le compte rendu de l'atelier). Ce qui a changé, et où.

- **Menu** : Accueil, Projets, **Méthodologie** (déroule : la méthodologie, Architecture, Design system, Usage IA, les
  deux carrousels), **Tech admin** (Droits d'accès, Monitoring, Release ; `admin_entry` de `app.py`). Plus de menu
  Showcase ni d'entrée Monitoring pour tous.
- **Statut d'un projet** (`statuts.py`, commun à build.py et à l'appli) : en prototypage, en développement (une
  implémentation existe), **en recette** (UAT réglé et actif, depuis le 22/10/2026), **en production** (son lien Prod est
  réglé et actif, ou une release y est passée sans que Prod soit décochée ; le statut est l'environnement actif le plus
  élevé, `portail.project_statuses` ; Dev décoché sans rien au-dessus = prototypage : l'appli redessine
  `<!--statut:clé-->`, les fiches `data-statut` et les tuiles `<!--hub:tuiles-->`). L'accueil : tuiles Portefeuille et une
  par statut, qui filtrent les fiches (radios et `:has`, sans script) ; chaque fiche : badge du statut, un seul bouton
  **« Accéder à... »** (`details.menu-local.acces-env`, Prototype, Développement, UAT et Production cachés tant qu'ils ne
  sont pas réglés), l'avancement en badge (« Avancement N % », plus de jauge depuis le 22/10/2026) ; en pied, plus de
  compte des livraisons. Les badges Prototype / Dev / Prod de la fiche n'existent plus.
  **Fiche revue le 26/10/2026** (Bruno, sur maquettes, style « mini-tuiles ») : sous le nom, le statut et l'avancement
  en badges ; l'avancement **arrondi vers le bas** au dixième, la décimale seulement quand elle compte (`pourcent` :
  35,7 %, 97 % ; 100 % seulement si tout y est) ; puis le sujet et le résumé, et dessous (Bruno, même jour) trois mini-tuiles au bas de la fiche, alignées d'une fiche à l'autre (`chiffres_carte`, `.chiffres-carte` de
  hub.css) : **Personas**, **Couverture des tests** (de l'implémentation, sinon du prototype ; `sante`), **Exig. à
  valider** (en dev, à valider par le PO, sur le total ; « Req. to validate »), une tuile absente quand son chiffre
  n'existe pas. Les personas (`personas_comptees`) : les libellés des exigences actives, sans « Tous... » ni le tech admin
  (`PERSONAS_HORS_COMPTE` de `contenu/projets.py`), une variante de périmètre comptée avec son persona et un regroupement
  de plusieurs personas jamais (`PERSONAS_REGROUPEES`, par projet ; un libellé nouveau compte d'office, un libellé rangé
  qui disparaît des exigences fait échouer un test). En pied, une ligne **« Démarré le ... (N jours) »** (`dates_carte` :
  premier jour de travail avec l'IA, `USAGE_IA`, sinon premier commit du premier dépôt, jusqu'à `RELEVE_LE`) ; la
  création faisait doublon. Le titre « IA Project Hub » de l'accueil n'est plus lu que par les lecteurs d'écran
  (`.sr-only`). Limite : ces chiffres sont ceux du relevé, l'application ne les recompte pas avec les exigences modifiées
  sur le portail.
- **Page d'un projet** : en tête le nom, le statut, les boutons des environnements et le crayon des liens (tech admin) ;
  onglets **Résumé** (ex-Infos), **Spécifications** (menu : Besoin, Specs fonctionnelles, Specs détaillées, KSI, Conduite du
  changement), Exigences, Livraisons, **Architecture** (`-architecture`), Usage IA, **Release** (`-release`, tech admin et
  releases allumées). `ONGLETS_PROJET` et `SPECIFICATIONS` de build.py. Le Résumé : démarrage, **PO et co-PO**
  (`<!--hub:po:clé-->`, déclarés sur Droits d'accès, chacun avec un lien Teams si son e-mail est connu), premier et dernier
  build par environnement (prod : `<!--hub:prod:clé-->`, les releases prises par Jenkins), tuiles des exigences
  (`<!--hub:kpi:clé-->` recomptées par l'appli : à implémenter, en dev à valider, validées, en production, régressions),
  la courbe du nombre d'exigences, l'**usage de la production** (`<!--hub:usage-app:clé-->` : utilisateurs uniques,
  revenus, temps, lus dans `usage` du `/health/details` de la prod ; « non remonté » tant que l'application ne le donne
  pas — bnp-shared ne le fournit pas encore), la santé. Plus de ligne « Liens » ni « Livraisons N dont M métier ».
  L'onglet **Architecture** dessine le flux Utilisateurs → SSO → application (versions de bnp-shared et bnp-ui) →
  connecteurs et sources déclarés au monitoring (`<!--hub:archi:clé-->`, lus en prod, sinon UAT, sinon dev). Sous le
  besoin rédigé, plus de demande initiale (« ça n'a rien à faire ici ») ; elle reste la page Besoin d'un projet sans
  texte rédigé. Ce que seul le serveur écrit : `portail.py`.
- **Droits** : le **tech admin est PO de tous les projets** (`User.may_edit`), sans changer de rôle ; une personne a un
  **e-mail** (migration `0007`, saisi sur Droits d'accès ou donné par le SSO à la connexion, `access.remember`) pour le lien
  Teams du Résumé ; `access.pos_of` = les PO d'un projet (les tech admins ne sont pas nommés) ; **prénom et nom**
  du SSO gardés à la connexion (migration `0016`, 28/10/2026) pour `a-livrer.json`.
- **Releases** (`releases.py`, gabarits `release.html` et `releases.html`, migration `0007`) : allumées en production
  (`ENVIRONMENT=PROD`) ou par `HUB_RELEASE=1`, jamais en ligne ; au tech admin. Déposer le zip de `zip-livraison.ps1` (menu
  Tech admin > Release, ou l'onglet Release d'un projet) : le dépôt et la version sont lus dans son `pyproject.toml` (sinon
  dans son nom `<dépôt>-L<n>-...zip`), le dépôt donne le projet, **implémentation ou prototype** (26/10/2026, Bruno : un
  proto « n'est rien de plus qu'un projet de démo qu'on veut pouvoir livrer » ; tout projet à dépôt a son onglet
  Release) ; la version en service de chaque environnement est lue au monitoring, sur `Site.deployed` (l'implémentation,
  sinon le prototype : le proto d'un projet implémenté n'a donc pas de version en service lue). **Demander en dev**, puis
  **en prod** une fois en service en dev ; **jamais pour un environnement qui a déjà cette version** au monitoring.
  **Le job Jenkins de l'intégrateur lit le disque, plus aucune adresse** (26/10/2026, Bruno : les liens `/jenkins/...`
  pointaient sur un dossier qui n'existe pas sur le serveur de la banque ; `RELEASE_TOKEN` retiré) : dans
  `DATA_DIR/releases/` (`/app/data/releases`, le volume), **un sous-dossier au nom du dépôt** (`<dépôt>/<dépôt>-<version>.zip`,
  `tprm-platform/` et `tprm-platform-proto/`, jamais `tprm/` : Bruno, 26/10/2026, une implémentation et son prototype sont
  deux projets techniques à part ; les zips d'avant, `<dépôt>-<version>-<id>.zip` à la racine ou `<projet>/...`, y sont
  rangés au démarrage, `releases.tidy`, qui retire le dossier du projet laissé vide) et
  `a-livrer.json` à côté, réécrit à chaque dépôt, demande ou mise en service (`releases.publish`, fichier temporaire
  renommé) : `{genere_le, a_livrer: [{projet, depot, version, environnement, zip, sha256, taille, demandee_le,
  demandee_par, en_service_le, po}]}`, `zip` = chemin depuis `releases/`, `po` = le PO du projet et ses co-PO
  (`{uid, prenom, nom, email}`, e-mail `""` s'il n'est pas connu ; 28/10/2026, Baptiste Cuchet : « ajouter l'adresse
  email du PO » pour prévenir de la mise à jour, Bruno : « l'uid, le mail, le nom et prenom » ; prénom et nom = ceux
  que le SSO donne à la connexion, colonnes `given_name` / `family_name` de `hub_people`, migration `0016`,
  `access.remember` ; sinon `User.first_last` coupe le nom déclaré au premier espace, un seul mot = le nom), pour
  chaque dépôt et environnement la dernière
  version demandée, **listée jusqu'à ce qu'une autre soit demandée** : le job la compare à la version en service, la même
  = déjà livrée, sinon il livre. **Mise en service** = le monitoring répond la version demandée (`releases.seen`, audit
  « En service en dev/prod » par « Monitoring », colonnes `*_fetched_at`) ; les lignes « Prise par Jenkins » d'avant
  restent à l'audit. Le passage dev → intégration/prod reste à définir avec l'intégrateur. **Forcer et dev validé** (29/10/2026, Bruno) : une version déjà
  livrée en dev (le monitoring la lit, ou vue en service et le dev ne répond plus) a le bouton **Forcer la relivraison**,
  après une fenêtre `data-confirm` (« déjà livrée en dev ») ; `a-livrer.json` porte `forcee: true` (audit `dev-forcee`)
  et la demande n'est en service qu'une fois l'application redémarrée après elle (`started_at` de sa fiche,
  `started_of` de `app.py` ; sans fiche, la version seule). **Demander en prod** dès que la release a été demandée en dev
  (plus besoin que le monitoring l'ait vue en service), après une fenêtre « Le dev de la version ... est-il validé ? » :
  `dev_valide: true` (audit `prod-validee`), refus sans. EX-109, EX-110. **Ce que le job écrit en retour** (29/10/2026,
  Marc Poisson du CTO Office : son job ajoute `livree_le` et `livree_par` « Jenkins » à la ligne qu'il a livrée) :
  `releases.harvest` relit le fichier avant chaque réécriture (`publish`) et à l'affichage des écrans Release, note la
  livraison à l'audit (`dev-livree` / `prod-livree`, à l'heure du job) si la ligne porte le `demandee_le` de la dernière
  demande, et la ligne **sort du fichier** : `a-livrer.json` ne contient que ce qui reste à livrer (Bruno, même jour ;
  `releases.waiting` : ni livrée par le job ni vue en service) ; une relivraison forcée y revient avec `forcee: true`.
  Une demande forcée livrée par le job est en service sans attendre le redémarrage. Un fichier que le job a réécrit
  par-dessus une demande plus récente est refait. EX-111. **Les livraisons passées** (« on historise les livraisons
  déjà passées », « dans IA Hub on doit bien garder toutes les demandes et livraisons ») : `historique.json` à côté
  (`releases.history`, refait depuis l'audit à chaque réécriture, rien ne se perd s'il est effacé), une ligne par
  demande sortie de `a-livrer.json`, relivraisons comprises, la plus récente d'abord, `statut` livree / en_service /
  remplacee ; le même tableau « Livraisons passées » sur l'onglet Release ; l'audit garde tout, jamais effacé. EX-112. **L'état d'une
  release** (même jour, Bruno : la précédente disait « Delivered on » à l'heure où le hub l'avait vue, la courante
  aucune date) : « En service depuis le ... » (l'heure écrite par le job, sinon celle où le hub l'a vue), « Remplacée par 0.x » : la première version demandée après elle et arrivée là, lue dans l'audit, qu'une livraison
  suivante ne réécrit pas (03/11/2026, Bruno : la 215 reste remplacée par la 217 une fois la 220 livrée ; une demande en
  échec ou pas livrée ne remplace rien ; `releases.replaced_by`). EX-114. **Un proto a le même statut** (même jour, Bruno :
  « c'est des applications en tant que telles » ; ils restaient « Livrée », faute de version lisible) : chaque proto sert
  `/health/info` (la forme de bnp-shared, sans bnp-shared), et les écrans Release lisent le proto à son lien Proto, son
  « dev » (`flotte.of_prototypes`, `of_depots` de `app.py`), à son lien Dev pour un proto seul qui en a un. Une demande en
  prod d'un proto derrière une implémentation n'a aucun lien à lire. La page Monitoring ne les liste toujours pas. EX-140. **Lu toutes les 30 secondes
  et vidé** (30/10/2026, Bruno : « il faudrait lire rapidement que c'est livré, et que le fichier à livrer soit
  vide pour que le job n'ait rien à faire ») : l'appli lancée relit `a-livrer.json` toutes les `SWEEP_SECONDS`
  (`sweep` de `app.py`, tâche du `lifespan`, releases allumées seulement), sans attendre une page ; une ligne livrée
  en sort, `historique.json` suit, le fichier est `a_livrer: []` quand rien ne reste. Sous l'état de chaque release,
  « Livrée le ... par Jenkins » (`delivered_line`) ; l'état dit alors « En service » ou « Livrée ». EX-115. **Intervention notée à la main**
  (30/10/2026, même incident : la demande de la 257 restait « Demandée », `a-livrer.json` retouché à la main, rien dans
  l'historique) : « Noter une intervention » sous l'état d'une demande (onglet Release), « Livrée à la main » ou
  « Échec », quand (à la minute, ni avant la demande ni dans le futur) et ce qui s'est passé (`releases.intervene`,
  audit `<env>-manuelle` / `<env>-echec` à l'heure donnée) ; la demande sort de `a-livrer.json` (`waiting`) ;
  `historique.json` : `statut` `echec`, `a_la_main`, `note`, `echec_le`, `echec_par`. **Retour en arrière signalé** : la
  fenêtre de la demande dit les migrations de la version en service que la version demandée ne connaît pas (lues dans
  les deux zips, `schema.of_zip`, `releases.unknown_to`), l'audit garde « Retour en arrière : base en ... ». EX-123,
  EX-124. **Plusieurs zips d'un coup** (03/11/2026, Bruno : « dropper plusieurs zip et que ça me demande si je veux les ask for dev direct plutôt que de passer par chaque projet ») : la zone de la page Release du menu est `multiple` (l'onglet d'un projet reste à un zip) ; `POST /releases/deposer` garde ou refuse chaque zip à part (un `commit` par zip), revient sur `/admin/releases?depose=<id>&refus=<nom : motif>&variables=<id>`, où la fenêtre `zips_deposes.html` s'ouvre : les refus, puis les releases cochées, à demander par `POST /releases/demander-dev` (`releases.ask` pour chacune, audit et `a-livrer.json` comme depuis un projet ; « Ne pas demander » les laisse déposées). Sans case, avec sa raison (`releases.not_for_dev`) : zip purgé par le dépôt même (quatre versions d'un dépôt), déjà demandée, déjà livrée en dev (la relivraison forcée reste sur l'onglet du projet), ancienne version d'un dépôt déposé avec une plus récente (`a-livrer.json` en tient une par dépôt et environnement). Un retour en arrière de la base (EX-124) est dit, sa case décochée. Les fenêtres des variables (EX-106) s'ouvrent après celle-ci dans la page, donc par-dessus : lues d'abord, chacune rouvrable depuis sa ligne. EX-138. Dates et audit **à la minute**
  (`portail.moment`, l'exception à la règle du jour près). Déposer : le bouton `.file-pick` du kit (choisir le zip
  l'envoie) ou le zip glissé sur la zone (`data-depot-zip` de `hub.js`), `accept=".zip"` seul (un type MIME ralentit
  l'explorateur de Windows) ; gabarit commun `depot_zip.html`. La page Release du menu dit, par release, où elle en est en
  dev et en prod (les dernières de chaque dépôt, toutes ensemble de la plus récente à la plus ancienne), et la version en
  service de chaque environnement de chaque projet (`flotte.of_projects`, lus ensemble). L'onglet Release d'un projet :
  l'**implémentation, puis le prototype**, chacun ses releases de la plus récente à la plus ancienne (EX-102). Audit
  `hub_release_events` (qui, quand, quoi), jamais effacé ; **trois zips gardés par dépôt** (`releases.purge`,
  `of_depot`), les autres purgés : la release reste à l'écran, « Zip purgé », plus demandable. Une exigence livrée par une livraison `n` passe **en production** quand une release `0.n.0` ou suivante y
  est en service (`livraison` de chaque exigence dans `exigences.json`, `livraisons_des_exigences` de build.py).
- **Page Release du menu redessinée (30/11/2026**, Bruno : « vraiment horrible », une demande en prod mettait à jour une
  vieille ligne, ça débordait) : **une ligne par dépôt**, antéchronologique (la dernière activité, dépôt, demande ou
  livraison, en tête) : dernier zip, puis Dev et Prod = la release demandée en dernier dans cet environnement (version,
  état court en badge, le moment dessous) ; l'historique reste sur l'onglet Release du projet. Zone de dépôt au-dessus,
  pleine largeur. **Sautée** (Skipped, `releases.skipped`) : demandée, jamais livrée, et une version plus récente du même
  dépôt demandée depuis dans cet environnement (avant, elle restait « Demandée »).
- **Synchro dev / prod et mise à niveau de la prod (02/12/2026**, Bruno : « un badge qui indique si prod et dev sont
  synchronisés, et un bouton pour mettre à niveau prod avec une modale d'avertissement ») : colonne **Synchro** de la page
  Release du menu et en-tête de chaque dépôt de l'onglet Release (`synced` de `app.py`, macro `release_synchro.html`),
  versions lues au monitoring (`running_of(..., placed=True)`) : Dev et prod synchronisés, Prod en retard sur le dev, Dev
  en retard sur la prod, Synchro non lue ; rien sans lien Prod. Prod en retard : **Mettre à niveau la prod** demande la
  prod de la release à la version du dev (route de la demande en prod, `dev_valide`, `retour=menu` pour revenir sur la
  page du menu), après une fenêtre `data-confirm` (de quelle version à quelle version, exigences validées, retour en
  arrière de la base) ; grisé avec « Attend la validation du PO » tant que `modifications.blocking` en nomme, « Mise à
  niveau demandée » tant qu'elle attend, rien si le zip est purgé. EX-198.
- **Exigences v2** (migration `0008`, `modifications.py`, gabarit `exigence.html`, `hub.js`) :
  - saisie, **des listes seulement** (un nouveau persona se décide en atelier) : **un persona ou plusieurs** (cases),
    l'**écran** (l'ancienne « fonction » ; liste des écrans des personas cochés), les **sous-écrans** (l'ancien « écran » ;
    cases, ceux de l'écran choisi), « je veux » obligatoire, « pour » facultatif, le
    **résultat attendu** (cas de test) ; plus de rôle à saisir (il reprend le persona ; celui d'une exigence relevée reste).
    À côté, les exigences du même persona et du même écran. Avec l'IA allumée, **Proposer** fait d'abord vérifier
    (doublon, opposition, **liées** à compléter, questions, proposition avec résultat attendu), « Enregistrer sans
    vérifier » reste ;
  - **traduite à l'enregistrement** (`llm.translate`) : les libellés pris dans les listes (persona, écran, sous-écran) sont
    dits par la liste de l'autre langue, le reste par le modèle ; l'autre langue montre la traduction, « Traduite de
    l'anglais le ... » / « Translated from French on ... », ou « Pas encore traduite » sans modèle ;
    `ia-project-hub translate-requirements` rattrape (langue devinée pour les anciennes) ;
  - **la langue est celle du texte écrit**, pas celle de la page (recette du 21/10/2026 : le portail s'ouvre en anglais,
    un PO y écrit en français) : à l'ajout, `guess_language` lit « je veux », « pour » et le résultat attendu (la page
    départage) ; les libellés pris dans les listes sont alors dits par la liste de cette langue (`written_in` de `app.py`) ;
  - **historique** (`hub_requirement_history`) : chaque version (ajoutée, modifiée, annulée, rétablie, validée), qui
    (le nom du SSO) et quand ; les modifications d'avant sont devenues la première version ;
  - **validation en masse par le PO** (cases des exigences à valider, « Valider la sélection », `POST
    /exigences/<projet>/valider`) ; l'export porte une partie « Validées » ;
  - la liste est la **grille du kit** (`data-datagrid="full -move -pin -columns -density"`) : tri, filtre « contient »,
    filtre d'état, regroupement par persona (d'emblée, une fois par onglet), écran, type ou état, tout déplier / replier ;
    colonne **Type** fonctionnelle / technique (`exigences.type_de`, d'après le persona). Le bouton Ajouter est au-dessus,
    hors de la grille. Un lien `#EX-nnn` efface les filtres et déplie son groupe. Qui l'a validée, annulée (et pourquoi)
    ou passée en production se lit dans la ligne (`SUIVIS`), pas seulement dans l'infobulle du badge ; le filtre d'état
    n'écrit aucune option : le kit les lit dans la colonne. Limite : les menus de la grille du kit
    sont en anglais seulement.
- **Les écarts de l'atelier, relevés en relisant son transcript** (21/10/2026, Bruno : « corrige les écarts 1 à 11 ») :
  - **À revoir** (migration `0009`, `modifications.review`) : le PO renvoie une exigence livrée en dev avec sa raison
    (« retour à l'envoyeur, ta spec est à revoir »), depuis l'onglet Exigences ou Livraisons (même formulaire,
    `validation_form` : « Valider la sélection » ou « Renvoyer à revoir ») ; réécrite ou validée, elle ne l'est plus ;
    l'export a une partie « À revoir » ; dans `docs/exigences.md`, un Suivi `à revoir ...` se relit ainsi ;
  - **la production attend le PO** : une exigence fonctionnelle ne passe « en production » que validée, une technique
    sur ses tests (`exigences.type_exigence`) ; `modifications.blocking` nomme les fonctionnelles livrées non validées
    et `releases.ask` refuse alors la demande en prod (le bouton dit « Attend la validation du PO ») ;
  - **Livraisons par environnement** : filtre Prototype / Développement / Production en HTML et CSS (`.env-filtre`) ; le
    serveur remplit les exigences de chaque livraison avec leur état et les cases du PO (`<!--hub:livrees:clé:EX-..-->`,
    `<!--hub:valider-livraisons:clé-->`), et la partie Production (`<!--hub:livraisons-prod:clé-->` : chaque release
    prise pour la prod, « Quoi de neuf », les exigences livrées depuis la précédente) ;
  - **Résumé** : ligne Connecteurs (`<!--hub:nb-connecteurs:clé-->`, comptés au monitoring, lien vers l'Architecture) ;
    colonne « Depuis le premier prototype » des builds (la prod par le serveur : `<!--hub:prod:clé:AAAA-MM-JJ-->`) ;
  - **historique** : chaque version du texte dit où elle est (en production, en dev, pas encore livrée), d'après les
    livraisons qui ont apporté l'exigence (`livraisons` de `exigences.json` : `[numéro, jour]`) ;
  - un libellé de persona peut porter des virgules : `modifications.split_labels` le prend entier ;
  - **saisie, relue phrase par phrase le 22/10/2026** (trois manques de la première passe) : « Proposer » **enregistre
    d'emblée** quand l'IA n'a rien à redire (ni doublon, ni opposition, ni liée, ni question ; retour sur la liste avec
    `?etat=verifiee`) ; les **liées** se confirment par des cases (`lier`, cochées d'office) et partent avec la nouvelle
    (« Enregistrer la nouvelle », ou « Garder la nouvelle » s'il y a aussi doublon ou opposition) : colonne `links`
    (migration `0010`), « Liée à EX-001 » sous l'exigence et dans l'export ; les **voisines** se filtrent aussi par les
    sous-écrans cochés (`data-sous` ; celles de tout l'écran, sans sous-écran, « toutes » ou une adresse, restent).
    Le suivi de chaque demande de l'atelier : `suivi-atelier-21-10-2026.md` (heure du transcript, statut, où).
  - **troisième relecture et recette, nuit du 22/10/2026** (Bruno : « relis bien le transcript, cette livraison est
    très importante ») : une exigence **saisie sur le portail est fonctionnelle** quel que soit son persona (00:40:35 ;
    `type` posé par `modifications.merged`) ; **Mes exigences à valider** (`GET /exigences/a-valider`, gabarit
    `a_valider.html`, entrée du menu du compte pour qui est PO d'un projet, 403 sinon) : les fonctionnelles à valider ou
    à revoir de tous ses projets, validées ou renvoyées de là (`retour=mes`) ; **le cas de test de l'IA** : laissé vide,
    le résultat attendu proposé (`Verdict.expected`, toujours lu) part avec l'exigence (`?etat=verifiee-attendu`) ou
    entre dans le formulaire ; un lien **Modifier EX-nnn** (nouvel onglet) sur chaque doublon et opposée ; tuile **Dont
    métier** du Résumé ; les **builds d'un prototype d'une seule page** (`PROTOTYPES_BUILDS` de la relève, dates git
    de la page du kit : GovCo) ; le **rôle de la phrase** d'une exigence saisie = le rôle le plus dit par les exigences
    de chaque persona coché, joints par « ou » / « or » (`modifications.roles_of`, `OR` ; jamais « En tant que tous
    les utilisateurs »), traduit par la liste ; la **courbe** du Résumé redescend le jour d'une annulation (elle finit
    sur la tuile) ; « **1er** octobre » (`date_lisible`, `portail.day`). Un test des releases échouait une fois sur
    deux (date des fichiers du zip d'essai) : zip à date fixe.
  - **captures avant / après** des exigences livrées (voir plus bas).
  Rapport de conformité et notifications Teams attendent leurs règles et leur canal.
- **Captures avant / après** (21/10/2026, « maintenant qu'on passe par zip, on peut le remettre ») : seuls les écrans
  que la liste d'exigences désigne par une adresse (colonne Écran : « /admin », pas d'adresse à paramètre). Étape 1 de
  `livrer-tout.sh` : `caravelio/tools/captures-livrees.py --adresses <dépôt>` les liste, `bnp_ui.responsive
  --capture-paths` les photographie (WebP 720 x 450, un écran qui ne s'ouvre pas est sauté sans bloquer) ; étape 2 :
  `captures-livrees.py <dépôt> <n> ...` range dans `kit-apps/<appli>/livraisons/<n>/captures/` les paires des exigences
  que la livraison apporte (l'« avant » = la réserve du poste, `~/DevIA/captures/<appli>/`, mise à jour ensuite), avec
  `captures.json`. La relève (`_captures` de `tools/mesurer.py`) les copie dans `contenu/captures/<dépôt>/<n>/`, **jamais
  retirées** (livrer-tout ne garde que le dernier dossier), et note `captures` sur la livraison ; `build.py`
  (`poser_captures`, `captures_livrees`) les pose dans `site/captures/` et les montre repliées sous les exigences
  livrées, hors du bloc `<!--hub:livrees-->` que l'application redessine. GovCo et le hub n'ont pas d'adresse dans
  leur Écran : pas de capture tant que leur liste n'en donne pas (HC Monitoring non plus ; GovCo nomme ses écrans,
  « Mes KPI », jamais `/my-kpis` : sa réserve `~/DevIA/captures/govco/` est vide). Tests `tests/test_captures.py`.
  **Aussi là où le PO valide** (26/10/2026, Damien : « une image des écrans avant / après pour validation », qu'il ne
  trouvait pas) : chaque exigence porte `captures` dans `exigences.json` (`captures_des_exigences` de build.py : la
  dernière livraison qui a photographié ses écrans, avec son numéro) ; `exigences.avant_apres` (dessin commun
  à l'onglet Exigences et à Mes exigences à valider, préfixe des images `../captures/` ou
  `<base>/captures/`) le montre replié sous l'exigence ; sur un écran étroit l'avant et l'après s'empilent. EX-101.
  **Plus dans l'onglet Livraisons** (Bruno, même jour : « sur les exigences et pas dans deliveries ») : la liste des
  exigences livrées y reste, leurs images sont sous chaque exigence.
- **Ce que dit le monitoring** (recette du 21/10/2026) : `read_remote` de bnp-shared dit en anglais, avec sa cause
  technique, pourquoi une application n'a pas répondu ; `flotte.said` le dit en mots dans la langue de la page
  (injoignable, pas de monitoring, jeton différent...), la cause restant en infobulle ; `flotte.state` dit l'état (OK,
  Attention, Erreur). Monitoring, Architecture (« Lu en Dev »), usage de la production et Versions en service. Le bloc
  Utilisateurs de l'Architecture : les personas des exigences du projet.
- **Exigences du hub et de Power BI** : `docs/exigences.md` du hub (85 le 22/10/2026) et
  `../../Perso/caravelio/kit-powerbi/docs/exigences.md` ; la relève les lit **dans le dernier commit** : non commitées, elles ne
  s'affichent pas.
- Pas faits : rapport de conformité (les règles de l'analyseur de code et leurs niveaux manquent), notifications Teams
  (le canal de la banque manque).

## La fiche d'une exigence et la validation par le PO (30/10/2026)

Bruno : « Validate the Selection » ne disait pas ce qui était sélectionné, le renvoi en masse n'avait pas de sens, une
exigence s'ouvrait directement en formulaire. Depuis :

- **Sélection** : la barre `form[data-selection]` (`validation_form` de `app.py`) est `hidden` tant qu'aucune case n'est
  cochée ; `hub.js` (`selection`) la montre, flottante en bas de l'écran, avec le compte (`data-un` / `data-plusieurs`,
  leur `%d`, dans la langue de la page) et les numéros. « Valider la sélection » ouvre une fenêtre du kit : qui signe
  (sign-off, à la minute) et une justification facultative pour toutes. **Plus de renvoi en masse** : `POST
  /exigences/<projet>/valider` ne fait que valider (une `decision=revoir` d'une ancienne page valide).
- **Fiche** (`GET /exigences/<projet>/<EX>`, gabarits `exigence_vue.html` + `exigence_fiche.html`, `card_of`) : en
  lecture, pour tous (bouton « Ouvrir » sur chaque ligne de la grille, lecteurs compris). Son PO : **Modifier** (le
  formulaire, `/modifier` ; enregistrer revient sur la fiche), **Supprimer** (fenêtre avec la raison ; une exigence
  ajoutée ici : fenêtre de confirmation du kit, sans raison), **Renvoyer à revoir** (fenêtre, sa raison, une à la fois,
  `POST .../revoir`), **Valider** (fenêtre : sign-off, justification obligatoire, capture d'écran facultative, `POST
  .../valider`), **Rétablir**. **Voir la fonctionnalité** : le lien Dev du projet (`Site.deployed`), sinon Proto, à
  l'adresse que nomme la colonne Écran (« /admin ») ; en ligne, la démo.
- **Justificatif** : image reconnue à ses premiers octets (PNG, JPEG, WebP, GIF), 5 Mo au plus, rangée dans
  `DATA_DIR/justificatifs/<projet>/<EX>-<horodatage>.<ext>`, servie à `.../justificatif` à qui lit le projet. Colonnes
  `validation_note` et `validation_capture` de `hub_requirement_changes` (migration `0017`) ; la justification va aussi
  dans l'historique (raison de la version « Validée »). Ni l'une ni l'autre ne passe par la synchronisation (l'empreinte
  des lignes déjà importées ne change pas) ; la justification la suit par l'historique.
- **Depuis les livraisons et Mes exigences à valider** : le numéro porte `data-fiche` ; `hub.js` ouvre la fiche figée
  (`GET .../fiche`, gabarit `exigence_fenetre.html`, un fragment) dans une fenêtre du kit, avec qui l'a validée, quand et
  pourquoi ; sans réponse, le lien mène à la liste.
- Exigences EX-116 à EX-121 ; EX-070 (écran : fiche) et EX-072 (valider seulement) retouchées. Tests
  `tests/test_fiche_exigence.py`.

## La grille des exigences : jauges, coche, recherche (02/11/2026)

Bruno : la coche « ne se comprend pas bien », la jauge Validées comptait les exigences pas encore faites, et chercher
« damien » répondait mais pas son nom de famille.

- **Deux jauges** (`exigences.jauges`, arrondies vers le bas) : **Implémentation** = couvertes par un test / total sans
  les annulées (la ligne Avancement et le badge de la fiche restent ce chiffre) ; **Validation de la version** = validées
  (en production comprises) / implémentées. EX-010.
- **Coche** : `portail.tick`, une case nommée « Valider » avec son infobulle, dans la grille, les livraisons et Mes
  exigences à valider. EX-128.
- **Recherche libre** : le kit lit le `data-sort` de chaque cellule, donc la phrase seule de la colonne Exigence ;
  `exigences.recherche` pose dans `data-search` de la ligne la note, le résultat attendu, le suivi et chaque personne de
  l'historique. Le « 5 test(s) la prouvent » n'y est pas : chercher « test » ramènerait tout. EX-126.
- **Colonnes Ajoutée par et Ajoutée le**, en fin de grille pour garder les numéros de colonnes : `createur` de
  `exigences.json` (`createur_de`, d'après la colonne Origine) ou le premier auteur de l'historique pour une exigence du
  portail ; filtre « Tous les créateurs » ; bouton **Les plus récentes d'abord** (`data-recentes` de `hub.js`, retire le
  regroupement, puis clique le titre : le tri du kit n'a pas d'autre entrée). EX-127.
- **Exigence ajoutée sur le portail puis reportée dans le dépôt sous le même numéro** : deux lignes, et la validation
  répondait « n'est pas à valider » (la copie du portail, À faire, passait devant). Une seule ligne désormais, celle du
  relevé, sa validation et son historique gardés (`modifications._added_here`) ; un texte différent le dit (« voir
  l'historique »), modifiée ou supprimée elle se traite comme une exigence du dépôt. EX-129.

## Le mini-éditeur des exigences (03/11/2026)

Bruno : « un mini text editor pour pouvoir formater et surtout que le formatage soit bien gardé à l'affichage ». « Je veux »,
« pour » et le résultat attendu : barre Gras, Italique, Liste à puces, Liste numérotée, sans librairie (`editeurs` de `hub.js`,
`contenteditable`). Aucun HTML n'est stocké : **Markdown léger** (`**gras**`, `*italique*`, lignes, `- ` et `1. `), que l'IA,
la traduction (`TRANSLATE_SYSTEM`) et l'export lisent tel quel.

- **Le textarea reste ce qui part** (sans script, il est seul) ; `hub.js` ne le récrit qu'à la première frappe : un champ non
  touché reste à la lettre près celui du dépôt. `modifications.cleaned` garde les lignes de ces trois champs (`TEXTS`).
- **Rendu** : `exigences.mise_en_forme`, échappe d'abord (sans marque = `e()`), filtre `mise_en_forme` des gabarits ; grille,
  fiche, historique, livraisons, Mes exigences à valider, synchronisation. `exigences.texte_seul` (une ligne, sans marques) :
  tri, recherche, infobulles, voisines de la saisie et cartes de vérification par l'IA.
- **Dans `docs/exigences.md`** une ligne de tableau reste une ligne : un saut s'y écrit `<br>` (`_one_line` à l'export, relu
  par `exigences._lignes`). Les `*Required*` déjà écrits dans les listes s'affichent donc en italique ; `Def_*`,
  `assets/*.css` et `5 * 3` restent tels quels. Une différence de forme seule ne fait pas un texte à arbitrer (`_spaces`).
- Coller depuis Word, Teams ou une page garde gras, italique, listes et lignes (`collePropre`) ; ni style ni lien. EX-139.

## Synchronisation des exigences entre deux hubs (26/10/2026)

Bruno : « mon chef a saisi des requirements sur IA Hub de dev pour GovCo, j'ai besoin de les migrer sur l'instance de
prod, de manière sécurisée ». Menu **Tech admin > Synchronisation** (`/admin/synchro`, `synchro.py`, gabarit
`synchro.html`, migration `0012`), au tech admin seul, jamais en ligne. **Les deux serveurs ne se parlent pas** : un
fichier passe de l'un à l'autre dans les mains du tech admin.

- **Exporter** (`POST /admin/synchro/exporter`) : les lignes de `hub_requirement_changes` des projets cochés et leur
  historique, dans un JSON **signé HMAC-SHA256 par `HUB_SYNC_KEY`**, la même clé sur les deux serveurs (32 caractères au
  moins, `ia-project-hub new-secret`) ; sans clé, ni export ni import.
- **Aperçu** (`POST /admin/synchro/apercu`, rien n'est écrit) : refus d'un fichier dont la signature ne répond pas,
  venu de ce serveur (`ENVIRONMENT` + `APP_BASE_URL`), exporté depuis plus de `MAX_DAYS` (7 jours) ou mal formé. Puis
  chaque ligne : Nouvelle (garde son numéro s'il est libre ici, sinon le suivant, ses liens suivent), Modification
  (d'une exigence relevée), Mise à jour (déjà importée et pas retouchée ici), **Conflit** (retouchée ici aussi : jamais
  cochée d'office ; cochée, le fichier gagne), Déjà à jour, Inconnue ici.
- **Importer** (`POST /admin/synchro/importer`) : le fichier, porté par l'aperçu, est revérifié ; chaque ligne cochée
  est écrite telle qu'au départ (qui, quand), son historique recopié sans doublon, puis une version « Importée » signée
  du tech admin. `origin` (« DEV https://...#EX-091 ») et `synced_hash` (empreinte du contenu) sur la ligne : un second
  import ne double rien. **Un import ne supprime jamais** (une exigence supprimée là-bas reste ici).
- Journal `hub_requirement_syncs` (sens, qui, quand, source, SHA-256 du fichier, détail), à la minute comme les releases.
- Tests `tests/test_synchro.py` (deux hubs, deux bases). Exigences EX-091 et EX-092.

## Deux séries de numéros : EX et EXPO (03/11/2026)

Bruno : « comment tu gères les exigences si tu en recrées ici sur mon Mac et que mon boss a déjà pris ce numéro en dev ? »
(deux séries prises au plus grand + 1 : même numéro, et le texte saisi disparaissait de la grille). Depuis :

- **`EX-nnn`** : écrite dans un dépôt. **`EXPO-nnn`** : saisie sur un hub par un PO, compteur à part par projet
  (`modifications.next_number`), **gardée à vie**, même reportée dans `docs/exigences.md` et marquée par les tests. Une
  `EX` modifiée ou annulée par un PO garde son numéro (badge Modifiée, `modifiee_ici` ; badge Annulée) : c'est un état, et
  le numéro est dans les tests, les liens, l'historique, les captures.
- **Le stock** (`synchro.retype_once`, appelé par `init-db`, une seule fois, clé `exigences_expo` de `hub_settings`, ligne
  « Renommage » au journal) : saisie absente de la liste = `EXPO` aux mêmes chiffres (EX-270 devient EXPO-270, le même
  résultat sur les deux hubs), avec historique, liens et origine (sans l'origine réécrite, un import la doublerait). Présente
  dans la liste = reste `EX`, avec ses tests et sa validation.
- **Texte différent sous le même numéro = toujours la même exigence reformulée** (Bruno, 12/11/2026 : « que tout se fasse
  bien tout seul ») : elle garde l'état de la liste et ses tests, le texte tapé reste dans son historique (note « Saisie
  sur le portail avec un autre texte ») et dans `export.md`. La section **À arbitrer**, `to_settle`, `settle` et la route
  `/admin/synchro/arbitrer` sont retirées ; `arbitrated_by` / `arbitrated_at` (migration `0019`) restent lus. EX-134.
- **Rattachement** (`modifications.rejoin`, migration `0020`, `RequirementChange.rejoined_to`) : « Autre exigence » avait
  fait des EXPO à faire de dix exigences GovCo implémentées (EX-258 à EX-267, hub de dev de la banque). À **chaque**
  démarrage (`jobs._retype` -> `synchro.rejoin`, ligne « Rattachement » au journal s'il y en a), une EXPO dont l'EX porte
  la version `arbitree` « Autre exigence : devenue EXPO-n » revient à cette EX tant que la liste la tient : texte, langue,
  traduction, historique (plus une version `rattachee`), liens des autres lignes. La ligne EXPO reste comme **marque**
  (`added` faux, `rejoined_to`, hors de la grille et d'`export.md`) : elle part dans l'export (`EXTRA`, hors empreinte),
  l'aperçu de l'autre hub la dit « Rattachement » (cochée), l'import refait le rattachement (`told`) ou pose la marque ;
  une ligne du fichier sous une EXPO marquée ici ou dans le fichier est « Déjà à jour ». Une EXPO saisie pour elle-même
  n'est jamais touchée. EX-142.
- **Hors production, la saisie avertit** (`exigence.html`, `hors_prod` = `ENVIRONMENT` en capitales) : seul le hub de
  production fait foi (Bruno, 12/11/2026). EX-143.
- **Import** (fichier en version 2, une version 1 est refusée : même version du hub des deux côtés) : ce que la liste d'ici
  tient va à son numéro (avant : une saisie reportée puis validée revenait « à faire » sous un autre numéro, sa validation
  perdue) ; la justification et la capture de chaque validation suivent (`EXTRA`, hors de l'empreinte ; `MAX_BYTES` 50 Mo).
- `export.md` : partie « Saisies sur le portail avec un autre texte que la liste », le texte tel que tapé.
- Format lu : `tools/mesurer.py` (`NUMERO_EXIGENCE`), `hub.js`, `caravelio/tools/exigences-livrees.py` et
  `captures-livrees.py`. **`tests/test_exigences.py` de chaque dépôt ne lit que `EX-\d{3}`** (une ligne EXPO y passe
  inaperçue) : à adapter dans un dépôt avant d'y reporter sa première EXPO.
- Limite : le texte modifié en base passe devant celui du dépôt ; une `EX` que je réécris après une modification du PO reste
  masquée, sans alerte. Retour à une version d'avant : les `EXPO` s'affichent, l'ancienne synchro les refuse.
- Passage dev vers prod : même version sur les deux, arbitrer, exporter du dev, relire l'aperçu en prod, importer, comparer
  la liste des validées. Ensuite la prod fait foi. Exigences EX-132 à EX-137, EX-142, EX-143 ; tests dans `tests/test_synchro.py`.

## Ateliers et Planning (26/10/2026)

Bruno : « dans le bloc spec un module de suivi des workshops avec l'ensemble des transcripts des sessions » et « dans une
vue tech admin une vue planning des projets avec les dates, l'état, les dernières livraisons sur GitHub pour transfert
côté BNP et des statuts que je pourrais mettre à jour ; j'ai beaucoup de sujets en parallèle ». Ses choix du même jour :
transcripts **dans leur langue d'origine** (exception à « tout dans les deux langues » : un enregistrement se lit tel
quel), **jamais en ligne** ; tous les statuts proposés (état et prochaine étape, échéance et prochain atelier, transfert
à la banque, journal de notes).

- **Relève** : `_transcripts()` de `tools/mesurer.py` lit `docs/transcripts/*.txt|*.md` de chaque dépôt (répliques
  `00:01:06 Speaker 1` puis leur texte ; `wsNN-AAAA-MM-JJ-...` donne le numéro et la date), les copie dans
  `contenu/transcripts/<dépôt>/` (par `sans_mac()`) et note fichier, titre (`# ` d'un .md), date, atelier, durée
  (dernière réplique), répliques, intervenants. `_specs()` garde aussi le `workshop:` de l'en-tête d'un compte rendu.
  `a_pousser` : les commits pas encore sur GitHub (`@{u}..HEAD`). Un transcript va au projet de son dépôt, sauf
  `TRANSCRIPTS_RANGES` de `contenu/projets.py` (Invoice Analyzer : TPRM ; workshop de l'équipe IA : le socle).
- **Onglet Ateliers** (`-ateliers`, menu Spécifications, après Besoin ; `onglet_ateliers()` de `build.py`) : tuiles
  (ateliers, transcripts, temps enregistré, dernier atelier), puis une carte par atelier, du plus récent au plus ancien :
  compte rendu (série `workshops` des specs) et transcript rapprochés par leur numéro, sinon par leur date ; le compte rendu
  dépliable (traduit par la mémoire comme les specs), le lien vers la page du transcript
  (`<cle>-transcript-<fichier>.html`, `lang` deviné, entre `<!--hub:transcript-->`). Pas d'atelier, pas d'onglet.
  En ligne, l'appli retire les liens (`portail.TRANSCRIPT`) et répond 404 aux pages (`TRANSCRIPT_PAGE`).
- **Planning** (Tech admin > Planning, `/admin/planning`, tech admin seul, jamais en ligne ; `planning.py`, gabarits
  `planning.html` et `planning_projet.html`, migration `0013`) : `build.py` écrit `planning.json` (dans chaque langue,
  jamais servi : début, ateliers, livraisons de chaque dépôt avec jour, type et titre, commits à pousser). L'écran : tuiles
  (projets, livraisons à transférer, échéances sous 14 jours, bloqués ou en attente), une piste par projet sur un même axe
  (barre du début à aujourd'hui à la couleur de l'état, ateliers, livraisons groupées par jour, échéance en losange,
  prochain atelier, aujourd'hui), puis le tableau du suivi. Par projet (`/admin/planning/<projet>`) : état
  (`planning.STATES`), prochaine étape, échéance, prochain atelier (`hub_project_follow`) ; transfert à la banque par
  dépôt (`hub_bank_transfers` : la livraison la plus haute notée ; jamais noté = rien à transférer, pas tout le passé) ;
  journal (`hub_project_notes` : notes et changements, qui et quand, à la minute). Rien ne s'efface.
- Exigences EX-094 à EX-098 ; tests `tests/test_ateliers.py` (générateur) et `tests/test_planning.py` (appli).

## Les rôles du portail (20/10/2026)

Demande de Bruno : « un menu pour le tech admin, comme d'hab, avec la possibilité de voir les autres rôles via un switch
quand il est en SSO, pour gérer les droits d'accès ; deux rôles : reader, aucune modif possible, lecture seule, et
ensuite PO qui peut gérer les exigences ». Ses choix du même jour : un PO modifie les exigences **de ses projets**
seulement ; une personne reconnue par le SSO et non déclarée est **lectrice** ; le tech admin qui change de rôle **agit**
avec ce rôle (en PO, de tous les projets, signé de son nom) ; seuls les tech admins règlent les liens (crayon du Résumé
depuis le 21/10/2026). Depuis l'atelier du 21/10/2026, le tech admin est aussi PO de tous les projets sans changer de rôle.

**Tech admin par `TECH_ADMINS` seul (30/11/2026**, Bruno : « tech admin ne peut se donner que via la variable
d'environnement et pas dans l'UI », puis « le droit ne doit plus exister aussi en base ») : seul le réglage du serveur
fait un tech admin (`with_rights`). L'écran Droits d'accès ne propose que PO et Lecteur (`access.DECLARED`), `declare`
refuse `tech_admin` (« Le rôle tech admin ne se donne que par le réglage TECH_ADMINS du serveur. », anglais dans
`EN_TEXTES`) ; une ligne de `hub_people` encore `tech_admin` (ou `admin`) est lue lectrice (PO si elle a des projets),
et **convertie à chaque `init-db`** (`access.demote_tech_admins`, `jobs._demote`, rien n'a lieu une fois fait) :
personne de supprimé, chaque conversion au journal technique (« origin: TECH_ADMINS ») et dans `hub_settings` (clé
`tech_admins_base`, `changed_by` TECH_ADMINS). Aucune migration (elles n'ajoutent que). `seed-demo` ne déclare plus de
tech admin. View as : les UID de `TECH_ADMINS` dans la liste, ouverture sur le premier d'entre eux (ordre du réglage),
sinon « Utilisateur », lecteur. `check` : ligne **`TECH_ADMINS`** (même nom dans toutes les applis), détail les UID
séparés par « , » ou `none` ; OK remplie, avertissement vide hors production, échec vide en production. EX-171. Les tests
prennent leur tech admin par `tech_admins_raw="TECH"` (`tests/tech.py` : `nommer_tech` déclare TECH lecteur au nom de
Morgan Petit pour les écrans). Sur le poste, mettre son UID dans `TECH_ADMINS` du `.env` pour garder le menu Tech admin.

**Tech admin sans rien en base (consigne du 01/12/2026** du responsable du kit, pour toutes les applications : « Tech admin
doit fonctionner uniquement avec la variable d'environnement, rien besoin en base pour ça ») : un UID de `TECH_ADMINS` entre en
tech admin **sans aucune ligne** dans `hub_people` (`access.load_user(..., tech_admins)`, `_tech_admin` : le nom déclaré s'il
y en a un, sinon l'UID ; le rôle écrit en base jamais lu) ; avec le SSO, `with_rights` le reconnaît par son UID **avant toute
recherche en base** (nom et e-mail du SSO) ; sa connexion n'écrit rien (ni `seen_at` sans ligne, ni connexion non reconnue).
`access.people` : les UID de `TECH_ADMINS` en tête, dans l'ordre du réglage, déclarés ou non (View as, Droits d'accès), puis
les personnes par nom. `first_tech_admin` par `load_user`. `demote_tech_admins` et le `check` inchangés ; `nommer_tech` des
tests ne sert plus qu'au nom affiché. Sans migration. EX-194.

- `access.py` : `TECH_ADMIN`, `PO`, `READER` (`ROLE_LABELS` : Tech admin, PO, Lecteur ; Reader en anglais) ; en base
  dans `hub_people` et `hub_po_projects` seulement PO et lecteur (migration 0002, relues ; l'ancien `reader` est relu,
  `admin` et `tech_admin` lus lecteur depuis le 30/11/2026). `User.may_edit(projet)` = PO et projet dans ses projets. `with_rights` : les droits déclarés, puis
  **`TECH_ADMINS`** (réglage du serveur, UID de la banque séparés par des virgules) qui fait tech admin, badge
  « TECH_ADMINS » à l'écran, ni modifiable ni retirable là. `acting` : le tech admin en PO de tous les projets ou en
  lecteur (cookie `ia_project_hub_role`, `POST /role` ; comme GovCo : liste « Agir en tant que » du menu du compte, puis,
  tant qu'il agit avec un autre rôle, le bouton « En tant que PO » de l'en-tête, couleur d'avertissement, `.role-view`
  de `hub.css`, pour revenir ; avec le SSO comme sans). Tout le monde voit tout, l'usage de l'IA compris (30/09/2026, inchangé).
- **Par l'UID** (21/10/2026, Bruno : « on doit bien matcher les gens par UID via le SSO, donc il faut renommer login en
  UID ») : `access.signed_in` prend l'UID que donne le SSO (`identity.uid`), son identifiant PRENOM.NOM seulement s'il
  n'en donne pas ; `with_rights` cherche la personne sous cet UID puis, déclarée avant, sous l'identifiant du SSO ;
  `TECH_ADMINS` accepte l'un ou l'autre. L'écran dit **UID** (la colonne `login` de `hub_people` ne change pas de nom).
- **L'UID seul, toujours** (26/10/2026 : Damien, PO à l'écran, lecteur une fois connecté, déclaré sous autre chose que
  son UID ; Bruno : « ce genre d'erreur ne peut pas arriver », « le matching doit se faire via l'uid systématiquement ») :
  avec le SSO, la personne n'est cherchée que sous l'UID qu'il donne (`access.key_of`), plus sous son identifiant ;
  `TECH_ADMINS` aussi ; sans UID du SSO, personne n'est reconnu (lecteur). L'écran refuse de déclarer une **nouvelle**
  personne sous autre chose qu'un UID (`sso.UID`, `declare(..., uid_only=True)` ; une ligne d'avant se modifie et se
  retire encore). Chaque connexion par le SSO est notée sur la ligne de la personne trouvée (`seen_at`, `seen_as` = UID,
  nom reçu, e-mail ; migration `0014`, `access.remember`), sinon le journal technique l'avertit. Avec le SSO, l'écran
  montre « Pas un UID » et une colonne **Connexion** (la dernière, ce que le SSO a donné en infobulle, ou « Jamais
  connecté »). EX-100. Limite : l'UID est deviné par le socle (`sso._uid`, six derniers caractères du premier champ du
  jeton qui y ressemble, `sub` avant `preferred_username`) : un `sub` opaque qui finit par six chiffres donnerait un faux
  UID ; la colonne Connexion le montre.
  **Connexions non reconnues** (même jour, Damien toujours lecteur « avec son uid bon ») : une connexion du SSO sous un
  UID que personne n'a déclaré est gardée (`hub_unknown_signins`, migration `0015`, `access.note_unknown`) et montrée en
  tête de Droits d'accès avec l'UID vraiment lu, le nom reçu, l'e-mail et la **personne déclarée qui lui ressemble**
  (même e-mail, nom d'utilisateur ou nom, `unknown_sign_ins`) ; « Déclarer » remplit le formulaire sous cet UID ; la
  ligne part quand quelqu'un est déclaré sous cet UID ou s'y connecte reconnu. Un UID saisi perd ses caractères
  invisibles (espaces de toute sorte, largeur nulle : `access.uid_of`). EX-103.
- **Écran Droits d'accès** (redessiné le 21/10/2026, Bruno : « l'écran est un peu moche ») : la liste et le formulaire
  côte à côte (`.grid-2-1` du kit), chaque personne avec son nom, son UID (`.code`), son rôle en `.badge` (tech admin
  info, PO succès, lecteur neutre) et les projets d'un PO en `.chip` ; la personne modifiée surlignée
  (`aria-current`) ; le formulaire en `.form-section` : UID et nom, rôle, puis les projets du PO (montrés seulement
  quand PO est coché, `:has()` de `hub.css`) avec **Tout sélectionner** / **Tout désélectionner** et le compte
  « n / N projets » (`data-cocher`, `data-compte` de `hub.js`).
- **Tech admin** : le menu de l'en-tête (`<!--hub:admin-->`, `admin_entry` de `app.py`) mène à **Droits d'accès**,
  **Monitoring** et **Release** (21/10/2026)
  (`/admin/acces`, gabarit `acces.html`) : la liste des personnes, déclarer, modifier (rôle, nom, e-mail, projets du PO),
  retirer (la personne redevient lectrice ; fenêtre `data-confirm` du kit). Refus (`AdminError`) : identifiant vide,
  rôle tech admin, rôle inconnu, PO sans projet, projet inconnu, tech admin de `TECH_ADMINS`, un tech admin qui se
  retire. Le tech admin règle seul les liens : crayon du Résumé retiré des pages des autres, `POST
  /reglages/<projet>` en 403. Il modifie les exigences de tous les projets (PO de tous depuis le 21/10/2026).
- **PO** : boutons « Modifier » et « Ajouter une exigence » sur les projets dont il est PO, refus 403 ailleurs ;
  **Lecteur** : rien à modifier ; l'export des modifications reste à tous.
- **Sans SSO** (`AUTH_MODE=choose`, poste et serveur de dev) : View as parmi les personnes déclarées et les UID de
  `TECH_ADMINS` (« nom - rôle ») ; le portail s'ouvre sur le **premier UID de `TECH_ADMINS`** ; sans lui, en
  « Utilisateur », lecteur. `seed-demo` (table vide, hors production) : PO-TPRM Camille Durand (TPRM), PO-OPS Julien
  Moreau (GovCo, E2E, Snow Certif), READER Sophie Bernard ; plus de tech admin fictif (TECH Morgan Petit jusqu'au
  30/11/2026). **Avec le SSO** comme sans : les tech admins sont ceux de `TECH_ADMINS`.
- Tests : `tests/test_droits.py`, `tests/test_sso.py`.

## Usage de l'IA par projet (29/09/2026)

Demande de Bruno : ce que chaque projet a coûté en IA et en temps humain (réservé à l'administrateur jusqu'au 30/09/2026, **visible de tous** depuis), pour
les projets du hub. Onglet **Usage IA** de chaque projet (`projets/<projet>-usage.html` : le total, puis une ligne par
livraison avec les journées depuis la précédente, et « Depuis la dernière livraison ») et menu **Usage IA**
(`usage-ia.html` : tous les projets, l'outillage hors projet, le total).

- **Relevé** : `tools/usage_ia.py`, appelé par `mesurer.py` (`JOURNAUX_IA` = `~/.claude/projects`), écrit `USAGE_IA`
  dans `contenu/releve.py` : par dépôt et par jour, les tokens par modèle (entrée, sortie, écriture et lecture du
  cache), le temps machine, le temps de pilotage et les messages de la personne ; le nombre de sessions. Aucun texte de
  conversation n'en sort. Une réponse va au dépôt des fichiers qu'elle touche, sinon au dossier de travail, sinon au
  dépôt précédent ; une réponse qui touche un dépôt non suivi n'est pas comptée. Anciens noms de dépôts :
  `ANCIENS_NOMS`. Sur une autre machine (pas de journaux), le relevé est vide.
- **Outillage** (`OUTILLAGE_IA` de `contenu/projets.py` : hub, kit UI, caravelio...) : le travail fait pour un projet
  compte pour ce projet (le dernier projet de la session, sinon le suivant) ; une session d'outillage seul reste à la
  ligne « Outillage du kit, hors projet ». Pas de détail plus fin (Bruno).
- **Temps** : machine = écarts de moins de 10 minutes entre deux événements ; pilotage = de la fin d'une réponse au
  message suivant, moins de 10 minutes.
- **Ateliers métier** : seulement leur nombre et leur durée approximative (30 min, 1 h, 2 h), liste `ateliers` de
  chaque projet dans `contenu/projets.py` ; un compte rendu d'atelier peut porter `duree:` dans son en-tête.
- **Coût estimé** : `TARIFS_IA` de `contenu/projets.py` (tarif public daté, écriture du cache 2 x l'entrée, lecture
  0,1 x). Jamais facturé : le travail passe par un abonnement.
- **Réservé** : `build.py` encadre l'onglet et l'entrée de menu de `<!--hub:reserve-->...<!--/hub:reserve-->` et liste
  les pages dans `pages-projets.json` (`reservees`). **Visible de tous depuis le 30/09/2026** (Bruno : « on garde le
  coût pour tout le monde ») : les marques restent, l'appli ne les lit plus (`tests/test_droits.py`).

## Kit UI 0.8.0 (10/10/2026)

Bruno : « mets à jour le kit UI avec ce qu'on a fait dans GovCo et applique-le partout ». Kit recopié
(`python -m bnp_ui.sync ../ia-project-hub` depuis `../bnp-ui`), page Design system recopiée par la seule partie
`_design_system()` de `tools/mesurer.py` (pas de relevé complet ce jour-là) puis `build.py` ; ses 65 blocs nouveaux
sont dans les deux mémoires de traduction. `bnp_ui.templates_dir()` est dans les dossiers des gabarits de l'appli
(`{% import "bnp_ui/kit.html" as kit %}` possible ; aucune macro n'y sert encore : les macros du kit écrivent leurs
textes en anglais seulement).

- Confirmation : la suppression d'une exigence ajoutée sur le portail passe par `data-confirm` du kit (bouton
  `.btn-danger`, donc « irréversible »), `data-confirm-title` / `data-confirm-ok` traduits par `EN_TEXTES`. Plus aucun
  `confirm(` dans les gabarits (test). Limite du kit : « Warning: this cannot be undone. », Cancel et Close restent en
  anglais dans la page française.
- États d'une exigence et repères de santé : `.badge .badge-<ton>` du kit (`TONS` de `exigences.py` : à faire neutral,
  à valider warning, validée success, régression danger, annulée neutral + `.etat-annulee` en pointillés). Plus de
  `.etat-*` ni de `.lede` (`.lead` du kit) ni de `.wrap` (`main.page` du kit) dans `hub.css`.
- Phrases d'explication retirées sous les titres (accueil, usage IA, architecture sans texte rédigé) ; le sujet d'un
  projet reste, en `.lead`.
- Gardés : les filtres en boutons radio CSS (`.chrono-filtre`, `.exig-filtre`) — les pages sont statiques, ouvrables
  sans serveur, et la barre `.filters` du kit est lue par un serveur ; la grille du kit marcherait sans serveur
  (`theme.js`) mais ses menus sont en anglais seulement, la chronologie est une liste et non un tableau, et les
  exigences sont rangées par persona avec un lien `#EX-nnn` qui ouvre leur groupe. Gardé aussi : `.tag` (le badge
  cliquable de l'accueil), que la `.pill` du kit ne sait pas dire. Ajout et modification d'une exigence restent des
  écrans à part (pas de fenêtre) : la liste est écrite par `build.py` en HTML statique.

## Zip de livraison (08/10/2026)

- `zip-livraison.ps1`, vérification des dépôts : **retirée le 08/10/2026** (le responsable du kit : « c'est pénible »), dans les 12
  copies, et la demande d'identifiant et de jeton avec elle ; `-SansVerification` reste accepté, sans effet. Un paquet
  absent de l'Artifactory se voit à la construction.
- **Variables du serveur** (08/10/2026) : `.env` ne part jamais ; `zip-livraison.ps1` ajoute `VARIABLES-A-REPORTER.txt`
  (variables de `.env.example` nouvelles ou retirées depuis le zip précédent du même dossier, valeurs sans secret du
  `.env` du poste). Bloc identique dans les 12 copies de `zip-livraison.ps1` (avant `$stamp`) : ne pas le changer ici seul.

## Lanceur du poste (10/10/2026)

- `tools/local/lancer-local.ps1` affiche au démarrage le chemin du `.env`, la commande `notepad` pour l'ouvrir et la
  commande de relance (`-WorkingDirectory` = dépôt) ; rappel en fin : Ctrl+C puis relancer après un changement.
- `-Reset` ne supprime plus aucune base : les fichiers de base partent dans `data\backups\avant-reset-<date>-<nom>`
  (règle « ne jamais supprimer une base »).

## Version de l'application (12/10/2026)

- La ligne `version` de `pyproject.toml` est le numéro de livraison, `0.<livraison>.0` (demande de l'intégrateur) :
  `build_delivery.py` l'écrit dans ce qui part, puis à l'enregistrement dans `pyproject.toml` et dans l'entrée de
  l'application de `uv.lock` (commités par `livrer-tout.sh` avec l'historique). Ne jamais la changer à la main.
- **Un zip corrigé porte son propre numéro** (03/11/2026, Bruno : « ça incrémenterait le dernier chiffre 0.34.1 ...
  0.34.2 vu que ça reste la même version » ; il l'a préféré à un remplacement confirmé dans le hub) : le zip arrive en
  `0.<livraison>.1`, `.2`... (touche `n` de l'écran de zip de Cockpit sur le Mac ; rien sur le PC de secours,
  `zip-livraison.ps1` n'a pas changé), le dépôt git garde `.0`. Une version ne change jamais de zip : `releases.drop`
  refuse un numéro déjà déposé et dit de refaire le zip. Le `0.N.1` est une release ordinaire : l'appli l'affiche, le
  monitoring le lit, le job le livre sans `forcee`, dev puis prod, même si `0.N.0` est déjà en prod. Le zip de `0.N.0`
  reste (trois gardés par dépôt, il en prend une place). Tant qu'une demande en prod de la même livraison attend
  (`releases.prod_waits`), le dépôt est refusé : la noter livrée ou en échec, sinon le job livrerait l'ancien zip. EX-140.
- **Versions majeures (30/11/2026**, passage officiel en prod de HC Monitoring, TPRM Platform, GovCo et du hub ; Bruno :
  « repartir de 1.0 quand c'est une majeure, sans casser l'existant ») : `tools/delivery/majeures.json` du dépôt
  (`{"1": 451}`) nomme la livraison qui ouvre chaque majeure ; `version_of` de `build_delivery.py` écrit alors
  `<majeure>.<n>.0`, n compté depuis elle (451 = 1.0.0, 452 = 1.1.0 ; correctif Cockpit 1.1.1). Bases du jour : hub 451,
  TPRM 138, GovCo 133, HC Monitoring 93 (décalées d'un cran le 30/11/2026 : la recopie du kit 0.20.0 a pris 137, 132 et 92 en 0.x). La relève (`_majeures`) les porte dans `pages-projets.json` (`majeures`) ; le
  hub (`releases.delivery_of(release, majeures)`, `Site.majors`) en retrouve la livraison d'une release (exigences en
  production, attente du PO). Une 1.n.0 dont le hub ne connaît pas la base ne dit aucune livraison : **livrer le hub
  relevé avant** les zips 1.x des autres. Une nouvelle majeure : une ligne de plus dans `majeures.json`.
  **Suspendu le 30/11/2026 au soir** : le job de l'intégrateur notait la 1.13.0 du hub « livrée » sans l'installer (le
  dev restait en 0.454.0 ; il compare sans doute le deuxième chiffre seul). Bruno : « on repasse en 0.x », Marc Poisson
  corrige ensuite. `majeures.json` vaut `{}` dans le hub, TPRM, GovCo et HC Monitoring, `pyproject.toml` revenu à
  `0.<dernière livraison>.0` : la suivante part en `0.<n>.0`. Les releases 1.x déjà déposées ne disent plus de livraison.
  Pour y revenir : remettre les bases (hub 451, TPRM 138, GovCo 133, HC Monitoring 93).
- Le pied du menu du compte dit `bnp-ui <kit> - version <appli>` (`bnp_ui.app_version(__file__)`, kit
  0.8.1, lu une fois au démarrage) : un déploiement se vérifie d'un coup d'oeil.

## Cockpit livre tout seul : jetons personnels et API des releases (24/11/2026)

Bruno : Cockpit (le tableau de bord du Mac, `caravelio/tools/poste/menu-poste.command`) envoie le zip de
`zip-livraison.ps1` et demande le dev **dès qu'il a installé la livraison**, sans navigateur : le job de l'intégrateur
lit `a-livrer.json` tous les quarts d'heure et les gestes à la main le lui faisaient rater. **Exactement la même trace
qu'un dépôt à la main.** Décisions du même jour : un **jeton personnel** créé sur le hub (pas `MONITORING_TOKEN`, qui ne
nomme personne) ; **demander le dev quand même** quand la fenêtre aurait arrêté, l'avertissement tracé.

- **Jetons personnels** (Tech admin > Jetons personnels, `/admin/jetons`, gabarit `jetons.html`, module `jetons.py`,
  table `hub_personal_tokens`, migration `0023`) : releases allumées seulement (404 sinon, comme Release), au tech admin.
  Chacun crée les siens (un nom : « Cockpit du Mac »), à son nom et sous son UID ; le jeton (`hub_` + 256 bits) est montré
  **une seule fois**, sur la réponse même (jamais dans une adresse), seule son empreinte SHA-256 est gardée (et ses dix
  premiers caractères pour les distinguer). La liste dit qui, créé le, dernier usage ; un tech admin révoque n'importe
  lequel (fenêtre `data-confirm`), la ligne reste avec qui et quand. Logs : création et révocation, jamais le jeton.
- **`Authorization: Bearer <jeton>`** n'est lu que par l'API (`by_token` de `app.py`) : ni cookie, ni View as, ni SSO
  (un outil ne traverse pas le SSO de la prod), ni CSRF (rien n'est lu d'un navigateur). Le jeton agit comme son
  propriétaire **avec ses droits du moment** (`access.with_rights` : il n'est plus tech admin, 403) ; absent, inconnu ou
  révoqué : 401.
- **`POST /api/releases/dev`** (champ `zip`, un ou plusieurs ; `?lang=fr|en`, l'anglais sinon) : chaque zip comme sur
  la page Release, `releases.drop` puis `releases.ask(..., "dev", ...)`, comme `release_drop_any` et
  `release_ask_dropped` : audit `hub_release_events` au nom du propriétaire, détail terminé par **« via Cockpit »**
  (`releases.VIA_COCKPIT`), mêmes lignes `LOG.info` (plus une « Release API called by ... with the personal token
  ... »), `published`, `harvest`, `mark_seen`. Demandé **même** avec un retour en arrière de la base (EX-124, le texte de
  la fenêtre dans `avertissements`, « Retour en arrière : base en ... » à l'audit comme à la main) ou des variables à
  reporter (EX-106 : `variables` = les noms, `variables_texte` = les lignes pour l'`env_file`, « Variables à reporter :
  ... » à l'audit). Reste refusé avec sa raison ce que la fenêtre refuse aussi (`releases.not_for_dev`) : zip purgé,
  déjà demandée, déjà livrée en dev (forcer reste sur l'onglet du projet), version plus ancienne envoyée avec une plus
  récente. Réponse JSON : `{ok, par, zips: [{fichier, depose, release, projet, depot, version, demande_dev, raison,
  avertissements, variables, variables_texte}]}`, `ok` = tout déposé et demandé.
- **`GET /api/jeton`** : qui le jeton nomme (`{par, jeton}`), pour que Cockpit le vérifie à son réglage ; rien ne change.
- Migration `0023` (révise `0021`), entrée dans `main` avant les incidents, faits le même jour mais pas encore
  commités : eux passent après, en `0024`. EX-161, EX-162 ; tests
  `tests/test_jetons.py`.

## Kit UI 0.9.0 (12/10/2026)

- Recopié par `python -m bnp_ui.sync` (en-têtes de la grille à la manière d'AG Grid) ; l'application n'a pas de grille
  de données, aucun écran ne change.
- 0.9.1 recopié le même jour (titres de la grille), sans effet ici.

## Repère d'environnement (kit 0.12.0, 26/10/2026)

Bruno : « le process va très vite et on a beaucoup d'applications et d'environnements, j'aimerais mieux les
distinguer », d'après `ENVIRONMENT`. Choix du même jour, pour toutes les applis : Proto violet, Dev et Démo bleu, UAT
orange, Prod vert ; **en production rien que l'icône verte** ; ailleurs le titre de l'onglet commence par
l'environnement (« DEV - IA Project Hub - ... »), l'icône d'onglet est `favicon-dev.svg` ou `favicon-uat.svg`, un
bandeau `.env-banner` est posé au-dessus de l'en-tête et un badge `.env-badge` à côté de l'avatar (EX-093).

- `build.py` écrit les pages sans repère (elles ne savent pas où elles seront servies). L'appli le pose au service :
  `pages.marked(texte, env_mark, langue)` (titre, icône, bandeau) dans `rendered` et `screen`, le badge dans
  `menu_compte.html` ; `env_mark = bnp_ui.env.mark("app", settings.env)`. Une page recopiée telle quelle (carrousels,
  prototypes, mode opératoire Power BI) n'a pas l'icône du portail et n'est pas touchée.
- La phrase du bandeau est en français dans `pages.BANNERS`, son anglais dans `EN_TEXTES` : l'environnement seul, sans
  « pas la production » que dit encore le kit (Bruno, 26/10/2026 : « on est pas débiles »).
- La relève (`_design_system`) écrit les trois icônes du kit (`icon.icons`), `build.py` les pose dans `site/assets/`.
- En ligne sur caravelio (`ENVIRONMENT=DEMO`) : bandeau et badge DEMO, icône bleue.

## Checker de la banque, à chaque release (25/11/2026)

Le pipeline de la banque (Marc Poisson) passe chaque livraison : `ruff@0.16.0 format --check`, puis un stage test
`uv sync --frozen` (le groupe dev seul, aucun extra) et les tests. Bruno : « il faut l'appliquer à chaque release ».
- **Format** : `uvx ruff@0.16.0 format .` avant de livrer, puis `ruff check` : le formatage déplace des `# noqa` d'une
  ligne coupée, à remettre sur la ligne signalée. Une chaîne trop longue que le format ne coupe pas : `E501` par fichier
  dans `per-file-ignores`. `make style` lance aussi `ruff format --check` ; ruff est figé à 0.16.0 (extra et groupe dev).
- **`[dependency-groups] dev`** : tout ce que les tests importent (pytest, pytest-cov, httpx, fastapi, jinja2,
  python-multipart, et la doublure `cto-office` ou `psycopg` si des tests s'en servent). Une dépendance de test ajoutée
  va là, pas seulement dans l'extra `dev` (gardé pour les lanceurs du poste).
- **Dockerfile** : `uv sync --no-dev ...` sans `--frozen` (le zip ne porte pas `uv.lock`, recalculé à la construction).
- `livrer-tout.sh` (caravelio) le contrôle à chaque livraison (`controler_checker`) : il s'arrête sinon.
- **Les tests passent dans les conditions du pipeline de la banque** (27/11/2026, Marc Poisson : cinq tests verts sur
  le Mac, rouges chez lui). `python3 ~/IADev/Perso/caravelio/tools/ci-banque.py . --etat /tmp/ci` les lance sur les
  **fichiers livrés seuls** (le dernier commit passé par `collect()`), groupe dev seul, avec `ENVIRONMENT=UAT`,
  `SECRET_KEY=...` et les réglages de `env.example`, sur un compte PostgreSQL **sans privilège d'administrateur** ;
  `livrer-tout.sh` s'arrête s'il échoue. D'où quatre règles : (1) un test ne lit jamais l'environnement où il est lancé
  (fixture autouse de `tests/conftest.py` qui retire les réglages) ; (2) un test ne lit jamais un fichier non livré
  (`tools/delivery/history`, `config/branding/*`, `data/`) : il le fabrique dans `tmp_path` ; (3) `tests/pg.py` reprend
  `admin()` de bnp-data (nouvelles tentatives : le compte du pipeline n'a pas `pg_signal_backend`) ; (4) le lancer avant
  de dire qu'une correction pour la banque est prête.
- **Un test ne croise jamais une tâche de fond** (09/12/2026, retour du pipeline de la banque : test instable, « deadlock
  detected » à la restauration d'une copie d'HC Monitoring, que le tour de fond lancé au démarrage de l'application croisait ;
  vert sur le Mac, plus rapide). Un test qui ouvre l'application (`TestClient` : son `lifespan` et ses tâches) attend la fin de
  leur premier tour avant d'écrire, restaurer ou vider la base. Une écriture qui verrouille beaucoup de tables (TRUNCATE,
  restauration, vidage) se joue par `postgres.retried` de bnp-shared (0.40.0, repris quand l'application en a besoin) : une
  transaction abandonnée pour un interblocage (40P01) ou une sérialisation (40001) est rejouée, deux fois au plus. Un test
  instable se corrige à sa cause, jamais en rejouant le test.

## Le garde-fou du nombre de requêtes (26/11/2026)

Bruno : les pages de TPRM Platform prenaient 7 à 10 s à la banque, une lecture par contrat dans une boucle. Socle
recopié en **bnp-shared 0.24.0** (`queries`). `tests/test_query_budget.py` (EX-163) ouvre 19 pages principales (accueil,
onglets d'un projet, fiches d'exigence et de cadrage, écrans Tech admin) avec 2 lignes dans chaque table qu'elles
lisent, puis 20, et `queries.assert_flat` par page. **Une nouvelle page principale s'ajoute à `PAGES` ; une requête dans
une boucle se corrige, jamais en relevant la marge.** Corrigé ce jour-là : les projets de chaque PO lus en une fois
(`access._projects_of`), l'audit des releases lu une fois par page (`releases._trail`, dans `db.info`, oublié à chaque
`audit`), le nombre de transcripts des projets en cadrage en une requête (`agent.transcript_counts`).

## L'audit de performance (26/11/2026)

Bruno, absent : « corrige tout ce que tu peux » après `AUDIT_PERFORMANCE.md` (la base pèse peu, le temps est ailleurs).
Tests `tests/test_vitesse.py`, chacun échouant sur le code d'avant.
- **Pages compressées** (EX-164) : `GZipMiddleware(minimum_size=1000, compresslevel=6)` dans `create_app` ; zips et
  images exclus par Starlette.
- **Fichiers de `site/` décodés une fois** (EX-165) : `site.decoded(path, défaut)`, gardé tant que la date et la taille
  du fichier ne changent pas ; `exigences.json` (1,6 Mo, 16 ms à décoder, quatorze fois sur Mes exigences à valider),
  `planning.json`, `pages-projets.json`, `contexte-ia.json`. **La valeur est partagée entre les requêtes : ne jamais la
  modifier en place** (`modifications.surveyed` rend une copie de chaque exigence, `merged` en change les clés).
- **Les applications lues en un seul lot par page** (EX-166) : `project_parts` lit une fois prod, UAT et dev pour
  l'Architecture, le nombre de connecteurs et l'usage de la prod (le lien Prod n'a pas d'adresse du poste : la même
  lecture que `set_only`) ; `flotte.with_prototypes` et `read_fleet` de `app.py` (ex-`of_depots`) lisent projets et
  prototypes ensemble pour les releases. Pas de cache entre deux pages : une release doit se voir en service à la
  page suivante.
- **Dépôts de zip hors de la boucle** (EX-167) : `dropped`, `release_drop_any` et `release_api` font leur travail dans
  `asyncio.to_thread` (zip lu par `upload.file.read`) ; un seul processus uvicorn, et `/saison.json` est lu par toutes
  les applications.
- Menu View as : les projets lus une fois par page, les personnes lues par `signed` gardées dans `request.state.people`.
- Pas fait : un cache court du monitoring (fraîcheur des releases), le repli des anciennes releases de l'onglet Release
  (décision d'écran).

## Python 3.14 (25/11/2026)

Bruno : « la version python 3.13 n'est plus supportée côté BNP, il faut tout migrer en 3.14.7 ».
- `requires-python >= 3.14`, ruff `py314`, `uv.lock` refait (mêmes versions de paquets, seuls les fichiers du 3.13 en
  sortent), environnement `uv sync --frozen -p 3.14 ...`. Contrôlé ici en 3.14.6 (la 3.14.7 de la banque n'était pas
  encore téléchargeable par uv).
- **Format** : avec la cible `py314`, `ruff format` écrit `except A, B:` sans parenthèses (syntaxe du 3.14) ; le
  checker de la banque (`ruff format --check`) l'attend donc ainsi. Ce code ne se lit plus en 3.13.
- **Image** : `ARG PYTHON_VERSION=3.14`, images `python:3.14-slim` (et la complète, sans `-slim`) à trouver dans
  l'Artifactory. `zip-livraison.ps1` passe en 3.14 une `PYTHON_IMAGE` plus ancienne déjà écrite dans
  `deploiement-bnp.psd1` (le reste de l'adresse est gardé).
- **Poste** : les lanceurs demandent Python 3.14 ou plus récent et refont un `.venv` fait avec un Python plus ancien.
  Ces deux changements PowerShell / zsh n'ont pas pu être essayés ici (ni `pwsh` ni `zsh`) : à essayer sur le NAS
  avant de livrer.
- Les copies des librairies communes (`libs/`) ne sont pas touchées : elles marchent en 3.14 telles quelles.
- Trois `# type: ignore` que le formatage avait laissés sur la ligne d'après (mypy échouait déjà en 3.13) sont remis sur
  la ligne signalée (`modifications.py`, `synchro.py`, `portail.py`).
- **Le veilleur** (`deploy/veilleur/veilleur.py`) tourne avec le Python du serveur Jenkins (3.8 à 3.13) : ruff le
  formate en `py38` (`per-file-target-version`), pour qu'il garde `except (A, B):` et reste lisible là-bas.
- Les textes des pages (`contenu/redaction/`) disent 3.14 ; `contenu/prompts/` (copié de caravelio par la relève) et
  `contenu/releve.py` ne sont pas touchés : les prompts de caravelio disent encore 3.13, à corriger là-bas.

## Kit UI 0.18.0 et contrôle ui_check (26/11/2026, non commité)

Bruno : « lance et corrige tout ce que tu identifies dans la foulée » (worktree `ui-quality`, branche `ui-quality-a11y`).
Kit recopié 0.15.0 → 0.18.0 (`bnp_ui.sync`), et pour les pages du portail `_design_system()` de `tools/mesurer.py`
pointé sur `../bnp-ui` puis `build.py` (comme pour la 0.8.0).
- Téléchargements : `data-no-busy` (écran qui travaille du kit 0.17) sur l'export des modifications (`export.md`),
  l'export de la synchronisation et le prompt du cadrage. Les carrousels (`.pptx`) ne chargent pas `theme.js`.
- Menu du compte : le nom accessible commence par les initiales affichées (WCAG 2.5.3).
- `/assets/logo-banque.png` et `-dark.png` sans logo dans `config/branding/` servent le logo fictif du site
  (`assets/logo.svg`, `logo-dark.svg`) au lieu d'un 404 écrit dans la console de chaque page ; l'`onerror` des pages
  reste pour un dossier ouvert sans serveur.
- Liens soulignés quand ils suivent du texte (`.bref td a`, `a.lien-phrase`, axe link-in-text-block) ; boutons B, I,
  1. du mini-éditeur : leur nom commence par le texte visible (`.sr-only` au lieu d'`aria-label`).

## Sécurité, lot 1 de l'audit (03/12/2026)

- **Taille des envois** (`corps.py`, EX-204) : 8 Mo au plus, 413 avant lecture ; les routes de zip et de synchronisation
  montent plus haut pour un tech admin ou un jeton valide, lus dans les seuls en-têtes. Une route qui prend un gros
  fichier s'ajoute à `HEAVY`.
- **Une seule adresse par fichier** (`site.page_file`, EX-205) : `//`, `/./`, `\` ou un `/` après `.html` donnent 404 ; les
  règles de `rendered` lisent l'adresse.
- **`.env*` hors de l'image** (`.dockerignore`, EX-206), `.env.example` gardé. Ciel de la météo en sombre, une lecture pour
  tous les visiteurs (EX-207). Tests `tests/test_securite.py`.
- Socle 0.34.0 (bnp-shared EX-116 à EX-118) : masquage borné, jeton qui ne suit pas une redirection, clé de session tirée du
  secret OIDC quand `SECRET_KEY` manque. Reste ouvert : le jeton part toujours vers tout lien de projet saisi.

## Lot 2 de l'audit (03/12/2026)

- **Les releases lues une fois par session** (`releases._read`, `db.info`, oublié à chaque écriture, commit ou retour en
  arrière) : `in_prod`, `of_depot`, `of_project` et `to_deliver` y filtrent en Python ; `modifications.read_together` lit
  plusieurs projets en deux requêtes. Accueil 19 → 8 requêtes, Résumé 25 → 12, Mes exigences à valider 43 → 6, Release
  43 → 6. EX-209.
- Entrée Tech admin en vert sur ses écrans (EX-210) ; `TECH_ADMINS=TECH` dans la recette (les écrans d'administration
  n'étaient plus contrôlés depuis le 30/11) ; jauge en `--action`, numéro livré détaché, médaillon de l'avent, lien du
  projet sorti du `summary` de Sources déclarées (EX-211). Tests `tests/test_audit_lot2.py`.

## Sécurité, lot 3 de l'audit (03/12/2026)

- **Exigences** : `GRAS` et `split_labels` linéaires, `LONGEST` borne chaque champ (EX-216). **Agent** : l'entretien d'un autre
  n'est jamais rendu, `MAX_FRAMING` et `MAX_TRANSCRIPTS` (EX-217). **Liens** : `adresses.readable`, jamais de modèle `re.sub`
  fait d'une adresse (EX-218).
- **Réponses des applications** : `flotte.sane`, posé une fois sur `monitor` dans `create_app` ; `vitrine.read_state` ne lève
  jamais (EX-219). Une nouvelle clé lue dans un rapport se contrôle là.
- **Cookie du SSO** : `Secure` dès que `callback_url` est en https (EX-220). Socle 0.35.0 (EX-119, EX-120) : lectures bornées,
  un message du journal = une ligne. Tests `tests/test_audit_lot3.py`.

## Lot 4 de l'audit (03/12/2026)

- **Annulées filtrées d'office** (EX-268) : `data-filtre-defaut` sur la grille des exigences ; `hub.js` (`filtresDefaut`) pose
  l'état de départ dans le `sessionStorage` de la grille du kit, avant `DOMContentLoaded`, une fois par onglet. Pas
  `data-datagrid-preset` du kit : il effacerait à chaque page ce que la personne a choisi.
- **Mes exigences à valider en grille** (EX-269), une par projet, regroupée par écran ; la fiche valide d'abord, Supprimer est
  au bout (EX-270). Tests `tests/test_audit_lot4.py`.
- **Traductions rattrapées** : 2 881 vers l'anglais, 387 vers le français, contrôlées par script (balises, code, numéros, dates).
- **Jeton de monitoring** vers tout lien de projet : risque accepté par Bruno (seul le tech admin saisit ces liens).
