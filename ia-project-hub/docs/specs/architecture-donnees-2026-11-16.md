---
titre: L'architecture des données et le dictionnaire de données
date: 2026-11-16
contexte: deuxième version de la proposition du 12/11/2026 ; Bruno a choisi le 16/11/2026 une application qui gère toute la donnée, de l'intégration à la qualité et à l'usage ; aucune exigence n'en découle encore
---

# Ce qui a changé depuis le 12/11/2026

La première version laissait chaque application charger ses sources dans ses propres tables, à partir d'un catalogue de déclarations recopié chez elle. Les premiers essais (le catalogue utilisateur de Snow Certif, les sources de TPRM) l'ont montré : chaque source se charge à la main, fichier par fichier, dans chaque application qui la lit.

Bruno, le 16/11/2026 : « on devrait plutôt avoir un chargement des données un peu agnostique aux applications », puis « l'application gère toute la data, de l'intégration à la qualité à l'usage ».

Cette version en tire les conséquences :

- **une application Données** charge chaque source **une seule fois**, quelle que soit l'application qui la lit ;
- elle **publie des modèles**, pas des sources : une application lit le catalogue utilisateur, jamais l'export ServiceNow EU ou IT ;
- elle tient **la qualité** de ce qu'elle charge et **l'usage** de ce qu'elle publie ;
- les applications **s'abonnent** aux modèles dont elles ont besoin et en gardent une copie.

Les trois couches de la première version (technique, applicative, métier) ne changent pas. Ce qui change, c'est l'endroit où elles s'exécutent : dans une seule application, au lieu de chacune.

# Les trois couches, rappel

- **Technique : la source.** Un endroit où lire et le moyen de le lire : un fichier CSV ou Excel, une base, une liste SharePoint, une API. Elle rend des lignes brutes, dans les noms de colonnes de la banque.
- **Applicative : le jeu de données.** Ce que veut dire la donnée d'une application, déclaré une fois : nom normalisé, type, rôle et sens de chaque champ, la clé, des valeurs inventées.
- **Métier : le modèle.** La donnée telle qu'un utilisateur la cherche, consolidée depuis plusieurs sources : le catalogue utilisateur réunit le catalogue IT et le catalogue utilisateur final de ServiceNow ; le Tiers de TPRM réunit la liste du métier, PWise et Risk 360.

Le catalogue utilisateur de Snow Certif (12/11/2026) est le premier modèle écrit ainsi : deux sources déclarées, chacune disant quel champ du modèle remplit chacune de ses colonnes, et l'application ne lit que le modèle.

# L'application Données

Une application comme les autres : FastAPI sur le socle `bnp-shared`, le kit UI, ses rôles, sa base, son conteneur sur le serveur de la banque, ses livraisons et ses exigences. Elle reprend le moteur de collecte qui vit aujourd'hui dans `bnp-data` (lecteurs, déclarations, chargement, modèles), qui cesse d'être recopié en entier dans chaque application.

Elle couvre tout le chemin de la donnée, en cinq temps : intégrer, modéliser, contrôler, publier, suivre l'usage. Et la gouvernance au-dessus de tout : qui décide, ce que veut dire chaque mot, quels modèles la banque peut croire.

Une maquette de ses écrans a été dessinée le 16/11/2026 (canevas de design, dix écrans, données inventées) ; les parties qui suivent la reprennent.

## L'accueil : les univers, pas les sources

Bruno, le 16/11/2026 : « l'accueil doit mettre le focus sur les univers de données, pas sur les données applicatives ou les sources techniques ».

- **On cherche une donnée par ce qu'elle veut dire**, pas par le système qui la tient : l'accueil s'ouvre sur une recherche (un terme, un modèle, un champ) et sur les univers (Services IT, Personnes, Tiers et contrats, Effectifs et finance...).
- **Chaque univers dit** son domaine, ce qu'il contient en une phrase, sa qualité, le nombre de termes de son glossaire, les applications qui le lisent, ses modèles et leur état (certifié, en revue, brouillon, publié par une application), son propriétaire et son gestionnaire, et ce qui demande de l'attention.
- **Les décisions qui attendent un propriétaire** suivent : un modèle à certifier, une demande d'accès, une définition proposée.
- **La partie technique passe derrière** : sources, lignes mises de côté, fichiers à reconnaître et demandes d'abonnement sont un encart pour l'équipe des données, et le menu les garde à un clic.


## Intégrer

- **Les sources sont déclarées dans l'application Données**, une seule fois, **depuis ses écrans** (plus bas) : il n'y a plus de fichier à écrire dans un dépôt ni de livraison à faire pour ajouter une source.
- **Les correspondances des vraies colonnes ne vivent plus qu'à un endroit** : le serveur de l'application Données, jamais dans un dépôt ni dans une livraison. Une correspondance faite une fois sert à toutes les applications.
- **Un dépôt pour tout.** On dépose d'un coup tous les exports qu'on a, CSV ou Excel. Chaque fichier est reconnu à ses colonnes, comparées aux sources déclarées, sans qu'on ait à choisir la source. Le lot est chargé d'un coup, avec un compte rendu par source : chargée, partielle, absente du lot. Un fichier que rien ne reconnaît n'est pas chargé : il part à la reconnaissance par le modèle de la banque (plus bas).
- **Les sources qui ont un accès se chargent seules**, à la fréquence déclarée avec elles : une API, une base en lecture, un dossier partagé où les exports arrivent. Le dépôt de fichiers reste pour celles qui n'ont rien d'autre.
- **Un essai avant chaque chargement**, comme le fichier Clarity de HC Monitoring : rien n'est écrit, et l'écran dit, source par source, combien de lignes seront chargées, combien seront mises de côté et pourquoi, ligne par ligne (clé vide, doublon, valeur illisible, règle de qualité enfreinte), et ce qui change depuis le chargement précédent (lignes apparues, disparues, modifiées). On charge ensuite, ou on renonce.
- **Un chargement remplace tout ou ne change rien**, comme aujourd'hui : un échec garde la copie précédente, et le dit.
- **Le dernier chargement se défait**, comme dans HC Monitoring : la copie d'avant revient, ses lignes mises de côté partent avec lui.
- **L'historique de chaque chargement** : quand, par qui ou par quelle planification, depuis quel fichier ou quel accès, combien de lignes lues, chargées, refusées.

## Ajouter une source depuis l'application

Bruno, le 16/11/2026 : « configurer une nouvelle source de données directement depuis l'application ; deux possibilités, soit charger, soit définir une nouvelle source ».

L'écran Sources a deux boutons, et les deux mènent au même endroit : une source déclarée, validée par une personne, prête à charger.

- **Charger.** On dépose un ou plusieurs fichiers. Un fichier qui ressemble à une source déclarée passe à l'essai puis au chargement. Un fichier inconnu passe à la reconnaissance par le modèle de la banque (plus bas) : ce qui est validé devient une source nouvelle, et le fichier est chargé dans la foulée.
- **Définir une nouvelle source**, sans fichier sous la main, pour une source qu'on lit par un accès. Le formulaire demande, dans l'ordre :
  - son nom et le système d'où elle vient (ServiceNow, PWise, une liste du métier...) ;
  - son genre d'accès : fichier déposé, dossier partagé, base, liste SharePoint, API ;
  - les réglages de cet accès, propres à son genre et à l'environnement (plus bas) ;
  - la fréquence de chargement attendue.

  Puis **Lire un échantillon** : l'application lit les premières lignes par cette connexion, et l'on passe à la même reconnaissance qu'un fichier inconnu (profil, proposition du modèle, validation colonne par colonne). L'essai du premier chargement suit.
- **Ce que la validation enregistre** : la déclaration de la source (nom normalisé, type, rôle et sens de chaque colonne, clé, exemples inventés), sa correspondance avec les vraies colonnes, le modèle qu'elle alimente et le champ que remplit chacune de ses colonnes, ses règles de qualité, sa fréquence attendue. Tout vit dans la base de l'application Données, et rien ne part dans un dépôt.
- **Un modèle nouveau se crée de la même façon** : à partir d'une source validée qui n'alimente encore aucun modèle, ses champs sont proposés comme champs du modèle, à garder, renommer ou écarter.
- **Chaque changement garde qui et quand**, et une version : une source modifiée (une colonne en plus, une autre connexion, une autre règle) garde ses versions précédentes, et ses chargements passés restent lus avec la version qui les a faits.
- **Les déclarations écrites dans un dépôt restent lues** : celles de Snow Certif et de TPRM, et les sources de démonstration aux lignes inventées. Une source se déclare dans un dépôt ou à l'écran, jamais les deux ; un export la rend au format des déclarations pour qui veut la garder dans un dépôt.

## La configuration d'une source : sa définition, et une liaison par environnement

Bruno, le 16/11/2026 : stocker la configuration d'une source selon qu'elle est une API, une base ou autre chose, et gérer le fait qu'elle diffère d'un environnement à l'autre.

Une source a donc deux parties, qui ne vivent pas de la même façon.

- **Sa définition**, la même partout : ce qu'elle contient (colonnes, types, rôles, sens, clé), le modèle qu'elle alimente, ses règles de qualité, sa fréquence attendue. Elle se crée en dev, se vérifie en UAT, et passe en production telle quelle.
- **Sa liaison**, une par environnement : où et comment la lire **dans cet environnement-là**. La base de dev n'est pas celle de production, l'API de recette n'a pas la même adresse, le dossier partagé non plus. Le genre d'accès peut lui-même changer : un fichier inventé en dev, une base recopiée en UAT, l'API en production. Toutes rendent la même définition, et l'essai le vérifie.

**Les réglages d'une liaison dépendent de son genre**, et le formulaire ne demande que ceux du genre choisi :

| Genre | Ce qui se règle |
|---|---|
| Fichier déposé | le format (CSV, Excel), la feuille, le séparateur, l'encodage, la ligne des titres |
| Dossier partagé | le chemin du dossier, le motif du nom des fichiers, le plus récent ou tous, plus le format comme un fichier déposé |
| Base | le type (SQL Server, PostgreSQL, Oracle, Sybase), le serveur, le port, la base, le schéma, la table ou la requête, le compte |
| API | l'adresse de base, le chemin, la méthode d'authentification, la pagination, l'endroit de la réponse où sont les lignes, le délai de réponse |
| Liste SharePoint | le site, la liste ou le fichier, la vue |
| Démonstration | rien : les lignes inventées de la définition |

- **Chaque genre a son bouton Tester** : se connecter et lire une ligne, sans rien charger. Le résultat est gardé (réussi ou la raison, qui, quand).
- **Les secrets** (mot de passe, jeton, secret d'un client) se saisissent une fois et **ne se montrent plus jamais** : l'écran dit seulement « défini le ... par ... », et on peut le remplacer. Ils sont chiffrés dans la base de l'application avec une clé que seul le serveur connaît ; ils ne partent dans aucun export, aucun journal, aucun dépôt.
- **Un environnement, une application Données**, comme le hub de dev et le hub de production : chacune garde les liaisons de son environnement, et l'écran ne montre que celles-là. Le repère d'environnement du kit (bandeau, couleur) dit toujours où l'on est.
- **Passer d'un environnement à l'autre** se fait comme la synchronisation des exigences entre deux hubs : un fichier signé, exporté d'un côté, relu en aperçu de l'autre, importé à la main. Il porte les définitions, jamais les liaisons ni les secrets. Une source importée arrive « sans liaison dans cet environnement » : elle ne se charge pas tant que quelqu'un n'a pas réglé et testé sa liaison.
- **Chaque changement de liaison garde qui, quand, et ce qui a changé** (réglage par réglage, jamais la valeur d'un secret). La liaison en service au moment d'un chargement reste attachée à ce chargement.
- **Une liaison réglée ailleurs que dans l'application** reste possible : un réglage peut nommer une variable du fichier de réglages du serveur au lieu d'une valeur, pour une banque qui préfère y garder ses comptes.

## Reconnaître une source inconnue avec le modèle de la banque

Bruno, le 16/11/2026 : utiliser le modèle comme dans l'Invoice Analyzer pour identifier le type de fichier, ses colonnes et ce qu'elles contiennent, et alimenter le dictionnaire de données. C'est le même chemin que l'étape de reconnaissance des colonnes d'une facture dans TPRM : le modèle propose, une personne valide, rien n'est écrit avant.

- **D'abord le profil, calculé sans le modèle.** Pour chaque colonne : son titre, le taux de remplissage, le nombre de valeurs distinctes, le type reconnu (date, nombre, adresse e-mail, code, texte libre), les longueurs et les formes les plus fréquentes. Ces chiffres sont exacts, ils ne se devinent pas.
- **Puis le modèle de la banque**, le même que l'Invoice Analyzer et le hub (`cto_office`) : il reçoit les titres, le profil et trois lignes du fichier, chaque valeur coupée à 80 caractères. Rien ne part hors de la banque.
- **Ce qu'il propose** : ce qu'est le fichier (le système et le genre d'export, par exemple un catalogue ServiceNow), la source déclarée qui lui ressemble s'il y en a une, le modèle qu'il pourrait alimenter, et pour chaque colonne le nom normalisé, le type, le rôle (clé, libellé, date, montant...), le sens en une phrase, le champ du modèle qu'elle remplirait, si elle porte des données personnelles, et les règles de qualité qui s'y appliquent.
- **Les exemples de la déclaration sont inventés par le modèle**, jamais repris du fichier : un exemple identique à une valeur lue est refusé. La déclaration part dans les livraisons, les vraies valeurs jamais.
- **Une personne valide, colonne par colonne**, sur un écran comme « Validate the columns » de TPRM : elle garde, corrige ou écarte chaque proposition. Ce qu'elle valide écrit la déclaration de la source, sa correspondance sur le serveur, et les entrées du dictionnaire (sens, glossaire, classification proposée au propriétaire). Le fichier est alors chargé.
- **Sans le modèle** (éteint, injoignable, réponse illisible), l'écran montre le profil et la déclaration se remplit à la main. Rien ne bloque.
- **Le journal** garde qui a proposé, qui a validé, combien de colonnes, et jamais une valeur. Les lignes envoyées au modèle ne sont gardées nulle part.
- **Le même chemin pour une source qui change** : quand un export arrive avec des colonnes en plus ou en moins, le modèle propose ce qui change dans la déclaration, et la personne valide.

## Modéliser

- **Un modèle déclare ses champs** (`config/models/<modèle>.txt`), et chaque source qui l'alimente dit quel champ de ses colonnes le remplit.
- **Le rapprochement** : un même élément venu de deux sources (un article présent dans les deux catalogues) ne fait qu'une ligne du modèle. La clé de rapprochement est déclarée avec le modèle ; une ligne qu'aucune clé ne rapproche reste à part, jamais devinée.
- **Les deux ensembles, côte à côte.** Pour un modèle alimenté par deux sources (le catalogue IT et le catalogue utilisateur final, la liste du métier et PWise), une vue montre ce qui est dans les deux, ce qui n'est que dans l'une, ce qui n'est que dans l'autre, avec leur nombre et leurs lignes. Elle dit comment chaque paire a été rapprochée (par la clé, ou par le nom quand la clé manque, listé à part comme le rapprochement par le nom de HC Monitoring), et, pour les éléments présents des deux côtés, les champs où les sources ne disent pas la même chose.
- **La priorité**, champ par champ, quand deux sources disent des choses différentes : laquelle fait foi. L'écart reste visible dans l'application Données.
- **Les liens entre modèles** (clés étrangères), Bruno le 16/11/2026 : « on doit pouvoir définir des liens entre données ». Un lien dit qu'un champ d'un modèle désigne la clé d'un autre, d'un univers à l'autre au besoin (le propriétaire d'un article du catalogue est une personne de Personnes ; un contrat est signé avec un tiers). Il se déclare avec :
  - sa cardinalité (plusieurs vers un, un vers un) ;
  - sa façon de rapprocher (à l'identique, sans tenir compte des majuscules et des espaces, par le nom quand la clé manque) ;
  - ce qui se passe quand la valeur n'est pas trouvée : avertissement et ligne gardée, ligne mise de côté, ou ligne bloquée ;
  - si une valeur vide est permise.
- **Chaque lien est vérifié à chaque chargement** : le taux de valeurs trouvées, et les lignes dont la valeur n'est pas trouvée, listées, jamais devinées. Ce taux est la dimension « liens » de la qualité.
- **Les liens se découvrent aussi dans les données** : à chaque chargement, les valeurs de chaque champ sont comparées aux clés des autres modèles ; une correspondance forte devient une proposition, nommée par le modèle de la banque, qu'une personne confirme ou écarte.
- **Le schéma des modèles** montre les modèles de tous les univers et leurs liens, avec le taux de chacun ; un lien choisi montre son détail et les applications qui s'en servent.
- **Un modèle n'ajoute que.** Un champ ne disparaît pas et ne change pas de sens ; ce qui doit changer fait une nouvelle version du modèle, et l'ancienne reste publiée tant qu'une application la lit.

## Contrôler la qualité

- **Des règles déclarées** avec le jeu et le modèle : une clé toujours remplie et unique, une date qui en est une, une adresse e-mail bien formée, une valeur prise dans une liste, un champ obligatoire.
- **Contrôlées à chaque chargement.** Une ligne qui enfreint une règle bloquante est refusée ; une règle d'avertissement laisse passer la ligne et la compte.
- **Ce qui est chargé et ce qui ne l'est pas**, sur une même page, comme la page Data loaded de HC Monitoring : pour chaque source et chaque chargement, les lignes chargées d'un côté, les lignes mises de côté de l'autre, jamais jetées, chacune avec son numéro dans le fichier et sa raison, filtrables par raison. Une ligne mise de côté se corrige à la source et revient au chargement suivant. Ce que l'écran Data quality de TPRM sait déjà corriger y remonte.
- **Six dimensions**, Bruno le 16/11/2026 : « un sujet attendu est la data quality aussi ». Chaque règle en mesure une : la **complétude** (les champs obligatoires remplis), l'**unicité** (une clé jamais en double), la **validité** (dates, e-mails, codes, listes), la **cohérence** (deux sources disent la même chose), la **fraîcheur** (chargée quand prévu) et les **liens** (les clés étrangères trouvées).
- **Un score par source, par modèle, par univers et par dimension**, suivi d'un chargement à l'autre : une baisse se voit. Un tableau croise les univers et les dimensions, chaque case colorée selon son seuil.
- **Chaque règle a son taux de réussite**, son évolution sur les derniers chargements, ses lignes en échec et qui l'a proposée (une personne, ou le modèle de la banque à la reconnaissance, validé par une personne). Les plus faibles d'abord.
- **Une anomalie a quelqu'un qui en répond** : le gestionnaire de l'univers, avec son état (ouverte, en cours, corrigée à la source) et sa date ; elle se ferme quand la règle repasse.
- **La fraîcheur** : la fraîcheur attendue est déclarée avec la source (chaque jour, chaque semaine, à chaque dépôt), la fraîcheur réelle est celle du dernier chargement réussi. Une source en retard est signalée.

## Publier

- **Une API par modèle** : la liste de ses lignes, sous les noms du modèle, avec la date du chargement de chaque source qui l'a remplie. Un modèle se lit entier, ou depuis une date pour ne prendre que ce qui a changé.
- **Un jeton par application**, comme celui du monitoring, et ses abonnements acceptés (plus bas, « Côté applications ») : les modèles ou sources, les champs et les lignes qu'elle a le droit de lire. Une demande hors de ses abonnements est refusée.
- **Les champs sensibles** (données personnelles, classification déclarée) sont masqués pour une application qui n'en a pas le droit, avec le masquage que `bnp-shared` sait déjà faire.
- **Une application peut aussi publier.** Ce qu'une application produit pour d'autres (HC Monitoring pour Workforce Report) entre dans l'application Données comme une source, et en sort comme un modèle. Le lignage suit la chaîne.

## Suivre l'usage

- **Qui lit quoi, jusqu'au champ** : pour chaque modèle et chaque source, les applications abonnées, les champs et les lignes qu'elles lisent, à quelle version, à quand remonte leur dernière lecture et leur copie. Un champ que personne ne lit se change sans risque ; un champ lu dit qui prévenir.
- **Avant de changer**, la fiche d'un modèle ou d'une source dit qui en dépend.
- **Le lignage** : d'un modèle jusqu'à ses sources, ou d'une source jusqu'aux applications qu'elle touche.
- **L'audit** : qui a déclaré ou changé une correspondance, une règle, une planification, et quand ; jamais effacé.

## La gouvernance

Ce que le code ne dit pas se saisit dans l'application Données, avec qui et quand :

- **qui en répond**, par source et par modèle : le propriétaire de la donnée (qui décide), le gestionnaire (qui tient la qualité et les définitions), le dépositaire technique (l'équipe qui tient la source) ;
- **la classification** : confidentialité, données personnelles, durée de conservation ;
- **le glossaire** : la définition métier de chaque terme, liée aux champs qui le portent.

Bruno, le 16/11/2026 : « il faut vraiment un aspect gouvernance de la donnée, et derrière la gestion pragmatique ». L'écran Gouvernance réunit :

- **Les indicateurs de la gouvernance** : la part des modèles certifiés, des champs qui ont un sens, des univers qui ont un propriétaire, des données personnelles classées.
- **Qui répond de quoi**, univers par univers : propriétaire, gestionnaire, dépositaire, classification, conservation. Un rôle vacant se voit (« à nommer »).
- **La certification d'un modèle** : brouillon, en revue, certifié. Une liste de contrôle la précède : chaque champ a un sens, la classification est posée, la qualité tient au-dessus d'un seuil depuis un temps donné, les liens sont vérifiés, la nouvelle version n'ajoute que, un propriétaire est nommé. Seul le propriétaire certifie. Une application qui lit un modèle non certifié le sait.
- **Le glossaire**, cherchable : chaque terme, sa définition, son univers, les champs qui le portent, son état (approuvé, changement proposé) et son gestionnaire. Une définition proposée attend le propriétaire ; l'ancienne reste dans l'historique.
- **Les politiques**, écrites en phrases et appliquées par l'application : une donnée personnelle est masquée par défaut ; l'accès se décide par le propriétaire de l'univers, pas par un tech admin seul ; les copies plus anciennes que la durée de conservation sont purgées au chargement, et la purge est notée ; rien ne part hors de la banque.

# Côté applications

Bruno, le 16/11/2026 : « chaque application choisit sa source et les données nécessaires de cette source, pour ne récupérer que ce qui l'intéresse ».

- **Un abonnement par besoin.** Une application s'abonne à un modèle, ou à une source quand aucun modèle n'a de sens pour elle, et choisit :
  - **les champs** qu'elle lit, et seulement ceux-là : les autres ne lui sont jamais envoyés ;
  - **les lignes** qu'elle lit, par des filtres simples sur les champs (les articles actifs, un seul catalogue, un pays, depuis une date) ;
  - **le mode** : une copie gardée chez elle, rafraîchie à un rythme donné, ou une lecture directe au moment où elle en a besoin.
- **Le manifeste de l'application** (`config/donnees.txt`, dans son dépôt) écrit ce dont son code a besoin, parce que ses écrans en dépendent :

```text
# Ce que Snow Certif lit de l'application Données
modèle: catalogue | champs: item_id, name, catalogue, owner_login, active | lignes: active = oui | copie: chaque jour
modèle: personnes | champs: login, name, email | copie: chaque jour
```

- **L'application Données le reçoit comme une demande** : l'abonnement apparaît sur son écran, « demandé par Snow Certif », et ne s'ouvre qu'une fois accepté (le jeton de l'application ne lit rien avant). Un champ sensible demandé se voit à l'acceptation. Un abonnement accepté dans un environnement ne l'est pas d'office dans le suivant.
- **Un champ hors de l'abonnement est refusé** : l'API ne rend que les champs et les lignes acceptés, même si l'application en demande plus.
- **L'abonnement change avec l'application** : une nouvelle version qui lit un champ de plus envoie une demande de plus ; un champ qu'elle ne lit plus sort de son abonnement.

- **La librairie embarquée se réduit à un client** : lire un modèle par l'API, en garder une copie dans la base de l'application, dire de quand elle date. Plus de lecteur, plus de correspondance, plus de chargement dans l'application.
- **L'application continue sans l'application Données.** Elle travaille sur sa dernière copie et dit de quand elle date ; elle ne s'arrête jamais parce que l'application Données ne répond pas.
- **Le contrat ne change pas pour les écrans** : ils lisent déjà le modèle, pas les sources (le catalogue de Snow Certif lit `catalogue`). Passer du chargement local à l'abonnement ne change que d'où viennent les lignes.
- **Sur le poste de développement et en démonstration**, chaque modèle a ses lignes inventées, tirées des exemples de ses déclarations : une application se lance et se montre sans l'application Données.

# Le portail

Le menu Données du hub montre ce que l'application Données sait, **sans aucune donnée réelle** : univers, sources, modèles et leurs liens, applications abonnées, fraîcheur, scores de qualité, propriétaires et modèles certifiés. Il le lit comme il lit le monitoring : une fiche de l'application Données, en noms et en nombres seulement. La page Sources déclarées, aujourd'hui relevée dans chaque dépôt, se relève alors dans l'application Données.

# Ce qui ne bouge pas

- Aucune vraie valeur ni aucun vrai nom de colonne dans un dépôt ou une livraison.
- Aucun secret en clair : ni dans un dépôt, ni dans une livraison, ni à l'écran, ni dans un journal.
- Rien ne part hors de la banque.

# La bascule

Snow Certif et TPRM chargent aujourd'hui leurs sources eux-mêmes, avec la copie de `bnp-data`. Ils gardent ce chargement tant que le modèle qu'ils lisent n'est pas publié par l'application Données, puis passent à l'abonnement, un modèle à la fois.

1. **Le catalogue utilisateur de Snow Certif**, premier modèle publié : deux sources, deux exports déposés d'un coup, un rapprochement déjà écrit.
2. **Les autres sources de Snow Certif** (personnes, ServiceNow).
3. **Le Tiers de TPRM** : la liste du métier, PWise, OSR, Risk 360 et APM ; le vrai cas de rapprochement et de priorité.
4. **HC Monitoring et Workforce Report** : une application qui publie pour une autre.

# Les lots proposés

1. **L'application** : le dépôt, le socle et le kit, les rôles, le moteur de `bnp-data` repris, les sources et le modèle du catalogue utilisateur, le dépôt groupé avec reconnaissance des fichiers, la reconnaissance d'une source inconnue par le modèle de la banque, l'ajout d'une source depuis l'écran (charger ou définir), sa définition et sa liaison propre à l'environnement avec leurs réglages par genre d'accès, l'historique des chargements.
2. **La publication** : l'API des modèles, les jetons, les abonnements (champs, lignes, mode) demandés par le manifeste et acceptés dans l'application Données, le client embarqué, l'abonnement de Snow Certif au catalogue utilisateur.
3. **La qualité** : les règles et leurs six dimensions, les refus consultables, les scores par univers, les anomalies et leur gestionnaire, la fraîcheur attendue et réelle.
4. **L'usage et le portail** : qui lit quoi, le lignage, l'audit, la fiche lue par le hub.
5. **La gouvernance** : l'accueil par univers, propriétaires, gestionnaires, classification, glossaire, certification des modèles, politiques ; les liens entre modèles et leur découverte dans les données.
6. **Les chargements planifiés** : API, base, dossier partagé, selon ce que la banque ouvre.
7. **Le Tiers de TPRM**, puis **les modèles publiés par une application**.

Les lots 1 et 2 suffisent pour qu'un export ne se charge plus qu'une fois et que Snow Certif le lise.

# Ce qui reste à trancher

- **Le dépôt** : `bnp-data` devient l'application (le moteur y est déjà), ou un dépôt nouveau, `bnp-data` gardant le seul client.
- **Qui charge et qui corrige** : le tech admin, ou un rôle de gestionnaire de données propre à l'application Données, par source ou pour toutes.
- **Le port et la base** de l'application sur le serveur de la banque, et la place qu'il faut pour garder les copies.
- **À quel rythme une application relit un modèle** : à chaque chargement de l'application Données (elle prévient), ou à un rythme fixe (l'application demande).
- **Ce que la banque ouvre** : l'API de ServiceNow, une base en lecture, un dossier partagé où arrivent les exports, ou des exports à la main seulement.
- **Qui, à la banque, est propriétaire** des données ServiceNow, TPRM, PWise et Risk 360 : rien ne s'écrit sans nom donné.
- **Où garde-t-on les secrets** : chiffrés dans la base de l'application Données (proposé ici, tout se règle à l'écran), ou seulement dans le fichier de réglages du serveur (la liaison nomme la variable), ou dans un coffre de la banque s'il y en a un que l'application peut lire.
- **Qui peut ajouter ou modifier une source** depuis l'écran : le tech admin seulement, ou aussi un gestionnaire de données ; et si une source nouvelle doit être approuvée par le propriétaire de la donnée avant son premier chargement.
- **Les sources dont aucune valeur ne va au modèle** : pour une source très sensible, le modèle ne reçoit que les titres et le profil, sans ligne du fichier. Qui le décide, et pour quelles sources.
- **Les univers et leurs propriétaires** : la liste des univers de la banque, et qui, pour chacun, décide (certification, accès). Sans propriétaire nommé, rien ne se certifie.
- **Le seuil de qualité d'un modèle certifié**, et combien de temps il doit tenir.
- **La langue des écrans** : en anglais comme les autres applications de la banque (la maquette l'est), ou en français.
- **Les volumes** : combien de lignes par source, pour savoir si une lecture entière suffit ou s'il faut ne lire que ce qui a changé.
