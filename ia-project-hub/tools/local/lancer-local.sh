#!/bin/zsh
# Lance IA Project Hub sur le poste, sans Docker et sans VM.
# La base est un simple fichier (data/ia_project_hub.db) ; les pages sont celles de site/, fabriquees sur le poste de developpement.
#
#     zsh tools/local/lancer-local.sh
#
# A la premiere execution : cree .env (copie de .env.example), l'environnement Python .venv, installe les paquets,
# cree la base. Les fois suivantes : lance directement.
# Ctrl+C arrete l'application.
#
#   -IndexUrl <adresse>  miroir interne des paquets Python (sinon PYPI_MIRROR de valeurs-bnp.psd1, sinon internet)
#   -Proxy <adresse>     proxy pour atteindre le miroir, ex. http://proxy:8080 (sinon PIP_PROXY de valeurs-bnp.psd1)
#   -Diagnostic          verifie seulement l'acces au miroir (fichier de valeurs, nom du serveur, reponse, proxy)
#   -Port <n>            port local (8801 par defaut : le port reserve a cette application)
#   -Reset               remet la demonstration a son etat de depart (l'ancienne base est mise de cote dans data/backups)
#   -NoBrowser           n'ouvre pas le navigateur
#   -SetupOnly           prepare tout sans lancer l'application
# Ecrit par caravelio/tools/lanceurs-poste.py d'apres lancer-local.ps1 : ne pas le retoucher a la main.
setopt pipe_fail
Port=8801
IndexUrl=
Proxy=
Diagnostic=0
Reset=0
NoBrowser=0
SetupOnly=0
Say() { print -P -r -- "%F{cyan}==> %f$1" }
Warn() { print -P -r -- "%F{yellow}$1%f" }
Stop_With() { print ''; print -P -r -- "%F{red}$1%f"; exit 1 }
Step() { local label=$1; shift; "$@" || Stop_With "Echec : $label (code $?). Le message ci-dessus donne la raison." }
Hide_Secret() { print -r -- "$1" | sed -E 's#//[^@/]+@#//***@#' }  # identifiant et jeton jamais affiches
while (( $# )); do
  case ${(L)1} in
    -indexurl|--indexurl) IndexUrl=$2; shift 2 ;;
    -proxy|--proxy) Proxy=$2; shift 2 ;;
    -port|--port) Port=$2; shift 2 ;;
    -diagnostic|--diagnostic) Diagnostic=1; shift ;;
    -reset|--reset) Reset=1; shift ;;
    -nobrowser|--nobrowser) NoBrowser=1; shift ;;
    -setuponly|--setuponly) SetupOnly=1; shift ;;
    *) Stop_With "Option inconnue : $1 (les options sont decrites en tete de $0)" ;;
  esac
done
Here=${0:A:h}
Repo=${Here:h:h}
cd "$Repo" || exit 1
Relaunch="zsh ${(q)Here}/lancer-local.sh"
Bin=$Repo/.venv/bin
VenvPython=$Bin/python
# Un dossier local : sur un partage ou un dossier synchronise, Python est lent et .venv casse souvent
if [[ $Repo == */Mobile\ Documents/* || $Repo == */CloudStorage/* ]] || ! df -l "$Repo" >/dev/null 2>&1; then
  Warn "Attention : le depot n'est pas sur un disque local ($Repo). Python y est lent et l'environnement .venv casse souvent."
  Warn "  Deplacer le dossier dans $HOME/ia-project-hub, supprimer .venv, puis relancer de la-bas."
fi

# 1. Valeurs du poste (miroir interne, proxy) et diagnostic d'acces (sans Python)
Psd1_Value() {  # fichier, cle : la valeur entre apostrophes ou guillemets, meme avec un saut de ligne autour
  local text=$(grep -vE '^[[:space:]]*#' "$1" 2>/dev/null)
  [[ $text =~ "(^|[^A-Za-z_])$2[[:space:]]*=[[:space:]]*['\"]([^'\"]*)['\"]" ]] && print -r -- "$match[2]"
}
Url_In() { [[ $1 =~ 'https?://[^[:space:]]+' ]] && print -r -- "$MATCH" }
Env_Value() {  # ce que l'application lira dans .env
  local line
  [[ -f .env ]] || return 0
  while IFS= read -r line || [[ -n $line ]]; do
    if [[ $line =~ "^[[:space:]]*$1[[:space:]]*=(.*)$" ]]; then
      local v=${match[1]}; v=${v##[[:space:]]#}; v=${v%%[[:space:]]#}; v=${v#[\"\']}; v=${v%[\"\']}
      print -r -- "$v"; return 0
    fi
  done < .env
}
ValuesNote='pas de fichier valeurs-bnp.psd1 a la racine du depot'
if [[ -f valeurs-bnp.psd1 ]]; then
  ValuesNote='valeurs-bnp.psd1 lu'
  Mirror=$(Psd1_Value valeurs-bnp.psd1 PYPI_MIRROR)
  if [[ -z $IndexUrl && -n $Mirror ]]; then
    IndexUrl=$(Url_In "$Mirror")
    [[ -n $IndexUrl ]] || ValuesNote="valeurs-bnp.psd1 lu, mais PYPI_MIRROR ne contient pas d'adresse https://"
  fi
  [[ -n $Proxy ]] || Proxy=$(Url_In "$(Psd1_Value valeurs-bnp.psd1 PIP_PROXY)")
elif [[ -f valeurs-bnp.example.psd1 ]] && grep -qE "PYPI_MIRROR[[:space:]]*=[[:space:]]*'https?://[^.]" valeurs-bnp.example.psd1; then
  ValuesNote='le modele valeurs-bnp.example.psd1 a ete rempli, mais seul valeurs-bnp.psd1 est lu : mv valeurs-bnp.example.psd1 valeurs-bnp.psd1'
fi
Show_Diagnostic() {
  print ''
  Warn "Diagnostic de l'acces aux paquets Python"
  print -r -- "  Fichier de valeurs : $ValuesNote"
  if [[ -z $IndexUrl ]]; then
    print -r -- '  Miroir : aucun (internet direct). Mettre PYPI_MIRROR dans valeurs-bnp.psd1 ou passer -IndexUrl.'
    return
  fi
  print -r -- "  Miroir : $(Hide_Secret "$IndexUrl")"
  local bare=$(print -r -- "$IndexUrl" | sed -E 's#//[^@/]+@#//#; s#/+$##')
  local hostName=$(print -r -- "$bare" | sed -E 's#^https?://##; s#[:/].*$##')
  local ip=$(dscacheutil -q host -a name "$hostName" 2>/dev/null | awk '/^ip_address:/ {print $2; exit}')
  if [[ -n $ip ]]; then print -r -- "  Nom du serveur : $hostName -> $ip"
  else print -r -- "  Nom du serveur : $hostName introuvable en direct (le navigateur passe sans doute par un proxy : option -Proxy)"; fi
  # uv installe les paquets, hatchling construit le projet : le miroir doit servir les deux.
  local package code
  for package in uv hatchling; do
    code=$(curl -s -o /dev/null -m 15 -w '%{http_code}' ${Proxy:+--proxy "$Proxy"} "$bare/$package/" 2>/dev/null)
    case $code in
      401|403) print -r -- "  Reponse directe du miroir pour $package : $code (serveur joignable, connexion demandee : jeton)" ;;
      404) print -r -- "  Reponse directe du miroir pour $package : 404 (le miroir ne sert pas ce paquet : le demander au support)" ;;
      000|'') print -r -- "  Reponse directe du miroir pour $package : echec (pas de reponse)" ;;
      *) print -r -- "  Reponse directe du miroir pour $package : $code" ;;
    esac
  done
  print -r -- "  Proxy utilise par le script : $([[ -n $Proxy ]] && Hide_Secret "$Proxy" || print aucun)"
  local reglages=$(scutil --proxy 2>/dev/null)
  if [[ $reglages =~ 'HTTPSProxy : ([^[:space:]]+)' ]]; then
    local adresse=$match[1]
    [[ $reglages =~ 'HTTPSPort : ([0-9]+)' ]] && adresse="$adresse:$match[1]"
    print -r -- "  Proxy du navigateur : $adresse  -> essayer -Proxy http://$adresse"
  fi
  if [[ $reglages =~ 'ProxyAutoConfigURLString : ([^[:space:]]+)' ]]; then
    print -r -- "  Configuration automatique du proxy : $match[1] (demander l'adresse du proxy au support)"
  fi
}
if (( Diagnostic )); then Show_Diagnostic; exit 0; fi

# 2. Trouver Python 3.14 ou plus recent (celui du systeme, /usr/bin/python3, est trop ancien et peut ouvrir une fenetre)
Find_Python() {
  local c p
  for c in python3.14 python3.15 python3 python /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    p=$(command -v $c 2>/dev/null) || continue
    [[ $p == /usr/bin/python3 ]] && continue
    if "$p" -c 'import sys; sys.exit(sys.version_info < (3, 14))' 2>/dev/null; then print -r -- "$p"; return 0; fi
  done
  return 1
}
# Un .venv fait avec un Python plus ancien que 3.14 (postes installes avant le 25/11/2026) est refait : la banque ne
# supporte plus le 3.13, et les paquets ne s'y installent plus.
if [[ -x $VenvPython ]] && ! "$VenvPython" -c 'import sys; sys.exit(sys.version_info < (3, 14))' 2>/dev/null; then
  Say 'Environnement .venv fait avec un Python plus ancien que 3.14 : il est refait'
  rm -rf "$Repo/.venv"
fi
if [[ ! -x $VenvPython ]]; then
  Py=$(Find_Python) || Stop_With "Python 3.14 ou plus recent introuvable. L'installer (catalogue logiciel de la banque), puis ouvrir une nouvelle fenetre du Terminal."
  Say "$($Py --version) : creation de l'environnement .venv"
  Step 'creation de .venv' "$Py" -m venv .venv
fi

# 3. Paquets : installes par uv au premier lancement et quand pyproject.toml change
Hash() { shasum -a 256 "$1" | cut -d' ' -f1 }
marker=$Repo/.venv/installed-pyproject.txt
extras='.[web]'
:
Lock=$Repo/uv.lock
# uv.lock fige les versions : le marqueur en tient compte, sinon un verrou plus recent ne reinstallerait rien.
wanted=$(Hash pyproject.toml)
[[ -f $Lock ]] && wanted="$wanted-$(Hash "$Lock")"
wanted="$wanted-$extras-uv"
installed=
[[ -f $marker ]] && installed=$(<$marker)
BankRetry=$Repo/.venv/banque-a-reprendre.txt
Find_Uv() {
  if [[ -x $Bin/uv ]]; then print -r -- "$Bin/uv"; else command -v uv 2>/dev/null; fi
}
# Certificats de la banque, pris dans le trousseau du poste : --system-certs ; --native-tls pour un uv plus ancien
Tls_Flag() { if "$1" pip install --help 2>/dev/null | grep -q -- --system-certs; then print -- --system-certs; else print -- --native-tls; fi }
# Miroir et proxy passent par l'environnement, jamais par la ligne de commande : le jeton qui peut se trouver dans
# l'adresse n'apparait alors ni dans les traces, ni dans la liste des processus du poste. Le tout dans un sous-shell :
# l'application ne recoit ni le miroir ni le proxy.
(
  if [[ $installed != $wanted ]]; then
    export UV_PYTHON_DOWNLOADS=never          # le poste n'a pas internet : uv se sert du Python deja installe
    if [[ -n $IndexUrl ]]; then export UV_INDEX_URL=$IndexUrl PIP_INDEX_URL=$IndexUrl; fi
    if [[ -n $Proxy ]]; then export HTTP_PROXY=$Proxy HTTPS_PROXY=$Proxy PIP_PROXY=$Proxy; fi
    # uv n'est pas livre avec Python : s'il est deja sur le poste on s'en sert, sinon on le pose dans .venv par le meme
    # miroir que les paquets. C'est le seul endroit ou pip sert encore, et seulement pour aller chercher uv.
    Uv=$(Find_Uv)
    if [[ -n $Uv ]]; then
      [[ $Uv == $Bin/uv ]] || Say "uv trouve sur le poste : $Uv"
    else
      Say "Installation de uv (l'installeur de paquets)"
      if ! "$VenvPython" -m pip install --disable-pip-version-check uv || [[ ! -x $Bin/uv ]]; then
        Show_Diagnostic
        Stop_With "Echec : installation de uv. Le miroir doit servir le paquet uv ; envoyer les lignes ci-dessus au support (le jeton y est masque)."
      fi
      Uv=$Bin/uv
    fi
    # Les versions viennent de uv.lock, celles que le poste de developpement a figees : le poste installe la meme chose,
    # et non ce que le miroir a de plus recent le jour ou on lance. Sans empreintes : le miroir interne peut reconstruire
    # un paquet, et une empreinte qui ne correspond pas arreterait tout pour une difference qui ne change rien.
    locked=0
    Frozen=$Repo/.venv/paquets-verrouilles.txt
    if [[ -f $Lock ]]; then
      exportArgs=(export --frozen --no-emit-project --no-hashes --quiet -o "$Frozen")
      inner=${extras#*\[}; inner=${inner%\]}
      for name in ${(s:,:)inner}; do exportArgs+=(--extra $name); done
      if "$Uv" $exportArgs && [[ -f $Frozen ]]; then locked=1
      else Warn "  uv.lock n'a pas pu etre lu : les versions seront resolues librement."; fi
    fi
    TlsFlag=$(Tls_Flag "$Uv")
    if [[ -n $IndexUrl ]]; then depuis="depuis le miroir $(Hide_Secret "$IndexUrl")"; else depuis='depuis internet (quelques minutes la premiere fois)'; fi
    if [[ -n $Proxy ]]; then Say "Par le proxy $(Hide_Secret "$Proxy")"; fi
    if (( locked )); then
      Say "Installation des paquets aux versions de uv.lock, $depuis"
      uvArgs=(pip install --python "$VenvPython" -r "$Frozen" $TlsFlag)
    else
      Say "Installation des paquets $depuis"
      uvArgs=(pip install --python "$VenvPython" -e "$extras" $TlsFlag)
    fi
    if ! "$Uv" $uvArgs; then
      Show_Diagnostic
      Stop_With "Echec : installation des paquets. Voir le diagnostic ci-dessus ; envoyer ces lignes (le jeton y est masque)."
    fi
    if (( locked )); then
      # Le verrou ne porte que les dependances : le projet lui-meme s'installe ensuite, sans y toucher.
      if ! "$Uv" pip install --python "$VenvPython" --no-deps -e . $TlsFlag; then
        Show_Diagnostic
        Stop_With "Echec : installation du projet lui-meme. Voir le diagnostic ci-dessus."
      fi
    fi
    print -rn -- "$wanted" > "$marker"
  fi

  # 3 bis. Paquets de la banque : ils ne sont que sur ses depots, jamais installes depuis internet (ces noms y sont
  # libres). Cherches dans chaque depot connu du poste : le miroir, puis ceux de deploiement-bnp.psd1, avec l'identifiant
  # du miroir quand c'est le meme serveur. Sans bloquer : s'il en manque un, l'application tourne sans lui
  # (ia-project-hub check le dit), et il est recherche a chaque lancement jusqu'a ce qu'il arrive.
  if [[ -n $IndexUrl && ( $installed != $wanted || -f $BankRetry ) ]]; then
    Uv=$(Find_Uv)
    TlsFlag=$(Tls_Flag "$Uv")
    indexes=("$IndexUrl")
    login= authority=
    if [[ $IndexUrl =~ '^https?://([^@/]+)@([^/]+)' ]]; then login=$match[1]; authority=$match[2]; fi
    if [[ -f $HOME/deploiement-bnp.psd1 ]]; then
      for url in ${=$(Psd1_Value "$HOME/deploiement-bnp.psd1" UV_INDEX)}; do
        [[ $url =~ '^(https?://)([^@/]+)/(.*)$' ]] || continue
        if [[ -n $login && $match[2] == $authority ]]; then url="$match[1]$login@$match[2]/$match[3]"; fi
        indexes+=("$url")
      done
    fi
    typeset -A seen
    uniques=()
    for index in $indexes; do
      key=${$(Hide_Secret "$index")%/}
      if [[ -z ${seen[$key]} ]]; then seen[$key]=1; uniques+=("$index"); fi
    done
    if [[ -n $Proxy ]]; then export HTTP_PROXY=$Proxy HTTPS_PROXY=$Proxy; fi
    missing=()
    for bank in 'cto-office|modele de langage' 'sso-cib|SSO de la banque'; do
      name=${bank%%|*}; label=${bank#*|}
      tries=()
      found=0
      for index in $uniques; do
        # l'adresse (et son jeton) passe par l'environnement, jamais par la ligne de commande
        if out=$(UV_INDEX_URL=$index "$Uv" pip install --python "$VenvPython" "$name" $TlsFlag 2>&1); then
          Say "$name ($label) installe depuis $(Hide_Secret "$index")"
          found=1
          break
        fi
        case $out in
          *403*) why='acces refuse (403)' ;;
          *401*) why='identifiant refuse (401)' ;;
          *'not found in the package registry'*) why=absent ;;
          *) why=echec ;;
        esac
        tries+=("$why dans $(Hide_Secret "$index")")
      done
      if (( ! found )); then
        missing+=($name)
        Warn "  $name indisponible ($label) : ${(j: ; :)tries}."
      fi
    done
    if (( $#missing )); then
      Warn "  L'application tourne sans (ia-project-hub check le dit). Un 403 se regle par le droit de lecture sur l'Artifactory (CTO Office) ; nouvel essai a chaque lancement."
      print -rl -- $missing > "$BankRetry"
    else
      rm -f "$BankRetry"
    fi
  fi
) || exit $?

# -Reset n'efface jamais la base d'une application : elle est mise de cote dans data/backups, datee.
mettre_de_cote() {
  local aside=(data/$1*(N.))
  (( $#aside )) || return 0
  local backups=$Repo/data/backups stamp=$(date +%Y%m%d-%H%M%S) f
  mkdir -p "$backups"
  for f in $aside; do mv "$f" "$backups/avant-reset-$stamp-${f:t}"; done
  Say "Base mise de cote dans $backups (avant-reset-$stamp-...) ; une base neuve est creee"
}

# 4. Reglages et base
if [[ ! -f .env ]]; then cp .env.example .env; Say '.env cree depuis .env.example'; fi
mkdir -p data
Cli=$Bin/ia-project-hub
Db=$Repo/data/ia_project_hub.db
# -Reset n'efface jamais la base (10/10/2026, le responsable du kit : "on fait bien gaffe a jamais supprimer cette base") : elle est
# mise de cote dans data/backups, datee, et une base neuve est creee.
if (( Reset )); then mettre_de_cote 'ia_project_hub.db'; fi
if [[ ! -f $Db ]]; then
    Say 'Base : creation'
    Step 'creation de la base' "$Cli" seed-demo
else
    Say 'Base : mise a jour des tables (ce qui a ete modifie est garde ; -Reset pour repartir de zero)'
    Step 'creation de la base' "$Cli" init-db
fi
if (( SetupOnly )); then Say 'Pret. Relancer sans -SetupOnly pour demarrer.'; exit 0; fi

# 5. Lancer, ouvrir le navigateur quand l'application repond
Url=http://localhost:$Port
EnvFile=$Repo/.env
print ''
Warn "  Reglages de l'application (lus au demarrage seulement) :"
print -r -- "      $EnvFile"
print -r -- "      pour le modifier :  open -e ${(q)EnvFile}"
Warn '  Apres un changement : Ctrl+C dans cette fenetre pour arreter, puis relancer :'
print -r -- "      $Relaunch"
print ''
Say "Demarrage sur $Url  (Ctrl+C pour arreter)"
"$Bin/uvicorn" 'ia_project_hub.ui_web.app:create_app' --factory --host 127.0.0.1 --port "$Port" &
server=$!
trap 'kill $server 2>/dev/null' EXIT
trap 'kill $server 2>/dev/null; exit 130' INT TERM
ready=0
for i in {1..60}; do
  kill -0 $server 2>/dev/null || break
  if curl -fsS --noproxy '*' -m 2 -o /dev/null "$Url/health" 2>/dev/null; then ready=1; break; fi
  sleep 0.5
done
if (( ! ready )); then
  kill $server 2>/dev/null
  Stop_With "L'application n'a pas demarre (port $Port deja pris ? relancer avec -Port $(( Port + 1000 ))). Le message ci-dessus donne la raison."
fi
print ''
print -P -r -- "%F{green}IA Project Hub tourne sur $Url%f"
Warn "Reglages : $EnvFile  -  apres un changement, Ctrl+C ici puis : $Relaunch"
if (( ! NoBrowser )); then open "$Url"; fi
wait $server
