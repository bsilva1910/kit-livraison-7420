# Un hub ne lit que son environnement (07/12/2026)

## Pourquoi

Bruno, après la première version du tableau de bord : « il faut vraiment avoir une ségrégation, que le dev regarde que la
dev et la prod regarde que la prod, pour pas qu'on se trompe ». Le hub lisait tout lien réglé (dev, UAT et prod) : le
hub de dev montrait des accès refusés de la prod, le Monitoring mêlait les deux.

## La règle (validée par Bruno le 07/12/2026)

- Un hub ne lit que les applications de **son** environnement, d'après son `ENVIRONMENT` : DEV et DEMO lisent le dev,
  UAT l'UAT, PROD la prod. Le poste de développement (DEV) lit donc le dev.
- **Une seule exception** : Release et la synchro dev / prod lisent le dev et la prod (la version en service de chacun).
- Les applications de `HUB_MONITORING` n'ont pas d'environnement : lues comme avant.

## Ce qui suit la règle

Tout ce qui passe par `flotte.targets` : Monitoring, Logs, accès refusés, météo heure par heure, liste du veilleur
(`/health/flotte`). Plus la météo du CTO Office Portal (le lien de l'environnement du hub, plus le lien Prod hors de la
prod) et l'Architecture, les connecteurs et l'usage du Résumé d'un projet.

## Le veilleur

Pas encore branché chez Jenkins : un job par hub, dev et prod, chacun avec son `--hub` et son `--hub-env`, posés ensemble.

## Pas fait ici

Tableau de bord, menus, incidents, logs et droits partagés : leurs propres chantiers.

## Approches écartées

- Une case par écran « dev / prod » : le mélange resterait possible, c'est ce que Bruno ne veut plus.
- Une variable nouvelle : jamais (règle des serveurs) ; `ENVIRONMENT` dit déjà tout.
