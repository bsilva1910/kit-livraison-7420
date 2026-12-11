# Les droits d'accès de toutes les applications, gérés depuis IA Project Hub

Conception du 07/12/2026, avec Bruno.

## Pourquoi

Bruno n'a personne pour le support et veut tout tenir depuis le hub. Ses mots du 07/12/2026 : « chaque application peut
gérer de manière locale ses admin rights, qui a accès, comment ; mais toutes les routes pour gérer ça et les écrans doivent
être standardisés, et l'IA Hub doit pouvoir le gérer pour tout le monde : si je veux rajouter des droits sur TPRM, je peux ;
sur plusieurs applications, je peux ; quand j'onboarde une nouvelle personne, je lui donne directement les droits sur
plusieurs applications sans le faire quatre fois ».

Aujourd'hui chaque application a son écran People, à son dessin, et le hub ne sait que lire les rôles d'une personne
(`/health/acces`, bnp-shared 0.28.0). Une personne refusée se voit dans les logs (`logs.no_rights`, relevée par
`refus.py`) puis devient une proposition d'incident (`incidents_suivi`, clé `acces:<projet>:<uid>`).

## Objectifs

- **Un contrat** dans bnp-shared : chaque application décrit ses rôles **et leurs périmètres**, et sert les mêmes routes
  pour lire, donner et retirer un droit.
- **Un écran standard** People dans chaque application, le même partout (kit UI), sur ce contrat.
- **Le hub** donne et retire des droits sur une application, sur plusieurs, et fait l'onboarding d'une personne en un
  seul geste.
- **Les accès refusés et les demandes d'accès du portail** deviennent des demandes à vérifier dans cet écran, plus des
  incidents.

## Non-objectifs

- Le tech admin d'une application : il vient de `TECH_ADMINS` seul (30/11 et 01/12/2026), jamais par ces routes.
- Les réglages fins qui ne sont pas des droits (lignes de KPI tenues par un contributeur GovCo, absences et suppléant
  GovCo) : ils restent sur les écrans propres de l'application.
- Les prototypes : ils n'ont pas bnp-shared ; seules les implémentations sont concernées.
- Aucun envoi de mail, aucune notification Teams.

## Anti-objectifs (ce qui serait un échec même si ça marche)

- Un hub de dev qui touche aux droits de la prod, ou l'inverse.
- Un jeton intercepté qui suffit à donner des droits.
- Le hub qui contourne une règle d'une application (séparation des tâches, un rôle qui exige un périmètre) : c'est
  toujours l'application qui décide.
- Un droit qui disparaît sans trace : rien ne s'efface, tout est journalisé, qui et quand.
- Un périmètre deviné : l'application reçoit toujours des valeurs explicites (Bruno : « pas de pré sélection de pays »).

## Contraintes

- Aucune nouvelle variable d'environnement : `MONITORING_TOKEN` (un par environnement) suffit.
- L'UID du SSO est la clé d'une personne (`access.key_of`, `sso.UID`).
- Séparation stricte dev / prod : le hub d'un environnement ne parle qu'aux applications de cet environnement.
- Migrations qui n'ajoutent que (règle du hub depuis 0014, suivie par les applications).
- Aucune page de la banque ouverte depuis le poste ; tests sur données fictives.

## Approches envisagées

1. **Chaque application décrit ses périmètres, le hub dessine un écran générique** (retenue). Contrat de données ;
   l'application garde ses règles ; un seul dessin d'écran.
2. **L'application sert un morceau d'écran que le hub embarque.** Souple, mais chaque écran diffère (contraire au
   « standardisé ») et embarquer une page d'une autre origine pose des soucis de sécurité.
3. **Le hub donne le rôle seul et renvoie vers l'écran People de l'application pour le périmètre.** Simple, mais on ne
   fait plus tout depuis le hub ; écartée par Bruno (« part sur B, comme ça on peut vraiment tout faire en central »).

Bruno a choisi le périmètre géré depuis le hub (B) puis m'a laissé le comment ; l'approche 1 est mon choix.

Cela renverse la décision du 21/10/2026 écrite dans `tprm_platform/models.py` (« bnp-shared keeps the roles without
perimeter, the perimeter stays in the application ») : le périmètre reste **stocké** dans l'application, mais il est
**décrit** par le contrat.

## Le contrat (bnp-shared 0.39.0, module `droits.py`)

### Ce que l'application déclare

`RoleCatalog` reçoit deux champs facultatifs (une application qui ne les donne pas a des rôles sans périmètre) :

- `dimensions` : `{rôle: (Dimension, ...)}`.
- `admin_roles` : les rôles qu'un PO ne peut pas donner depuis le hub (administrateurs fonctionnels).

```python
@dataclass(frozen=True)
class Dimension:
    code: str  # "country", "region", "provider", "group", "team", "domain"
    label: str  # "Countries"
    kind: str  # "common" (référentiel du socle) ou "own" (valeurs de l'application)
    choose: str  # "list" (liste entière) ou "search" (recherche par quelques lettres)
    required: bool = True  # un rôle qui l'exige est refusé sans au moins une valeur
```

Les dimensions **communes** prennent leurs valeurs dans un référentiel livré par le socle (`droits.COMMON`) : `country`
(codes ISO 3166-1 alpha-2) et `region` (liste fermée du socle, la même partout). Une valeur commune inconnue est refusée.
La liste des régions est à arrêter avec Bruno (voir « Laissé au constructeur »).

L'application fournit trois fonctions à `droits.mount(app, settings, catalog, store)` ; `store` est un objet qui les
porte :

- `values(dimension, q) -> [(code, libellé)]` : pour une dimension `own`. En `list`, tout (300 au plus) ; en `search`,
  `q` de 2 caractères au moins, 30 résultats au plus.
- `holders() -> [Holding]` et `holding(uid) -> [Holding]` : qui a quoi. `Holding(uid, name, email, active, role,
  perimeter: {dimension: [codes]}, granted_by, granted_at)`.
- `grant(uid, name, email, role, perimeter, by) -> Holding` et `revoke(uid, role, by)` : l'application applique ses
  règles et lève `AccessError("raison")` pour refuser. Donner un rôle déjà tenu **remplace** son périmètre. Retirer
  termine le rôle ; la personne devient inactive quand elle n'en a plus. Rien n'est effacé en base.

Le socle fournit l'implémentation par défaut des rôles sans périmètre au-dessus de `Directory` (SQLAlchemy) et de
`sql_access.People` (PostgreSQL) ; chaque application n'écrit que ses périmètres. Un rôle `revoke` dans
`Directory` / `People` est ajouté au socle (colonne `ended_at` sur la table des rôles, ajoutée par une migration de
chaque application ; une ligne terminée n'ouvre plus rien et reste lue par le journal).

### Les routes, identiques partout

Sous `/health/droits`, toutes à `Cache-Control: no-store`, 404 sans `MONITORING_TOKEN` réglé (comme `/health/details`) :

| Route | Effet |
|---|---|
| `GET /health/droits/catalogue` | `{schema, app, roles: [{code, label, admin, dimensions: [...]}]}` |
| `GET /health/droits/valeurs?dimension=&q=` | `{values: [{code, label}]}` |
| `GET /health/droits/personnes` | toutes les personnes et leurs droits (actifs, puis terminés des 90 derniers jours) |
| `POST /health/droits/personne` | corps `{uid}` : les droits d'une personne (jamais d'UID dans l'adresse, comme `/health/acces`) |
| `POST /health/droits/attribuer` | corps `{uid, name, email, role, perimeter, by: {uid, name, as: "tech_admin"/"po"}}` |
| `POST /health/droits/retirer` | corps `{uid, role, by}` |

Réponses d'écriture : `200 {ok: true, holding}` ou `409 {ok: false, reason}` (règle de l'application, en anglais comme
ses autres messages ; le hub l'affiche telle quelle) ; 401 jeton ou signature, 403 `by` non admis, 400 corps illisible.

### Sécurité

- **Lectures** : en-tête du jeton de monitoring, comme `/health/details` (`monitoring.token_ok`).
- **Écritures signées** : le jeton ne voyage pas. En-têtes `X-Hub-Time` (epoch), `X-Hub-Nonce` (128 bits),
  `X-Hub-Signature` = HMAC-SHA256(`MONITORING_TOKEN`, méthode + chemin + temps + nonce + SHA-256 du corps). Refus si
  l'heure s'écarte de plus de 120 s ou si le nonce a déjà servi dans cette fenêtre (mémoire du processus ; un seul
  processus uvicorn par application).
- **Qui agit** : `by.as = "tech_admin"` n'est admis que si `by.uid` est dans les `TECH_ADMINS` **de l'application** ;
  `by.as = "po"` est cru sur la foi de la signature (seul le hub connaît le jeton et sait qui est PO), mais un PO ne peut
  ni donner ni retirer un rôle `admin`. Personne ne donne jamais le tech admin (le rôle n'est pas dans le catalogue
  exposé).
- **Journal** : chaque écriture va au journal de l'application, « Rights changed via IA Project Hub by <nom> (<uid>, as
  PO|tech admin): <role> <perimeter> for <uid> », sans e-mail ; un refus aussi, au niveau INFO.
- **Séparation dev / prod** : un jeton par environnement, et le hub n'appelle que les adresses de son environnement
  (`flotte.targets` filtré sur l'environnement du hub).

### L'écran standard de l'application

Le kit (`bnp_ui`) gagne un gabarit `bnp_ui/droits.html` et le socle une route `GET/POST /admin/people` montée par
`droits.mount` : liste des personnes (grille du kit, filtre par rôle), fiche d'une personne, donner / retirer un rôle avec
son périmètre, rendus d'après le catalogue, sur le même `store`. Ouvert à qui l'application l'ouvre aujourd'hui
(administrateur fonctionnel, tech admin). Il remplace l'écran People actuel de chaque application ; les écrans propres
(KPI d'un contributeur, absences GovCo) restent à côté, liés depuis la fiche.

## Ce que fait le hub

### Lecture et écriture

Module `droits_apps.py` : lit le catalogue de chaque application de son environnement (gardé 5 minutes), lit les
personnes au besoin, écrit avec la signature. Une application sans le contrat (socle d'avant) est « pas encore
branchée », grisée, jamais en erreur.

### Écrans (menu Tech admin > Accès, entrée « Droits des applications »)

- **Par personne** : recherche par UID ou nom (dans les personnes lues de toutes les applications) ; tous ses droits,
  application par application : rôle, périmètre, depuis quand, par qui ; Modifier, Retirer (fenêtre de confirmation).
- **Nouvelle personne / ajouter des droits** : UID, nom, e-mail ; puis une ligne par application cochée : rôle (liste du
  catalogue), et pour chaque dimension du rôle un champ (cases pour `list`, recherche avec puces pour `search`).
  **Aucune valeur pré-cochée.** Un seul Enregistrer, des appels en parallèle, puis le compte rendu par application :
  fait, refusé avec la raison, injoignable avec Réessayer (la ligne reste remplie).
- **Par application** : les personnes d'une application, comme son écran People.
- **Demandes à vérifier** : les accès refusés de `refus.py` (toutes les applications de l'environnement, plus seulement
  la prod) et les demandes du portail (`acces_demandes.py`, porte 19). Chaque ligne : qui, où, combien de fois, depuis
  quand ; **Donner des droits** ouvre le formulaire avec l'UID, le nom et l'application remplis ; **Ignorer** avec un
  mot. Une demande se ferme seule quand la personne a un rôle dans l'application. Une demande du portail acceptée ici est
  notée « ouverte » (le PO n'a plus à aller dans l'application).

Le PO voit les mêmes écrans réduits à ses projets (implémentation de chaque projet dont il est PO), depuis le Résumé du
projet et son menu ; il ne voit pas les rôles `admin`.

### Ce qui change ailleurs dans le hub

- `incidents_suivi.propose` ne propose plus d'incident `acces:` ; les propositions ouvertes sont closes « pas un
  incident : demande d'accès » à la première lecture (la ligne reste).
- Le tableau de bord : la tuile « Accès refusés en prod » devient « Demandes d'accès à vérifier », vers ce nouvel écran.
- Le hub sert lui-même le contrat (ses rôles PO et Lecteur, dimension `own` « projets » en `list`) : ses propres droits
  se gèrent depuis le même écran ; l'écran Droits d'accès actuel devient l'écran standard.

## Dans chaque application

| Application | Rôles avec périmètre | Dimensions |
|---|---|---|
| HC Monitoring | Team Manager | `team` (own, search) ; la règle « Central Finance n'est jamais tech admin » reste dans l'application ; une équipe déjà tenue par un autre manager est refusée avec son nom |
| GovCo | Contributor, Reader | `group` (own, list) ; les KPI tenus individuellement restent sur l'écran GovCo |
| TPRM Platform | ROC, LOC, Contract Owner | `region` (common), `country` (common), `provider` (own, search) |
| Snow Certif | Domain manager | `domain` (own, list) |
| bnp-data, E2E, Manager Portal | aucun | rôles seuls |

Chacune : recopie du socle 0.39.0 et du kit, `droits.mount`, son `store` (ses périmètres sur ses tables), une migration
pour `ended_at`, son écran People remplacé, ses tests ; des exigences de plus dans sa liste.

### Précisions (relecture du 07/12/2026, mes choix)

- **Environnement** : un hub par environnement (Bruno : « le hub de dev gère les droits du dev, celui de prod ceux de la
  prod »). La signature porte l'environnement du hub (`X-Hub-Env`, compris dans le HMAC) ; l'application refuse (403)
  s'il diffère de son `ENVIRONMENT`. La séparation tient donc même si deux environnements partageaient un jeton. L'UAT
  n'est géré que par un hub d'UAT, s'il en existe un ; sinon il ne l'est pas.
- **Un rôle rendu** : la ligne `(login, role)` est rouverte (`ended_at` vidé, `granted_by` / `granted_at` réécrits). Le
  passé est gardé dans une table ajoutée par le socle (`<préfixe>_role_history` : uid, rôle, périmètre en JSON, action
  donner / modifier / retirer, par, en tant que, quand), écrite à chaque écriture, y compris le périmètre remplacé.
- **Le PO depuis le hub** vaut, pour l'application, un gestionnaire des personnes pour les rôles non `admin` : la règle
  « gérer les personnes » de chaque application (`manages_people` de TPRM) l'admet quand `by.as = "po"` et la signature
  est bonne. Les autres règles restent (personne ne change ses propres rôles, séparation des tâches).
- **Tech admin du hub absent des `TECH_ADMINS` d'une application** : refus 403 affiché tel quel (« pas tech admin de
  cette application »), jamais de repli en PO.
- **GovCo** : donner Contributor ou Reader avec des groupes = l'inscrire dans ces groupes (`GroupMember`), avec ce que le
  groupe tient (c'est la règle de GovCo : « ce que le groupe tient, chaque membre le tient ») ; retirer le rôle le sort de
  ses groupes.
- **TPRM** : ROC → `region`, LOC → `country`, Contract Owner → `provider` (`OWNER_PROVIDERS`), chacun la seule dimension
  de son rôle. Manager n'a pas de dimension : ses fournisseurs viennent de son équipe (`team_of`, données sources), rien
  ne se donne.

## Ordre

1. **bnp-shared 0.39.0** : `droits.py` (contrat, signature, référentiel commun, routes, `revoke`), le gabarit dans
   `bnp_ui`, tests.
2. **Le hub** : client signé, écrans, demandes à vérifier, fin des incidents `acces:`, son propre contrat. Livrable seul :
   les applications pas encore branchées sont grisées.
3. **HC Monitoring** (le plus simple avec périmètre), puis **GovCo**, puis **TPRM Platform** (trois dimensions), puis
   Snow Certif, bnp-data, E2E, Manager Portal.

Chaque application est essayée en dev d'abord (hub de dev), puis en prod.

## Laissé au constructeur

- La liste des régions du référentiel commun : la reprendre de TPRM (valeurs de `RoleScope` pour ROC) et la faire
  valider par Bruno.
- Le dessin exact des écrans, dans le kit UI, contrôlé par `ui-quality`.
- Le nombre d'appels en parallèle et leurs délais (ceux du monitoring : 3 s en lecture ; 10 s en écriture).
