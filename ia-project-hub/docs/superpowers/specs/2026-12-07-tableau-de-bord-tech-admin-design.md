# Tableau de bord Tech admin et menu rangé — conception (07/12/2026)

Maquette validée par Bruno le 07/12/2026 : canevas Claude Design « IA Hub - Tableau de bord Tech admin »
(https://claude.ai/artifact/RKUW1GqzsQxGRfG1PJr7UX), planches « Tableau de bord Tech admin » et « Menu Tech admin rangé
par familles ». Les chiffres de la maquette sont des exemples.

## Pourquoi

Bruno : « réorganiser la partie tech admin de l'IA hub, il y a plein de choses partout mais ça manque un peu de liant et
d'orga ». Il s'en sert surtout pour **les releases et le monitoring**, et veut **un écran d'accueil, un tableau de bord
pour un pilotage global** : « de manière macro, les accès, nb de personnes autorisées, personnes non autorisées essayant
d'accéder (on a l'info dans les logs déjà), les dernières releases, les apps désynchro entre dev et prod, le monitoring
de la prod live vue jour (appli et serveur...) et à chaque fois la possibilité d'aller au détail ».

Aujourd'hui : un menu Tech admin plat de 13 à 15 entrées (`admin_entry` de `ui_web/app.py`), sans page d'accueil ;
chaque information vit sur son écran (Release, Monitoring, Météo, Logs, Droits d'accès, Incidents).

## Buts

1. Une page **`/admin`** « Tableau de bord » : ce qui demande une action en premier, puis la vue macro, chaque bloc
   menant à l'écran de détail qui existe déjà.
2. Le **menu Tech admin rangé par familles**, le tableau de bord en tête.

## Non-buts

- Aucun écran existant n'est refait ni déplacé : le tableau de bord les résume et y mène.
- Pas de barre de navigation latérale (le kit n'en a pas ; à reconsidérer si le liant manque encore).
- Aucune action lourde depuis le tableau de bord, sauf « Mettre à niveau la prod », qui reprend telle quelle la route
  et la fenêtre de confirmation de la page Release (EX-198).
- Ni téléphone ni tablette.

## Anti-buts (échec même si « ça marche »)

- Une page lente : elle ne doit pas coûter plus que la page Release du menu (une lecture du monitoring en parallèle,
  3 s au plus), et le nombre de requêtes en base reste plat (`tests/test_query_budget.py`).
- Un chiffre inventé ou deviné : ce qui n'est pas lu s'affiche « non lu », jamais 0.
- Un écran visible ailleurs qu'au tech admin, ou en ligne (caravelio).

## Contraintes

- Kit UI BNP seulement (`.card`, `.badge`, `.btn`, tableaux, grilles du kit), `hub.css` n'ajoute que des classes du
  portail sur les jetons ; 0 erreur, 0 avertissement de `bnp_ui.audit` ; skill `ui-quality` à l'écriture des gabarits.
- Deux langues : textes en français dans le gabarit, anglais dans `EN_TEXTES` (`langue.py`).
- Une migration n'ajoute que (table, colonne nullable) : `tests/test_schema.py`.
- Jamais de variable d'environnement nouvelle.
- Tech admin seul (`user.is_tech_admin`, pas en agissant PO ou lecteur), jamais en ligne (`settings.online_links`) :
  404 sinon, comme Monitoring.
- Exigences nouvelles dans `docs/exigences.md` (à partir d'EX-277), tests marqués `@pytest.mark.exigence`.

## Approches considérées

- **A. Tableau de bord `/admin` + menu rangé par intertitres** — retenue par Bruno : tout avec les pièces du kit et les
  lectures déjà faites ; le menu reste un menu déroulant du kit.
- B. A + barre latérale sur tous les écrans admin : le meilleur liant, mais une pièce nouvelle à créer dans le kit et
  quinze gabarits à reprendre. Gardée pour plus tard.
- C. Tableau de bord seul, menu inchangé : laisse le désordre du menu.

## Ce que montre le tableau de bord (de haut en bas)

En tête : titre « Tableau de bord », « Lu à HH h MM », bouton Relire (recharge la page) ; la page se relit toute seule
toutes les 5 minutes (`data-rafraichir` de `hub.js`, comme la Météo).

1. **À traiter maintenant** (bandeau de badges cliquables, absent quand il n'y a rien) : incidents ouverts
   (`incidents.under_way`, lien Incidents), applications dont la prod est en retard sur le dev (synchro, lien Release),
   releases demandées en attente (`releases.waiting`), exigences fonctionnelles qui bloquent une mise en prod
   (`modifications.blocking`, lien Mes exigences à valider), accès refusés du jour (lien vers le bloc 7).
2. **Quatre tuiles macro**, chacune avec son lien de détail :
   - **Accès** : personnes autorisées (`access.people`, tech admins de `TECH_ADMINS` compris), par rôle ; connectées
     aujourd'hui (`seen_at` du jour) → Droits d'accès.
   - **Accès non autorisés** : aujourd'hui, sur 7 jours, personnes distinctes, UID inconnus du hub
     (`access.unknown_sign_ins`) → bloc 7.
   - **Releases** : livrées sur 7 jours (audit `hub_release_events`), par environnement ; en attente du job → Release.
   - **Synchro dev / prod** : n/N synchronisées, prod en retard, dev en retard, non lues → bloc 5.
3. **Production en direct, aujourd'hui** (une ligne par application en production, `vitrine.shown`) : état météo
   (badge, mêmes règles que la Météo, `vitrine.judged`), version en prod, temps de réponse, erreurs 24 h (`healths`),
   **frise heure par heure depuis minuit** (disponible / perturbée / indisponible / non lue / à venir), la **vraie météo
   de chaque heure** (choix de Bruno, 07/12/2026) : voir « La météo de chaque heure » ; lien Logs de l'application →
   Météo et Monitoring.
4. **Serveur de prod** (à côté) : le temps de la station (`machine.sky`), processeur, mémoire, disque, bases (dernier
   relevé `hub_machine_samples`, jauges Calme / Chargé / Tendu aux seuils de `machine.py`), puis « Modèles IA n/N
   répondent » (`app.state.gateway_reading`, « non lus » sans lecture) → Station de la Météo, Modèles IA.
5. **Dernières releases** (les 8 dernières, tous dépôts, la plus récente activité d'abord : dépôt, version, env., état
   court comme la page Release, quand à la minute, par qui) → Release.
6. **Dev et prod désynchronisés** : chaque dépôt dont `synced` ne dit pas « synchronisés » : versions dev et prod,
   bouton « Mettre à niveau la prod » (même route, même fenêtre `data-confirm`, `retour=admin`) ou « Attend la
   validation du PO (n exigences) » ou « Synchro non lue » → Release.
7. **Accès refusés récents** (7 jours, les plus récents d'abord, 20 lignes) : UID, nom reçu, application, environnement,
   écran demandé s'il est connu, nombre de tentatives, dernière, personne déclarée qui ressemble (même règle que
   Droits d'accès), lien « Déclarer » (remplit le formulaire de Droits d'accès sous cet UID) → Logs filtrés.

## La météo de chaque heure

- Aujourd'hui, seule la dernière lecture (`healths`) est gardée, et les incidents du veilleur ne disent que les pannes.
- Le hub **enregistre l'état de chaque application en production** à chaque passage de `watching` (toutes les 5
  minutes, après `read_healths`) : table **`hub_weather_samples`** (migration `0042` : application, quand, état jugé par
  `vitrine.judged` — disponible, éclaircies, perturbée, indisponible, inconnu —, temps de réponse, erreurs 24 h),
  **gardée 7 jours** comme `hub_machine_samples`.
- L'heure de la frise prend **le pire état** de ses relevés ; une heure sans relevé (hub arrêté) est « non lue », jamais
  verte ; l'heure en cours se complète au fil des relevés ; les heures à venir sont grises.
- Une seule requête pour toutes les applications de la journée (budget de requêtes plat).

## Les accès refusés : d'où ils viennent

- Chaque application au socle ≥ 0.33.0 écrit une INFO « Came without rights: <nom> (UID <uid>, user name <login>) -
  <raison> » (`bnp_shared.logs.no_rights`) dans son journal technique, que `/health/logs` donne au `MONITORING_TOKEN`.
- Le hub les relit **en arrière-plan** dans la tâche `watching` (toutes les 5 minutes, après `read_healths`), pour chaque
  application de `flotte.targets` (dev, UAT, prod), son propre journal par `logs.view_of`. Les lignes reconnues vont dans
  une table **`hub_access_refusals`** (migration `0041` : application, environnement, quand, UID, identifiant, nom,
  raison ; unique sur application + env + quand + UID, pour qu'une relecture ne double rien), gardée 30 jours.
- Les connexions SSO du hub non reconnues restent dans `hub_unknown_signins` (EX-103) : la tuile les compte à part
  (« UID inconnus du hub »).
- Une application qui ne donne pas ses logs (socle trop ancien, jeton différent) est nommée sous le bloc 7 :
  « Non lus : GovCo (pas de logs dans cette version) ». Jamais un 0 pour elle.
- Limite connue : `/health/logs` ne rend que la fin du journal ; une application très bavarde entre deux lectures peut
  en perdre. Acceptable : on lit toutes les 5 minutes.
- **Le hub n'est pas relu** (mon choix) : personne n'y est refusé, son seul `no_rights` vise les personnes non
  déclarées, que `hub_unknown_signins` compte déjà. Le relire les compterait deux fois.
- **Tuile et bandeau : la prod seule** (mon choix) ; le bloc 7 liste tous les environnements, avec sa colonne.
- **Pas de colonne « écran demandé »** (mon choix) : `no_rights` ne l'écrit pas, et changer le socle demanderait de
  recopier bnp-shared partout.
- **Une tentative = une ligne du journal** (mon choix) : clé unique application + env + horodatage + UID + rang de la
  ligne parmi celles du même horodatage, pour que deux tentatives dans la même seconde comptent deux.

## Le menu Tech admin

`admin_entry` dessine un `<details>` du kit avec, en tête, **Tableau de bord** (`/admin`), puis des intertitres non
cliquables et leurs entrées, seulement celles que l'environnement allume aujourd'hui (mêmes conditions qu'avant) :

- **Exploitation** : Monitoring, Incidents, Logs, Modèles IA
- **Livraisons** : Release, Synchronisation (des exigences), Jetons personnels
- **Accès** : Droits d'accès
- **Pilotage** : Planning, Demandes, Avis du mois
- **Portail** : L'IA à la banque, Thème de saison, Calendrier de l'avent

Un intertitre sans entrée n'est pas écrit (en ligne, il ne reste qu'Accès et Portail, et pas de tableau de bord).
« Modèles IA » reste dans l'en-tête pour tout le monde ; pour le tech admin il est dans Exploitation et plus dans
l'en-tête (une seule place). Compteurs : un badge sur **Incidents** (ouverts), **Release** (en attente) et **Demandes**
(en attente), une requête chacune, lues seulement pour le tech admin ; rien quand c'est 0.

## Décisions laissées au constructeur

- Le découpage du code : un module `tableau_de_bord.py` (données, Python pur, testable sans HTTP) et des routes dans
  `ui_web/` sur le modèle de `pages_portail.py` (`register`), plutôt que d'alourdir `app.py`. `read_fleet`, `synced` et
  `running_of` sont internes à `create_app` : ils sont prêtés au module (comme `Tools` ou `Hub` ailleurs).
  `modifications.blocking` n'existe que par livraison : le bandeau le passe par `synced`, dépôt par dépôt, comme la
  page Release.
- Le rendu exact avec les pièces du kit, du moment que l'ordre et le contenu des blocs sont ceux de la maquette.
- L'adresse « Logs filtrés » (paramètres de `/admin/logs` existants : `appli`, `env`, `q`).

## Mes choix (à relire)

- Lecture du monitoring **en direct** à l'affichage (`read_fleet`, une fois par page), comme la page Release : les
  versions doivent être fraîches pour la synchro. Le reste vient des lectures d'arrière-plan.
- Les accès refusés en **table** plutôt qu'en mémoire : sinon pas de « 7 jours » après un redémarrage.
- « Connectées aujourd'hui » ne compte que les personnes déclarées passées par le SSO (`seen_at`) ; en View as, la tuile
  le dit (« non suivi sans SSO »).
- Le tableau de bord est la cible du clic sur « Tech admin » ? Non : le menu reste un menu déroulant ; le tableau de
  bord en est la première entrée.
