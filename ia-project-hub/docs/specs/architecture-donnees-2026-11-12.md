---
titre: L'architecture des données et le dictionnaire de données
date: 2026-11-12
contexte: proposition d'architecture, à relire avec Bruno avant tout développement ; aucune exigence n'en découle encore
---

# À quoi sert ce document

Bruno veut deux choses qui se tiennent. D'abord un **dictionnaire de données** dans le hub, dans l'esprit des outils de gouvernance de la donnée : quelles données existent, d'où elles viennent, comment elles se croisent, quelles règles s'y appliquent, qui en répond. Ensuite des **modules réutilisables** : quand un nouveau projet a besoin des incidents ServiceNow ou des contrats PWise, il reprend ce qui existe au lieu de tout redécouvrir.

L'organisation voulue a trois couches :

- **technique** : comment on lit une source (SQL Server, PostgreSQL, Oracle, Sybase, SharePoint, S3, Excel, API). Elle doit pouvoir changer (un export Excel aujourd'hui, une API dans six mois) sans que rien d'autre ne bouge ;
- **applicative** : ce que veut dire la donnée d'une application. Les jeux de données usuels et les requêtes usuelles, pour que deux projets qui lisent les incidents en aient les mêmes informations, avec un niveau de base et la possibilité d'aller chercher plus autour ;
- **métier** : la donnée telle qu'un utilisateur la cherche, consolidée depuis plusieurs applications. Une information TPRM vient de la liste du métier, de PWise et de Risk 360, et l'utilisateur n'a pas à le savoir.

Ce document propose comment l'implémenter. Il ne décide rien seul : la dernière partie liste ce qui reste à trancher.

# Ce qui existe déjà

On ne part pas de rien. Deux applications, TPRM Platform et Snow Certif, ont déjà le même chemin d'une donnée, écrit dans leur `docs/SOURCES.md` :

```
lecteur          ->  déclaration         ->  correspondance          ->  table tampon
où lire              ce que contient          comment la banque           le seul contrat
(file:, api:, db:)   une ligne (SCHEMA)        nomme les colonnes          avec les écrans
```

- **Le lecteur** se règle dans le `.env` (`<CODE>_SOURCE=file:...`, `api:...`, `db:<NOM>#schema.table`). Il ne comprend rien aux données.
- **La déclaration** (`config/sources/<code>.txt`) donne le nom normalisé, le type, le rôle et le sens de chaque colonne, avec des valeurs inventées. Elle part dans les livraisons, sans aucun vrai nom ni aucune vraie valeur.
- **La correspondance** (`config/columns/<code>.txt`) relie les vraies colonnes aux noms normalisés. Elle reste sur le poste et n'est jamais livrée.
- **La table tampon** est le seul contrat entre la collecte et les écrans.

Le socle `bnp-shared` a, de son côté, les interfaces `FileStore` (partage réseau, S3, SharePoint) et `Database` / `WritableDatabase` (SQL Server, PostgreSQL) : l'application code contre l'interface, une seule ligne choisit l'implémentation.

Ce qui manque : la même déclaration est réécrite d'un projet à l'autre (TPRM a `pwise_contracts`, un futur projet qui lirait PWise la referait) ; aucune couche ne consolide plusieurs sources en une donnée métier ; et rien ne montre l'ensemble. **Ce document généralise le chemin qui marche déjà ; il n'en invente pas un autre.**

# Les trois couches

## Couche technique : la source

Une **source** est un endroit où lire, avec le moyen de le lire. Elle rend des lignes brutes, dans les noms de colonnes de la banque, et ne sait rien de leur sens.

- Le code des lecteurs vit dans `bnp-shared`, à côté de `FileStore` et `Database`. Il s'y ajoute une interface `Rows` (lire des enregistrements) et ses implémentations : une table ou une requête d'une base, une feuille Excel ou un CSV posé sur un `FileStore`, une liste SharePoint, une API qui rend une liste JSON. Les lecteurs que TPRM et Snow Certif ont écrits chacun pour soi y remontent.
- Le **réglage** (quel lecteur, quelle adresse, quel compte) reste là où il est aujourd'hui : dans le `.env` du poste ou du serveur. Il n'entre jamais dans un dépôt.
- Oracle et Sybase s'ajoutent comme les autres bases, le jour où un projet en a besoin.

## Couche applicative : le jeu de données

Un **jeu** décrit une donnée d'une application, une fois pour toutes : `servicenow.incidents`, `pwise.contrats`, `risk360.risques`, `tprm.fournisseurs`.

- **Son schéma**, dans la forme de la déclaration actuelle : nom normalisé, type, rôle, sens, valeurs inventées, plus la clé.
- **Deux niveaux.** Le **socle** : les champs que tout projet reçoit, toujours les mêmes, toujours remplis de la même façon. Les **extensions** : des groupes de champs ou de lignes liées qu'un projet demande en plus, par leur nom (`taches`, `ci`, `historique_affectation` pour les incidents).
- **Ses requêtes usuelles**, nommées : les incidents ouverts de priorité 1 ou 2, ceux d'un groupe sur 90 jours. Un projet qui en a besoin prend la requête du jeu au lieu d'écrire la sienne.
- **Ses règles** : qualité (une clé toujours remplie et unique, une date qui en est une, un code pays ISO), et ce que l'écran Data quality de TPRM sait déjà corriger.
- **Sa liaison** à une source : quelle source l'alimente aujourd'hui, avec sa correspondance de colonnes. C'est la seule partie qui change quand on passe d'Excel à une API.

## Couche métier : l'objet métier

Un **objet métier** est ce qu'un utilisateur cherche, quelle que soit l'application qui le tient : le **Tiers** de TPRM, l'**Incident**, la **Personne**.

- **Ses attributs**, et pour chacun le jeu qui le fournit (le nom du tiers vient de la liste du métier, ses contrats de PWise, ses risques de Risk 360).
- **Ses clés de rapprochement** : quel identifiant relie une fiche de la liste, un contrat PWise et un risque Risk 360. Une ligne qu'aucune clé ne rapproche est montrée comme telle, jamais devinée.
- **Sa règle de priorité**, attribut par attribut, quand deux sources disent des choses différentes : laquelle fait foi, et ce qu'on montre de l'écart.
- **Ses règles métier**, écrites en phrases (un tiers critique a un contrat en vigueur), et celles qui se vérifient automatiquement.

Un objet qui ne vient que d'une application (l'Incident, de ServiceNow seul) reprend son jeu tel quel : la couche métier y est triviale, mais elle existe, pour qu'un deuxième outil d'incidents s'ajoute sans rien casser.

# Où vit chaque chose

## Un catalogue, et chaque projet n'en prend que sa part

Recopier tout le catalogue dans chaque application, comme on recopie `bnp-shared`, ferait embarquer à TPRM les incidents ServiceNow, et à Snow Certif les contrats PWise. **Chaque projet n'embarque que ce qu'il utilise.**

- **Le catalogue** est un dépôt à part, `bnp-data`, qui ne contient **que des déclarations** (texte, sans aucune vraie valeur ni aucun vrai nom de colonne) : un dossier par application pour les jeux, un dossier pour les objets métier. Il ne contient ni code de lecteur (il est dans `bnp-shared`) ni réglage (il est dans le `.env`).
- **Le manifeste d'un projet**, `config/donnees.txt`, liste ce qu'il utilise, extensions comprises :

```text
# Ce que TPRM Platform lit du catalogue bnp-data
objet: tprm.tiers
jeu: pwise.contrats +echeances
jeu: risk360.risques
```

- **La copie** (`python -m bnp_data.sync <projet>`, comme `bnp_shared.sync`) ne pose dans le projet que les déclarations nommées, plus celles dont elles dépendent : un objet métier tire ses jeux, un jeu demandé avec une extension tire les champs de cette extension et rien d'autre. Un jeu que le projet a cessé d'utiliser est retiré à la copie suivante.
- La copie est figée, comme celle du socle : un projet ne change de version d'un jeu que quand on relance la copie. Le hub montre la version embarquée par chaque projet, comme il le fait pour `bnp-shared`.

Le manifeste sert aussi au dictionnaire : c'est par lui que le hub sait **qui consomme quoi**.

## Ce qui ne bouge pas

- Les **correspondances** des vraies colonnes restent sur le poste ou le serveur, ignorées par git, jamais livrées, comme aujourd'hui (`config/columns/`).
- Les **réglages** des lecteurs (adresses, comptes, mots de passe) restent dans le `.env`.
- Les **tables tampon** restent dans la base de chaque application : le catalogue décrit la donnée, il ne la stocke pas, et le hub ne lit aucune donnée réelle.

## Faire évoluer un jeu sans casser les projets

La même règle que les migrations du hub : **un jeu n'ajoute que.** Un champ du socle ne disparaît pas et ne change pas de sens. Ce qui se retire ou change de sens fait une nouvelle version du jeu (`servicenow.incidents@2`), et l'ancienne reste tant qu'un manifeste la nomme. Un test du catalogue le vérifie, comme `tests/test_schema.py` pour les migrations.

# Changer de source sans rien toucher d'autre

Le cas posé par Bruno : les contrats arrivent aujourd'hui par un export Excel, une API PWise devient disponible.

1. On règle le lecteur de la source sur l'API dans le `.env` (`api:https://...`).
2. On écrit la correspondance entre les champs de l'API et les noms normalisés du jeu (l'écran de contrôle de TPRM le fait déjà, et il remonterait dans le socle commun).
3. Le **test de contrat** lit un échantillon et vérifie que la source rend bien le schéma du jeu : la clé, les champs du socle, leurs types. Rouge, rien ne bascule.

Le jeu, l'objet métier, les écrans et les autres projets ne changent pas. Le dictionnaire montre la nouvelle source, et depuis quand.

# Temps réel ou copie, et la fraîcheur de la donnée

Bruno, le 12/11/2026 : savoir quand la donnée a été rafraîchie, et si on la lit en temps réel ou dans une copie.

- **Un jeu peut avoir plusieurs liaisons, une par mode d'accès.** En **direct**, la donnée est lue au moment où on la demande (une API, une base interrogée sur place). En **copie**, elle est recopiée à un rythme donné dans une base, et on lit la copie. Les deux liaisons d'un même jeu peuvent passer par des sources différentes : l'API pour le temps réel, une base recopiée chaque nuit pour le reste. Elles rendent le même schéma, et le même test de contrat le vérifie.
- **Le projet choisit son mode** dans son manifeste (`jeu: servicenow.incidents direct`, ou `copie` par défaut). Le dictionnaire montre, pour chaque jeu, qui le lit en direct et qui le lit en copie.
- **La fraîcheur attendue est déclarée** avec la liaison en copie : chaque jour avant une heure donnée, chaque semaine, à chaque dépôt d'un fichier.
- **La fraîcheur réelle est relevée.** Chaque application tient déjà l'historique de ses chargements (le Load history de TPRM : quand, combien de lignes, combien de refus). Elle le donne, en nombres seulement, dans la fiche que le monitoring lit déjà (`/health/details`) : pour chaque jeu, le dernier rafraîchissement réussi, son résultat et le mode. Le hub montre « rafraîchi le ... » par jeu, par projet et par environnement, et signale une copie en retard sur sa fraîcheur attendue. Le hub ne lit toujours aucune donnée.

# L'audit des liaisons et des correspondances

Qui a défini la correspondance initiale d'une source, qui l'a changée, quand une source a été remplacée par une autre : c'est l'historique d'une donnée, et il doit se lire.

- **Ce qui est dans un dépôt** (jeux, objets métier, manifestes) a son historique dans git : le hub le relève, comme il relève déjà la date de chaque exigence.
- **Ce qui reste sur le poste ou le serveur** (le réglage d'un lecteur, la correspondance des vraies colonnes) a son historique dans l'application qui l'utilise. TPRM inscrit déjà l'écriture des correspondances à son journal. Ce journal remonte au hub sans aucun vrai nom de colonne : « correspondance de `pwise.contrats` changée le ... par ..., 3 colonnes », « liaison passée de fichier à API le ... ».
- La fiche d'un jeu dans le hub montre cet historique, du plus récent au plus ancien, avec la personne et la date.

# Une application qui produit une donnée officielle

Bruno, le 12/11/2026 : HC Monitoring lit les Actuals de Clarity, et ce qu'il produit devient à son tour une source officielle pour d'autres applications. Workforce Report se sert des données de sortie de HC Monitoring.

- **Ce qu'une application produit pour d'autres est un jeu du catalogue comme un autre**, déclaré de la même façon : schéma, socle, extensions, règles. Son **dépositaire** est l'application qui le produit, et son propriétaire celui de cette application côté métier.
- **L'application productrice s'engage sur le contrat.** Un test dans son dépôt vérifie que ce qu'elle publie rend le schéma déclaré, et la règle « un jeu n'ajoute que » la lie : elle ne peut pas retirer un champ dont un autre projet dépend. Le dictionnaire lui montre qui la lit avant qu'elle ne change quoi que ce soit.
- **L'application consommatrice le lit par la couche technique**, comme n'importe quelle source : l'API de l'application productrice en direct, ou une copie (un export, une base). Elle ne sait pas que la source est une autre application du portail, et n'a pas à le savoir.
- **Le lignage suit la chaîne** : Clarity, puis le traitement de HC Monitoring, puis le jeu qu'il publie, puis Workforce Report. Le jeu publié porte « dérivé de » ses jeux d'entrée. Un changement de Clarity montre ainsi tout ce qu'il touche, jusqu'au bout.

# Le module Données du hub

Une section à part du hub, avec son propre menu, **Données** (Data en anglais), à côté de Projets et Méthodologie (Bruno, 12/11/2026 : « cette gestion des données est essentielle »).

## Ce qu'elle montre

Comme le reste du portail, **rien n'y est saisi à la main pour la structure** : `tools/mesurer.py` relève le catalogue `bnp-data` (dans son dernier commit) et le manifeste de chaque projet, et `build.py` en fait les pages.

- **Les univers** (Tiers et contrats, Opérations IT, Personnes...) : les grandes familles, avec leurs objets métier.
- **La fiche d'un objet métier** : ses attributs, la source de chacun, les clés de rapprochement, la règle de priorité, les règles métier, les projets qui l'utilisent.
- **La fiche d'un jeu** : le socle et les extensions, champ par champ (type, rôle, sens, exemple inventé), les requêtes usuelles, les règles de qualité, la ou les sources qui l'alimentent, les projets qui l'embarquent et à quelle version.
- **La fiche d'une source** : son genre (base, fichier, liste SharePoint, API), jamais son adresse réelle, et les jeux qu'elle alimente.
- **Le lignage** : un schéma qui part d'un objet métier et descend jusqu'aux sources, ou part d'une source et remonte jusqu'aux projets touchés si elle change.
- **La recherche** sur tout : un mot trouve l'objet, le jeu, le champ ou le terme du glossaire.
- **Le glossaire** : la définition métier de chaque terme (un tiers, un contrat en vigueur, un incident majeur), liée aux champs qui le portent.

## Ce qui se saisit dans le hub : la gouvernance

Ce que le code ne peut pas dire se saisit sur le portail et vit dans la base du hub, par-dessus le relevé, comme les exigences modifiées par un PO :

- **qui en répond**, sur un objet métier ou un jeu : le **propriétaire** de la donnée (data owner, qui décide), le **gestionnaire** (data steward, qui tient la qualité et les définitions) et le **dépositaire** technique (l'équipe qui tient la source) ;
- **la classification** : niveau de confidentialité, données personnelles (et donc masquage, que `bnp-shared` sait déjà faire), durée de conservation ;
- **les définitions du glossaire** et les règles métier écrites en phrases.

Chaque changement garde qui et quand, comme l'historique d'une exigence. Un export rend ces saisies au format des déclarations, pour les reporter dans `bnp-data` ; une fois reportées et relevées, la saisie en base ne change plus rien.

Pour les droits, le plus simple d'abord : le tech admin et le propriétaire déclaré d'un objet ou d'un jeu le modifient, tout le monde le lit. Un rôle « gestionnaire de données » viendra s'il est utile.

## Ce que le module ne fait pas

- Il ne lit aucune donnée réelle : ni échantillon, ni comptage de lignes. Le hub décrit, les applications lisent.
- Il n'interroge pas les sources. Les tests de contrat tournent dans chaque application, sur le poste ou le serveur, et leur résultat remonte comme la santé d'une livraison.
- Pas de circuit d'approbation à plusieurs étapes au départ.

# Les pilotes

Bruno, le 12/11/2026 : commencer par ServiceNow, avec TPRM à traiter tout de suite aussi.

**1. ServiceNow.** Une seule application, déjà lue par Snow Certif (sa copie SQL Server de ServiceNow, en copie donc) et utile à d'autres projets d'exploitation. Il prouve la couche applicative et sa réutilisation : le même jeu, plusieurs projets, chacun avec ses extensions, et peut-être le premier cas d'un jeu lu en direct par l'un et en copie par l'autre. La couche métier y est triviale.

**2. TPRM Tiers, en même temps.** Le vrai cas de consolidation. TPRM déclare déjà `ms_list`, `pwise_contracts`, `osr_suppliers` et `tprm_assessments`, et lit Risk 360 et APM par du code. Ces déclarations deviennent des jeux du catalogue, et l'objet Tiers les rapproche. C'est là que les clés de rapprochement et la règle de priorité se testent pour de bon.

**3. HC Monitoring et Workforce Report.** Les Actuals de Clarity, aujourd'hui un fichier déposé à la main dans HC Monitoring (`docs/format-clarity.md`), deviennent un jeu officiel du catalogue. Ce que HC Monitoring en produit devient un jeu publié, lu par Workforce Report. C'est le cas de la chaîne d'une application à l'autre.

# Les lots proposés

1. **Le catalogue** : le dépôt `bnp-data`, le format des jeux et des objets, la copie sélective, le test « un jeu n'ajoute que ». Les déclarations de Snow Certif et de TPRM y entrent telles quelles.
2. **La couche technique dans le socle** : l'interface `Rows` et les lecteurs remontés de TPRM et Snow Certif dans `bnp-shared` ; le test de contrat.
3. **Le dictionnaire en lecture** dans le hub : univers, fiches, lignage, recherche, versions embarquées.
4. **La gouvernance** : propriétaires, gestionnaires, classification, glossaire, saisis sur le portail, avec historique et export.
5. **La consolidation** : l'objet Tiers de TPRM, clés de rapprochement et règle de priorité, dans l'application.
6. **La fraîcheur et l'audit** : le mode direct ou copie, la fraîcheur attendue et relevée, l'historique des liaisons et des correspondances, remontés par le monitoring.
7. **Les jeux publiés** : HC Monitoring publie, Workforce Report lit, le lignage suit la chaîne.

Les lots 1 à 3 suffisent pour montrer le dictionnaire avec des données de démonstration.

Déjà fait le 12/11/2026 : le menu **Données** du hub, avec cette architecture (vue d'ensemble et version complète) et l'inventaire des sources que les applications déclarent déjà (`config/sources/` de chacune), relevé dans leur dernier commit.

# Ce qui reste à trancher

- **`bnp-data` à part, ou dans `bnp-shared`.** Ce document le met à part : le socle est de la plomberie qui change peu, les définitions métier changent souvent et ne doivent pas faire une nouvelle version du socle.
- **Le format des déclarations** : garder la ligne `nom | type | rôle | sens | 5 valeurs` actuelle et lui ajouter les extensions et les requêtes, ou passer à un format plus riche. Garder l'actuel évite de réécrire ce qui marche et ce que le modèle de la banque sait déjà produire.
- **La consolidation s'exécute où** : dans chaque application qui utilise l'objet métier (ce document), ou dans un service commun qui la ferait une fois pour tous. Le service commun garantit mieux que tout le monde voit le même Tiers, mais c'est une application de plus à tenir et à déployer.
- **Les univers** : lesquels, et qui les nomme.
- **Qui, à la banque, est propriétaire** des données TPRM, PWise, Risk 360 et ServiceNow : à demander, rien ne s'écrit ici sans nom donné.
- **Comment on lit PWise et Risk 360** aujourd'hui (extraits, base, API), pour savoir quelles sources le pilote TPRM aura vraiment.
- **Comment HC Monitoring publie** ce que Workforce Report lit : une API de HC Monitoring, un export, ou une base partagée. Et quelles données exactement.
- **Qui, dans l'équipe, peut changer une liaison** ou une correspondance sur un serveur, et si ce changement doit être validé par le propriétaire de la donnée.