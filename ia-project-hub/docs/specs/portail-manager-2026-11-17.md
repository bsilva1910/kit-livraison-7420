---
titre: Le Portail Manager et le concentrateur des tâches
date: 2026-11-17
contexte: proposition écrite le 17/11/2026 à la demande de Bruno, après la maquette du même jour (canevas de design, deux écrans, données inventées) ; aucune exigence n'en découle encore
---

# Ce qu'on veut

Bruno, le 17/11/2026 : « un manager, il a X applis pour faire des choses », avec des rappels différents dans chacune. Il valide les mouvements de son équipe dans HC Monitoring, remplit GovCo, certifie ses services dans Snow Certif, évalue ses prestataires dans TPRM, approuve des droits dans MyIM et des formations dans MyHR.

Ce qu'il demande : « qu'un manager, quand il se connecte le matin, son premier réflexe, ce soit de se connecter sur ce portail », pour y lire ce qu'il a à faire aujourd'hui, cette semaine, et les échéances qui arrivent.

Trois principes en sortent :

- **Le portail concentre, il ne remplace pas.** Chaque action se traite dans son application ; le portail dit qu'elle existe, pour quand, et y mène d'un clic. Bruno : « ce n'est pas le fait d'avoir plusieurs outils, c'est d'avoir une concentration des choses à faire dans un seul et même endroit ».
- **Toutes les applications y contribuent, de la même façon.** Bruno : « by design dans toutes les applications ». Ce qu'une application doit écrire tient en une fonction.
- **Un écran qui ne fait pas peur.** Bruno : « j'ai peur que d'avoir un grand listing directement, ça puisse faire peur ». L'écran s'ouvre sur une vue d'ensemble ; la liste ne vient qu'à la demande.

# L'écran, sur deux niveaux

La maquette du 17/11/2026 (canevas de design « Portail Manager ») le montre ; cette partie la reprend.

## Niveau 1 : la vue d'ensemble

- **Une phrase** dit la journée : combien d'actions aujourd'hui, combien en retard, combien d'ici la fin de la semaine.
- **Quatre tuiles** : En retard, Aujourd'hui, D'ici vendredi, Plus tard, chacune avec son nombre. Une tuile ouvre la liste de ses actions.
- **« À traiter en premier »** : seulement les actions en retard et les actions prioritaires du jour, chacune avec son bouton Ouvrir. Jamais plus de quelques lignes.
- **« Par application »** : une carte par application, avec son nombre d'actions, ce qui est en retard ou pour aujourd'hui, et sa prochaine échéance. Une carte ouvre la liste de cette application.
- **À côté** : la charge de la semaine jour par jour, les prochaines échéances après cette semaine, et l'état de chaque source (à jour, ou de quand date sa dernière lecture).

La vue d'ensemble garde la même taille quel que soit le nombre d'actions : avec dix sources de plus, les chiffres montent, la page ne s'allonge que d'une carte par application.

## Niveau 2 : la liste

- **On y entre** par une tuile, par une carte d'application ou par « Voir toutes les actions » ; elle s'ouvre déjà filtrée sur ce choix.
- **Chaque ligne** : l'application, le titre, le détail, le type (validation, à remplir, certification, revue, formation), l'échéance, la mention Prioritaire, et le bouton Ouvrir qui mène à l'écran de l'application.
- **Organiser** : recherche, filtre par application, regroupement par échéance, par application ou par type, tri par échéance, priorité ou application.
- **Épingler** : une action épinglée remonte en tête, dans un groupe à part.
- **Revenir** : un bouton ramène à la vue d'ensemble.

## L'écran Échéances

Un calendrier des cinq prochaines semaines, du lundi au vendredi, chaque action à sa date et à la couleur de son application ; ce qui est en retard depuis avant la période est rappelé au-dessus.

# Le concentrateur

Bruno, le 17/11/2026 : « il faut bien penser le concentrateur pour que tous les projets puissent y contribuer », « soit en déposant des fichiers, soit via une API unique », « performant, facile ».

## Une copie des tâches ouvertes, pas une lecture à l'affichage

La première idée était de ne rien stocker : à chaque affichage, le portail aurait interrogé toutes les applications. Elle ne tient pas, pour trois raisons :

- **La vitesse.** Le manager attendrait la plus lente des applications à chaque ouverture, et jusqu'au délai maximal dès qu'une seule ne répond pas.
- **Les outils sans API.** MyIM et MyHR ne répondront pas à une question posée à l'affichage : leurs tâches arriveront par un fichier déposé ou un export planifié.
- **Les pannes.** Une application arrêtée ferait disparaître ses tâches de l'écran, sans que rien ne soit fait.

Le concentrateur garde donc **une copie des tâches ouvertes de chaque source**, avec la date de sa dernière lecture. C'est le principe de l'application Données, appliqué aux tâches : une copie, et sa fraîcheur toujours dite.

- **L'application reste la seule à faire foi.** Le concentrateur ne décide de rien, ne valide rien, et ne modifie jamais une tâche.
- **L'écran lit la copie** : il s'affiche aussitôt, que les applications répondent ou non.
- **La fraîcheur se voit** : chaque source dit de quand date sa copie ; une source qui n'a pas été lue depuis plus longtemps que prévu est signalée, et ses tâches restent affichées avec cette date.

## Ce qu'est une tâche : le contrat

Une tâche est une chose qu'une personne doit faire dans une application. Elle a la même forme quelle que soit la source.

| Champ | Ce qu'il dit | Obligatoire |
|---|---|---|
| `key` | l'identifiant de la tâche dans sa source, stable d'une lecture à l'autre | oui |
| `title` | ce qu'il y a à faire, en une phrase qui commence par un verbe | oui |
| `assignees` | les UID des personnes qui doivent le faire, tels que le SSO les donne | oui |
| `kind` | le type : validation, à remplir, certification, revue, formation, autre | oui |
| `detail` | une précision d'une ligne | non |
| `due` | la date d'échéance, au jour près | non |
| `priority` | normale ou haute | non |
| `count` | le nombre d'éléments que la tâche regroupe | non |
| `path` | le chemin de l'écran où la traiter, dans l'application | non |
| `since` | depuis quand la tâche existe | non |

- **Une tâche par chose à faire, pas par ligne.** Quarante mouvements à valider font une tâche « Valider 40 mouvements » avec `count` à 40, pas quarante tâches. C'est l'application qui regroupe : elle seule sait ce qui se traite d'un geste.
- **Toujours des UID.** Une application qui donne une tâche « au manager de l'équipe » la résout elle-même en UID avant de la publier (plus bas, « Qui est manager de qui »). Le concentrateur ne connaît que des personnes.
- **Aucune donnée métier.** Un titre et un détail disent quoi faire, jamais le contenu : ni montant, ni nom de prestataire, ni nom de collaborateur. Le manager lit le détail dans l'application.
- **Le lien direct** est l'adresse de l'application dans cet environnement, que le concentrateur connaît, suivie du `path` de la tâche. Une application ne publie donc jamais sa propre adresse.

## Un instantané complet, jamais un delta

Chaque source remet **la liste entière de ses tâches ouvertes**, pour toutes les personnes, à chaque lecture.

```json
{
  "schema": 1,
  "kind": "tasks",
  "app": "govco",
  "at": "2026-11-17T08:42:00",
  "tasks": [
    {"key": "kpi-2026-11-team-12", "title": "Fill in your November KPIs", "kind": "fill", "assignees": ["a12345"], "due": "2026-11-17", "priority": "high", "count": 4, "path": "/my-kpis"}
  ]
}
```

- **Une tâche qui n'est plus dans l'instantané est faite.** Le concentrateur note sa date de clôture et la retire de l'écran. L'application n'a rien à signaler : ni « tâche créée », ni « tâche terminée », ni file de messages.
- **Rien ne se désynchronise.** Une lecture manquée se rattrape toute seule à la suivante ; un instantané remplace tout ou ne change rien, comme un chargement de l'application Données.
- **Un instantané vide est une réponse** : la source n'a plus rien d'ouvert. Une source qui ne répond pas n'est pas un instantané vide : sa copie précédente reste.
- **Un garde-fou** : un instantané qui ferme d'un coup la plus grande partie des tâches d'une source est gardé, mais signalé au tech admin.

## Trois façons d'y contribuer, un seul format

- **Une application du socle est lue par le concentrateur.** Elle sert son instantané à une adresse fixe, `/tasks/export`, protégée par le jeton partagé du serveur ; le concentrateur vient le lire à un rythme court (une minute proposée). L'application n'a aucune adresse à connaître ni aucun réglage à ajouter.
- **L'API unique, pour ce qui pousse.** Un outil qui ne peut pas être lu remet son instantané au concentrateur : `PUT /api/sources/<code>/tasks`, avec le jeton de cette source. Même document, même effet.
- **Le fichier déposé, pour ce qui n'a pas d'API.** Un export de MyIM ou de MyHR, en JSON au format de l'instantané ou en CSV (une ligne par tâche, les colonnes du contrat), déposé à l'écran par le tech admin ou posé dans un dossier que le concentrateur relit. Un fichier déposé se lit comme un instantané.

Les trois voies arrivent au même endroit : un instantané validé, puis la copie remplacée.

- **Chaque source se déclare à l'écran du concentrateur**, par le tech admin : son code, son nom, sa couleur, sa voie (lue, poussée, fichier), son adresse pour une source lue, la fraîcheur attendue. Rien dans un fichier de réglages.
- **Un instantané mal formé est refusé en entier**, avec sa raison ; la copie précédente reste. Une tâche sans personne, sans titre ou sans identifiant fait refuser l'instantané : l'erreur se voit à la source, pas chez le manager.
- **Chaque lecture garde sa trace** : quand, par quelle voie, combien de tâches lues, ouvertes, fermées, ou la raison du refus.

## By design dans chaque application

Le socle `bnp-shared` porte le contrat (module `tasks`) : la forme d'une tâche, l'instantané, sa validation et sa lecture à distance. Une application écrit **une fonction** qui rend ses tâches ouvertes, et **une route** qui la sert.

```python
from bnp_shared import tasks


def open_tasks(session) -> list[tasks.Task]:
    return [
        tasks.Task(
            key="kpi-2026-11-team-%d" % team.id,
            title="Fill in your November KPIs",
            kind=tasks.FILL,
            assignees=[team.manager_uid],
            due=date(2026, 11, 17),
            count=4,
            path="/my-kpis",
        )
        for team in teams_with_missing_kpis(session)
    ]


@app.get("/tasks/export")
def export(request: Request) -> JSONResponse:
    if not tasks.allowed(settings, request.headers):
        raise HTTPException(status_code=403)
    return JSONResponse(tasks.snapshot(settings, open_tasks(session), clock.now()))
```

- **La même fonction sert l'application elle-même** : son propre écran « ce que j'ai à faire » et ses rappels lisent `open_tasks`, pour que le portail et l'application ne disent jamais deux choses différentes.
- **Une application sans tâche ne fait rien** : pas de route, pas de source déclarée.
- **Un prototype y contribue comme une implémentation** : il sert le même document, sans le socle.
- **La liste d'exigences de chaque application** gagne une exigence : « publier mes tâches ouvertes au Portail Manager », prouvée par un test qui lit `/tasks/export`.

## La performance

- **L'écran ne lit que la base du concentrateur** : une requête par personne, indexée sur l'UID. Aucun appel à une application pendant l'affichage.
- **Les lectures se font en arrière-plan**, toutes les sources ensemble, chacune avec un délai court ; une source lente ne retarde pas les autres.
- **Une lecture qui ne change rien n'écrit rien** : l'instantané est comparé à son empreinte précédente.
- **Les volumes sont petits** : des tâches ouvertes regroupées, quelques milliers de lignes par source au plus.

## La sécurité

- **Qui fait quoi est une donnée nominative.** `/tasks/export` n'est pas ouvert comme la fiche `/health/info` : il demande le jeton partagé du serveur, celui du monitoring, que chaque application a déjà.
- **Un manager ne voit que ses tâches** : le portail filtre sur l'UID que donne le SSO, jamais sur un paramètre de la page.
- **Le tech admin ne voit pas les tâches des autres** : ses écrans montrent les sources, leurs lectures et leurs nombres, pas le contenu. Le View as du serveur de dev reste, sur des personnes inventées.
- **Le jeton d'une source poussée** n'est gardé qu'en empreinte, comme les jetons de l'application Données.
- **Rien ne part hors de la banque**, et aucun secret n'entre dans un instantané.

# Qui est manager de qui

Bruno, le 17/11/2026 : « les données doivent venir de notre portail data qui définira l'organisation et les managers », HC Monitoring et GovCo s'appuyant dessus eux aussi.

- **L'organisation est un modèle de l'application Données** : les équipes, leur rattachement, leur manager, les personnes et leur UID. Un seul endroit le définit.
- **Chaque application s'y abonne** pour résoudre « le manager de cette équipe » en UID avant de publier ses tâches. Deux applications donnent donc la même personne pour la même équipe.
- **Le portail s'y abonne aussi**, pour le nom affiché, l'équipe, et plus tard les délégations (un adjoint qui voit les tâches du manager absent).
- **Tant que le modèle n'est pas publié**, chaque application publie les UID qu'elle connaît déjà ; le contrat ne change pas le jour où elles passent au modèle.

Le contrat est **par personne, pas par rôle** : un PO qui a des exigences à valider dans le hub, un propriétaire de service, un acheteur ont eux aussi des tâches. Le portail s'appelle Portail Manager parce que le manager en est le premier public ; il sert toute personne qui a quelque chose à faire.

# Ce que le manager règle pour lui

Ces réglages vivent dans le portail, par personne et par tâche ; ils ne reviennent jamais vers l'application.

- **Épingler** une tâche.
- **Reporter** une tâche à un autre jour : elle sort de « Aujourd'hui » jusqu'à cette date, son échéance réelle reste affichée. Une tâche en retard ne se reporte pas au-delà d'une semaine.
- **Ses préférences d'écran** : regroupement, tri, densité, colonne de droite.

Une tâche fermée par sa source emporte ses réglages.

# Les outils hors de l'écosystème

MyIM et MyHR ne sont pas des applications du socle. Bruno : « même s'il doit ouvrir encore MyIM et MyHR, ce n'est pas très grave, l'important c'est qu'il ait la notif de ce qu'il a à faire dedans ».

- **Leurs tâches entrent par un fichier ou par l'API**, au même format ; le bouton Ouvrir mène à l'outil.
- **Ce qu'on peut en obtenir** (un export planifié, une API, un envoi par e-mail) reste à voir avec leurs équipes.
- **Leur fraîcheur sera moins bonne** que celle des applications : l'écran le dit, source par source.

# Les rappels

Unifier les rappels est la suite naturelle : un seul message le matin, à la place d'un rappel par application. Il attend le canal de la banque (Teams ou e-mail), qui manque aussi au hub. La première version n'envoie rien : elle est l'endroit où l'on vient lire.

# L'application

Une application comme les autres : FastAPI sur le socle `bnp-shared`, le kit UI, sa base, son conteneur, ses livraisons, ses exigences, son prototype d'abord. Le concentrateur en est un module, pas un service à part : un seul déploiement, et une séparation nette dans le code pour le sortir un jour si d'autres écrans que le portail le lisent.

- **Deux rôles** : toute personne reconnue par le SSO voit ses tâches ; le tech admin déclare les sources et lit leur état.
- **Sur le poste de développement et en démonstration** : des sources et des tâches inventées, pour se lancer sans aucune autre application.
- **Dans le hub** : un projet comme les autres, et une ligne du monitoring.

# Les lots proposés

1. **Le contrat** : le module `tasks` du socle (tâche, instantané, validation, lecture à distance), publié dans une nouvelle version de `bnp-shared`.
2. **Le concentrateur** : les sources déclarées à l'écran, la lecture en arrière-plan, le dépôt d'un fichier, l'API unique, la copie et sa fraîcheur, la trace de chaque lecture.
3. **Le portail** : la vue d'ensemble, la liste, les échéances, les épingles, sur des sources inventées.
4. **Deux applications pilotes** : HC Monitoring et GovCo publient leurs tâches ; le portail les lit sur le serveur de dev.
5. **Les autres applications** : Snow Certif, TPRM, le hub (les exigences à valider d'un PO).
6. **Les outils externes** : MyIM et MyHR par fichier, selon ce que leurs équipes ouvrent.
7. **L'organisation** : le modèle publié par l'application Données, les délégations.
8. **Les rappels**, quand le canal existe.

Les lots 1 à 3 donnent une première version déployable ; le lot 4 la rend utile.

# Ce qui reste à trancher

- **Le jeton** : `/tasks/export` protégé par le jeton du monitoring, que chaque application a déjà (proposé ici, aucun réglage à ajouter), ou par un jeton propre aux tâches.
- **Le nom et le port** : le dépôt (`manager-portal` proposé), le nom affiché, le port sur le serveur de la banque.
- **Le rythme de lecture** : une minute proposée ; plus court si un manager doit voir sa tâche disparaître dès qu'il l'a faite.
- **Voir disparaître aussitôt** : au retour de l'application, le portail peut relire tout de suite la source d'où l'on vient. À décider selon le rythme retenu.
- **La langue des titres** : en anglais comme les applications, ou dans les deux langues (un `title` par langue dans le contrat).
- **Les types de tâche** : la liste proposée (validation, à remplir, certification, revue, formation, autre) est-elle la bonne pour la banque.
- **Ce qu'est « prioritaire »** : décidé par l'application (proposé ici), ou calculé par le portail d'après le retard.
- **Les délégations** : qui voit les tâches d'un manager absent, et où cela se déclare (l'application Données, ou le portail).
- **Les tâches fermées** : combien de temps le concentrateur garde leur trace, et si le manager voit « ce que j'ai fait cette semaine ».
- **MyIM et MyHR** : ce que leurs équipes peuvent fournir, et à quel rythme.
- **Le modèle Organisation** : qui, à la banque, en est propriétaire, et de quelle source il vient.
