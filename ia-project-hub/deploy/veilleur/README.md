# Le veilleur des applications

Un script Python lancé par Jenkins, depuis un autre serveur, toutes les 5 minutes. Il contrôle le hub, puis chaque
application que le hub surveille, remet en route ce qui est tombé et prévient l'équipe dans Teams (plus tard : voir plus bas). Ce qu'il voit
s'affiche dans IA Hub, menu **Tech admin > Incidents**.

Python 3.8 ou plus, sans aucune librairie à installer : `veilleur.py` seul suffit.

## Ce qu'il fait à chaque passage

1. **Le hub d'abord** : `/health`. S'il répond, le hub donne la liste des applications, les maintenances et les
   livraisons en cours (`/health/flotte`, au jeton du monitoring). S'il ne répond pas, le veilleur reprend la dernière
   liste lue et contrôle quand même les autres.
2. **Chaque application** : `/health` ; un 503 se lit dans `/health/logs` (elle n'a pas démarré : la page de secours
   du socle répond à sa place) ; `/health/details` dit une vérification en erreur ; `/health/info` dit un
   `ENVIRONMENT=DEV` en prod ou en UAT.
3. **Pas de fausse alerte** : rien pendant une maintenance déclarée sur l'écran Incidents, une livraison demandée
   (`a-livrer.json`) ou faite il y a moins de 20 minutes, ni pendant les 3 premières minutes d'un conteneur.
4. **Remettre en route**, par SSH sur le serveur Docker de l'environnement : `docker start` (conteneur arrêté) ou
   `docker restart`, puis `docker compose up -d` dans le dossier du compose si ça ne suffit pas. Deux tentatives au
   plus par application en six heures, vingt minutes entre deux ; ensuite « intervention nécessaire ». **Jamais pour
   une application qui n'a pas démarré** : sa configuration ou sa base l'en empêche, le message donne ses logs.
   Le message dit aussi un disque plein à 90 % ou un conteneur tué faute de mémoire.
5. **Un serveur entier** : toutes ses applications injoignables et SSH qui ne passe pas = un seul incident « Serveur ».
6. **Teams** : voir plus bas.
7. **Au hub** : son passage et ses incidents (`/health/incidents`). Le hub tombé, ils attendent le passage suivant.

## Le rythme

| Quand | Passages | Une panne est confirmée |
|---|---|---|
| Du lundi au vendredi, 8 h - 20 h (Paris) | toutes les 5 minutes | dans le passage, après 3 essais à 20 s |
| La nuit et le week-end | toutes les 30 minutes, 15 si quelque chose est suspect | au 2e passage en échec de suite |

Jenkins le lance toutes les 5 minutes dans tous les cas : c'est le script qui saute les passages hors heures ouvrées.
Le lundi à 8 h, le récapitulatif du week-end part dans Teams, même quand rien n'est tombé : c'est la preuve que le
veilleur tourne. Sur l'écran Incidents, la tuile « Dernier passage du veilleur » passe en orange après 70 minutes sans
passage.

## Teams (pas encore)

**Pas branché pour l'instant** (25/11/2026) : le flux « Workflows » de la banque ne s'active pas. Sans les secrets
`TEAMS_EQUIPE_URL` et `TEAMS_COPIE_URL`, le veilleur ne prévient personne : tout se lit sur IA Hub > Incidents (et le
build Jenkins passe en UNSTABLE tant qu'un incident est ouvert). `--teams-essai` envoie un message d'essai seul.
Le jour où un flux marche :

Deux flux « Workflows » de Teams, chacun avec son adresse (un secret de Jenkins, jamais dans le dépôt) :

- **L'équipe** : la conversation de groupe **CTO IA Factory - APS Monitoring** (`TITRE`), créée une fois dans Teams
  avec les personnes de `EQUIPE`. Dans la conversation : **... > Workflows > « Publier dans une conversation lorsqu'une
  requête webhook est reçue »**, puis copier l'adresse donnée dans le secret `teams-equipe-url`. Les personnes de
  `EQUIPE` y sont mentionnées. Messages : la panne (cause, depuis quand, ce qui a été tenté, boutons Logs et Incidents),
  une relance toutes les deux heures en heures ouvrées, la demande d'intervention, le retour en service.
- **Les usagers, en copie** : le même flux dans la conversation avec les personnes de `COPIE` (Bruno pour l'instant ;
  les PO plus tard), dans le secret `teams-copie-url`. Messages sans jargon : « L'application X est indisponible depuis
  ..., l'équipe intervient », puis « était indisponible du ... au ..., toutes nos excuses ». Rien pour une application
  qui répond mais a une vérification en erreur.

`EQUIPE` et `COPIE` se règlent en tête de `veilleur.py` : (nom affiché, adresse Teams).

## Jenkins

`Jenkinsfile` à côté de ce fichier. Il faut :

- `--hub` : l'adresse d'un hub ; `--hub-env` : son environnement. **Un job par hub** (07/12/2026) : un hub ne donne
  que les applications de son environnement, le hub de dev celles du dev, le hub de prod celles de la prod. Deux jobs,
  posés ensemble, chacun avec son `--hub`, son `--hub-env` et son `--etat`.
- `--serveur ENV=utilisateur@hôte`, une fois par serveur Docker. L'utilisateur est du groupe `docker` sur ce serveur ;
  sa clé est l'identifiant Jenkins `veilleur-ssh` (plugin SSH Agent).
- `MONITORING_TOKEN` : celui des applications.
- `--etat` : la mémoire entre deux passages (incidents ouverts, redémarrages, dernière liste du hub), à garder d'un
  build à l'autre : hors de l'espace de travail du job.
- `--ca` : le fichier PEM des autorités de la banque, si Python ne les connaît pas.
- Le proxy : `HTTPS_PROXY` pour Teams, `NO_PROXY` pour les serveurs de la banque.

Code de sortie : 0 tout va bien, 1 un incident est ouvert (build UNSTABLE), 2 le veilleur n'a pas pu tourner (rouge).

## Essayer sans rien toucher

```bash
MONITORING_TOKEN=... python3 deploy/veilleur/veilleur.py --hub https://ADRESSE-DU-HUB --serveur prod=UTILISATEUR@SERVEUR --essai
```

`--essai` dit ce qu'il ferait : aucun redémarrage, aucun message Teams, rien envoyé au hub, mémoire inchangée.
