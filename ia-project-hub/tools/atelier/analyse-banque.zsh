#!/bin/zsh
# Atelier IA : analyse de Bitbucket, Jenkins, Sonar et opencode, en LECTURE SEULE.
# Rien n'est créé, modifié ni supprimé. Les jetons sont demandés masqués, jamais écrits ni affichés.
# Usage : zsh analyse-banque.zsh [dossier du rapport]
# Une adresse laissée vide saute sa partie. Le rapport ne contient ni jeton ni mot de passe.

emulate -L zsh
setopt pipe_fail

dossier=${1:-$HOME/atelier-analyse-$(date +%Y%m%d-%H%M)}
mkdir -p $dossier
rapport=$dossier/rapport.txt
tmp=$(mktemp -d)
trap 'rm -rf $tmp' EXIT
code=000

note() { print -r -- "$*" | tee -a $rapport }

# appel <libellé> <arguments de curl...> : code HTTP dans $code, corps dans $tmp/corps
appel() {
  local libelle=$1; shift
  code=$(curl -sS -o $tmp/corps -w '%{http_code}' --max-time 20 "$@" 2>$tmp/err) || code=000
  note "  [$code] $libelle"
  [[ $code == 000 ]] && note "        $(head -c 200 $tmp/err)"
  return 0
}

# lire <code python> : lit le corps JSON dans d et exécute le code (print vers le rapport)
lire() {
  [[ $code == 2* ]] || return 0
  python3 -I -c "
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception:
    print('        (réponse non JSON)'); sys.exit()
$1" $tmp/corps 2>&1 | tee -a $rapport
}

garder() { [[ $code == 2* ]] && cp $tmp/corps $dossier/$1 && note "        copié dans $1"; return 0 }

note "Atelier IA : analyse en lecture seule du $(date '+%d/%m/%Y %H:%M')"
note ""

# ---------------------------------------------------------------- Bitbucket
print -n "Adresse de Bitbucket (https://..., vide pour sauter) : "; read BB_URL
if [[ -n $BB_URL ]]; then
  BB_URL=${BB_URL%/}
  print -n "Jeton d'accès HTTP Bitbucket (masqué) : "; read -rs BB_TOKEN; print
  print -n "Clé du projet Bitbucket de l'IA Factory : "; read BB_P
  print -n "Un dépôt existant de ce projet (ex. tprm-platform) : "; read BB_D
  H=(-H "Authorization: Bearer $BB_TOKEN" -H "Accept: application/json")
  R=$BB_URL/rest/api/1.0/projects/$BB_P/repos/$BB_D
  note "== Bitbucket"
  appel "version du serveur" $H $BB_URL/rest/api/1.0/application-properties
  lire "print('        ', d.get('displayName'), d.get('version'))"
  appel "projets visibles avec ce jeton" $H "$BB_URL/rest/api/1.0/projects?limit=200"
  lire "print('        ', d.get('size'), 'projets :', ', '.join(p['key'] for p in d.get('values', [])))"
  appel "projet $BB_P" $H $BB_URL/rest/api/1.0/projects/$BB_P
  lire "print('        ', d.get('name'), '-', d.get('description') or '')"
  appel "dépôts du projet" $H "$BB_URL/rest/api/1.0/projects/$BB_P/repos?limit=200"
  lire "print('        ', d.get('size'), 'dépôts :', ', '.join(r['slug'] for r in d.get('values', [])))"
  appel "liste des droits du projet (200 = ce jeton administre le projet)" $H \
    "$BB_URL/rest/api/1.0/projects/$BB_P/permissions/users?limit=50"
  lire "print('        ', ', '.join(v['user']['name'] + '=' + v['permission'] for v in d.get('values', [])))"
  appel "droits de branche de $BB_D" $H \
    "$BB_URL/rest/branch-permissions/2.0/projects/$BB_P/repos/$BB_D/restrictions?limit=50"
  lire "
for v in d.get('values', []):
    print('        ', v.get('type'), 'sur', v.get('matcher', {}).get('displayId'))"
  appel "relecteurs par défaut de $BB_D" $H \
    $BB_URL/rest/default-reviewers/1.0/projects/$BB_P/repos/$BB_D/conditions
  lire "print('        ', len(d), 'règle(s)')"
  appel "contrôles avant fusion (merge checks) de $BB_D" $H \
    "$BB_URL/rest/api/1.0/projects/$BB_P/repos/$BB_D/settings/hooks?limit=100"
  lire "
for v in d.get('values', []):
    if v.get('enabled'):
        print('        actif :', v['details'].get('name'), '(', v['details'].get('type'), ')')"
  appel "webhooks de $BB_D" $H $R/webhooks
  lire "
for v in d.get('values', []):
    print('        ', v.get('name'), '->', v.get('url'), v.get('events'))"
  appel "fichiers à la racine de $BB_D" $H "$R/browse?limit=200"
  lire "print('        ', ', '.join(c['path']['name'] for c in d.get('children', {}).get('values', [])))"
  appel "Jenkinsfile de $BB_D" $H $R/raw/Jenkinsfile
  garder Jenkinsfile-$BB_D.txt
  appel "pull requests récentes de $BB_D" $H "$R/pull-requests?state=ALL&limit=5"
  lire "
for v in d.get('values', []):
    print('        #%s %s, %s, relecteurs : %d' % (v['id'], v['state'], v['title'][:60], len(v.get('reviewers', []))))"
  appel "dernier commit de $BB_D" $H "$R/commits?limit=1"
  sha=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))['values'][0]['id'])" $tmp/corps 2>/dev/null)
  if [[ -n $sha ]]; then
    appel "statuts de build du dernier commit (Jenkins, Sonar...)" $H $BB_URL/rest/build-status/1.0/commits/$sha
    lire "
for v in d.get('values', []):
    print('        ', v.get('state'), v.get('key'), '-', v.get('name'))"
  fi
  unset BB_TOKEN H
  note ""
fi

# ---------------------------------------------------------------- Jenkins
print -n "Adresse de Jenkins (https://..., vide pour sauter) : "; read JK_URL
if [[ -n $JK_URL ]]; then
  JK_URL=${JK_URL%/}
  print -n "Identifiant Jenkins : "; read JK_USER
  print -n "Jeton d'API Jenkins (masqué) : "; read -rs JK_TOKEN; print
  print -n "Chemin du dossier des applications (ex. job/IA-Factory, vide si inconnu) : "; read JK_DOSSIER
  A=(-u "$JK_USER:$JK_TOKEN")
  note "== Jenkins"
  appel "qui suis-je" $A $JK_URL/whoAmI/api/json
  lire "print('        ', d.get('name'), '- droits :', ', '.join(d.get('authorities', [])))"
  version=$(curl -sS -o /dev/null -D - --max-time 20 $A $JK_URL/api/json 2>/dev/null | grep -i '^x-jenkins:' | tr -d '\r')
  note "        version : ${version:-non lue}"
  appel "jobs à la racine" $A "$JK_URL/api/json?tree=jobs%5Bname,_class%5D"
  lire "
for j in d.get('jobs', []):
    print('        ', j['name'], '(', j['_class'].rsplit('.', 1)[-1], ')')"
  if [[ -n $JK_DOSSIER ]]; then
    JK_DOSSIER=${JK_DOSSIER#/}
    appel "contenu de $JK_DOSSIER" $A "$JK_URL/$JK_DOSSIER/api/json?tree=_class,jobs%5Bname,_class%5D"
    lire "
print('        type du dossier :', d.get('_class', '').rsplit('.', 1)[-1])
for j in d.get('jobs', []):
    print('        ', j['name'], '(', j['_class'].rsplit('.', 1)[-1], ')')"
    appel "configuration de $JK_DOSSIER (découverte des dépôts)" $A $JK_URL/$JK_DOSSIER/config.xml
    garder config-dossier-jenkins.xml
    [[ $code == 2* ]] && grep -oE 'BitbucketSCMNavigator|BitbucketSCMSource|OrganizationFolder|WorkflowMultiBranchProject|<repoOwner>[^<]*|<serverUrl>[^<]*|<pattern>[^<]*' \
      $tmp/corps | sort -u | sed 's/^/        /' | tee -a $rapport
  fi
  appel "extensions installées" $A "$JK_URL/pluginManager/api/json?tree=plugins%5BshortName,version%5D"
  lire "
mots = ('bitbucket', 'job-dsl', 'sonar', 'pipeline-groovy-lib', 'global-lib', 'docker', 'kubernetes', 'credentials', 'configuration-as-code')
for p in sorted(d.get('plugins', []), key=lambda p: p['shortName']):
    if any(m in p['shortName'] for m in mots):
        print('        ', p['shortName'], p['version'])"
  appel "jeton anti-CSRF (nécessaire pour créer ou lancer un job)" $A $JK_URL/crumbIssuer/api/json
  unset JK_TOKEN A
  note ""
fi

# ---------------------------------------------------------------- Sonar
print -n "Adresse de Sonar (https://..., vide pour sauter) : "; read S_URL
if [[ -n $S_URL ]]; then
  S_URL=${S_URL%/}
  print -n "Jeton Sonar (masqué) : "; read -rs S_TOKEN; print
  print -n "Clé Sonar d'une application existante (vide si inconnue) : "; read S_PROJ
  S=(-u "$S_TOKEN:")
  note "== Sonar"
  appel "version" $S $S_URL/api/server/version
  [[ $code == 2* ]] && note "        $(cat $tmp/corps)"
  appel "jeton valide" $S $S_URL/api/authentication/validate
  lire "print('        valide :', d.get('valid'))"
  appel "mes droits (provisioning = créer un projet)" $S $S_URL/api/users/current
  lire "print('        ', d.get('login'), '- droits globaux :', ', '.join(d.get('permissions', {}).get('global', [])))"
  appel "portes de qualité" $S $S_URL/api/qualitygates/list
  lire "
for q in d.get('qualitygates', []):
    print('        ', q.get('name'), '(par défaut)' if q.get('isDefault') else '')"
  if [[ -n $S_PROJ ]]; then
    appel "état de la porte de $S_PROJ" $S "$S_URL/api/qualitygates/project_status?projectKey=$S_PROJ"
    lire "print('        ', d.get('projectStatus', {}).get('status'))"
  fi
  unset S_TOKEN S
  note ""
fi

# ---------------------------------------------------------------- opencode
note "== opencode"
if command -v opencode >/dev/null; then
  note "        version : $(opencode --version 2>&1 | head -1)"
  opencode models >$dossier/opencode-modeles.txt 2>&1
  note "        modèles déclarés : $(wc -l <$dossier/opencode-modeles.txt | tr -d ' ') (opencode-modeles.txt)"
  port=4096
  opencode serve --port $port --hostname 127.0.0.1 >$tmp/serve.log 2>&1 &
  pid=$!
  for i in {1..20}; do curl -s -o /dev/null http://127.0.0.1:$port/doc && break; sleep 0.5; done
  appel "opencode serve : description de l'API" http://127.0.0.1:$port/doc
  garder opencode-api.json
  lire "
p = d.get('paths', {})
print('        ', len(p), 'routes, dont :', ', '.join(k for k in sorted(p) if k.startswith(('/session', '/event', '/config', '/provider')))[:400])"
  appel "opencode serve : fournisseurs et modèles" http://127.0.0.1:$port/config/providers
  lire "
for f in d.get('providers', []):
    for m, v in f.get('models', {}).items():
        lim = v.get('limit', {})
        print('        ', f.get('id'), m, '- contexte', lim.get('context'), '- outils', v.get('tool_call'), '- images', 'image' in str(v.get('modalities', v.get('attachment'))))"
  kill $pid 2>/dev/null
else
  note "        opencode introuvable dans le PATH"
fi

note ""
note "Fin. Rapport : $rapport"
note "À rapporter : les lignes [code] et ce qu'elles disent. Ni adresse interne ni jeton n'est nécessaire."
