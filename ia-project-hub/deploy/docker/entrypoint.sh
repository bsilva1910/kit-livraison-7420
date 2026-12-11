#!/bin/sh
# web : base de données à jour, puis le serveur web. Tout autre mot est une commande de l'application
# (check, init-db, ...), par exemple : docker run --rm ... ia-project-hub check
set -eu

# /app/data doit être un volume inscriptible. Une plateforme qui ne monte rien sur /app/data (système de fichiers en
# lecture seule : « unable to open database file », serveur de la banque le 28/09/2026) le laisse fermé :
# l'application écrit alors dans /tmp/app-data et le dit ; ce qui y est écrit est perdu au redémarrage.
if ! ( : > /app/data/.essai-ecriture && rm -f /app/data/.essai-ecriture ) 2>/dev/null; then
  mkdir -p /tmp/app-data
  echo "ATTENTION : /app/data n'est pas inscriptible (aucun volume monté). Données écrites dans /tmp/app-data," \
    "perdues au redémarrage : monter un volume persistant inscriptible sur /app/data." >&2
  for var in DATABASE_URL DATA_DIR STORAGE_DIR OUTBOX_DIR; do
    val="$(printenv "$var" || true)"
    if [ -n "$val" ]; then export "$var=$(printf '%s' "$val" | sed 's#/app/data#/tmp/app-data#')"; fi
  done
fi
case "${1:-web}" in
  web)
    # En dev (serveur de la banque, 28/09/2026) : utilisable dès le lancement, comme sur le poste (lancer-local.ps1).
    # seed-demo déclare, sur une table vide, un tech admin, deux PO et un lecteur fictifs (rôles revenus le 20/10/2026).
    # ENVIRONMENT (nom de la banque, bnp-shared 0.4.0) : absent = DEV, comme le socle ; rien de déclaré en production.
    case "$(printf '%s' "${ENVIRONMENT:-DEV}" | tr '[:lower:]' '[:upper:]')" in
      PROD|PRD|PREPROD|PPROD)
        PREPARE="ia-project-hub init-db"
        ;;
      *)
        PREPARE="ia-project-hub seed-demo --if-empty"
        ;;
    esac
    export PREPARE
    # Lancé par bnp_shared.rescue (socle 0.22.0, 20/11/2026) : la sortie part où elle partait, ses premières et
    # dernières lignes sont gardées ; si le démarrage échoue, le conteneur reste debout avec une page de secours
    # (/health répond 503) qui les donne à /health/logs au jeton de monitoring : l'écran Logs du hub dit pourquoi.
    exec python -m bnp_shared.rescue --port 8000 -- sh -c '$PREPARE \
      && exec uvicorn ia_project_hub.ui_web.app:create_app --factory --host 0.0.0.0 --port 8000 \
      --proxy-headers --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"'
    ;;
  sh|bash)
    exec "$@"
    ;;
  *)
    exec ia-project-hub "$@"
    ;;
esac
