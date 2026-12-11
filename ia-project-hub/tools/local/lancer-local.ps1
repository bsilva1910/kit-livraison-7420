<#
Lance IA Project Hub sur le poste, sans Docker et sans VM (Windows PowerShell 5.1 ou PowerShell 7).
La base est un simple fichier (data\ia_project_hub.db) ; les pages sont celles de site\, fabriquees sur le poste de developpement.

    powershell -ExecutionPolicy Bypass -File tools\local\lancer-local.ps1

A la premiere execution : cree .env (copie de .env.example), l'environnement Python .venv, installe les paquets,
cree la base. Les fois suivantes : lance directement.
Ctrl+C arrete l'application.

  -IndexUrl <adresse>  miroir interne des paquets Python (sinon PYPI_MIRROR de valeurs-bnp.psd1, sinon internet)
  -Proxy <adresse>     proxy pour atteindre le miroir, ex. http://proxy:8080 (sinon PIP_PROXY de valeurs-bnp.psd1)
  -Diagnostic          verifie seulement l'acces au miroir (fichier de valeurs, nom du serveur, reponse, proxy)
  -Port <n>            port local (8801 par defaut : le port reserve a cette application)
  -Reset               remet la demonstration a son etat de depart (l'ancienne base est mise de cote dans data\backups)
  -NoBrowser           n'ouvre pas le navigateur
  -SetupOnly           prepare tout sans lancer l'application
#>
param(
    [string]$IndexUrl = '',
    [string]$Proxy = '',
    [switch]$Diagnostic,
    [int]$Port = 8801,
    [switch]$Reset,
    [switch]$NoBrowser,
    [switch]$SetupOnly
)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $Repo
function Test-LocalPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return $false }
    if ($Path.StartsWith('\\')) { return $false }
    $root = [IO.Path]::GetPathRoot($Path)
    if (-not $root) { return $false }
    $drive = Get-PSDrive -Name $root.Substring(0, 1) -ErrorAction SilentlyContinue
    if ($drive -and $drive.DisplayRoot -and $drive.DisplayRoot.StartsWith('\\')) { return $false }
    return $true
}
if (-not (Test-LocalPath $Repo)) {
    Write-Host "Attention : le depot est sur un lecteur reseau ($Repo). Python y est lent et l'environnement .venv casse souvent." -ForegroundColor Yellow
    $maison = @($env:USERPROFILE, $(if ($env:LOCALAPPDATA) { Split-Path -Parent (Split-Path -Parent $env:LOCALAPPDATA) }),
                $(if ($env:USERNAME) { Join-Path 'C:\Users' $env:USERNAME })) |
                Where-Object { $_ -and (Test-LocalPath $_) -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
    $LocalTarget = Join-Path $(if ($maison) { $maison } else { $env:USERPROFILE }) 'ia-project-hub'
    Write-Host '  Deplacer le dossier en local, supprimer .venv, puis relancer de la-bas :' -ForegroundColor Yellow
    Write-Host ("  Move-Item -LiteralPath '{0}' '{1}'" -f $Repo, $LocalTarget) -ForegroundColor Yellow
    Write-Host ("  Remove-Item -Recurse -Force '{0}\.venv' -ErrorAction SilentlyContinue" -f $LocalTarget) -ForegroundColor Yellow
}
$OnWindows = [IO.Path]::DirectorySeparatorChar -eq '\'
$Bin = if ($OnWindows) { Join-Path $Repo '.venv\Scripts' } else { Join-Path $Repo '.venv/bin' }
$Exe = if ($OnWindows) { '.exe' } else { '' }
$VenvPython = Join-Path $Bin "python$Exe"

function Say([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Stop-With([string]$Text) { Write-Host ''; Write-Host $Text -ForegroundColor Red; exit 1 }
function Invoke-Step([string]$Label, [scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) { Stop-With "Echec : $Label (code $LASTEXITCODE). Le message ci-dessus donne la raison." }
}

# 1. Valeurs du poste (miroir interne, proxy) et diagnostic d'acces (sans Python)
function Hide-Secret([string]$Url) { $Url -replace '//[^@/]+@', '//***@' }  # identifiant et jeton jamais affiches
$ValuesNote = 'pas de fichier valeurs-bnp.psd1 a la racine du depot (modele : valeurs-bnp.example.psd1)'
if (Test-Path -LiteralPath 'valeurs-bnp.psd1') {
    try {
        $values = Import-PowerShellDataFile 'valeurs-bnp.psd1'
        $ValuesNote = 'valeurs-bnp.psd1 lu'
        if (-not $IndexUrl -and $values.ContainsKey('PYPI_MIRROR')) {
            if ("$($values.PYPI_MIRROR)" -match 'https?://[^\s''"]+') { $IndexUrl = $Matches[0] }
            else { $ValuesNote = 'valeurs-bnp.psd1 lu, mais PYPI_MIRROR ne contient pas d''adresse https://' }
        }
        if (-not $Proxy -and $values.ContainsKey('PIP_PROXY') -and "$($values.PIP_PROXY)" -match 'https?://[^\s''"]+') { $Proxy = $Matches[0] }
    } catch { $ValuesNote = "valeurs-bnp.psd1 illisible : $(Hide-Secret $_.Exception.Message) (verifier les apostrophes autour de l'adresse)" }
}
# Le modele rempli sur place ne sert a rien : il porte un autre nom, et une livraison le remplacerait.
if (-not (Test-Path -LiteralPath 'valeurs-bnp.psd1') -and (Test-Path -LiteralPath 'valeurs-bnp.example.psd1') -and
    (Select-String -LiteralPath 'valeurs-bnp.example.psd1' -Pattern 'PYPI_MIRROR\s*=\s*''https?://[^.]' -Quiet)) {
    $ValuesNote = 'le modele valeurs-bnp.example.psd1 a ete rempli, mais seul valeurs-bnp.psd1 est lu : Rename-Item .\valeurs-bnp.example.psd1 valeurs-bnp.psd1'
}
function Show-Diagnostic {
    Write-Host ''
    Write-Host 'Diagnostic de l''acces aux paquets Python' -ForegroundColor Yellow
    Write-Host "  Fichier de valeurs : $ValuesNote"
    if (-not $IndexUrl) {
        Write-Host '  Miroir : aucun (internet direct). Sans internet sur le poste, l''installation des paquets echouera.'
        Write-Host '    Copy-Item .\valeurs-bnp.example.psd1 .\valeurs-bnp.psd1   puis y ecrire PYPI_MIRROR (ou passer -IndexUrl).'
        return
    }
    Write-Host "  Miroir : $(Hide-Secret $IndexUrl)"
    $hostName = ([Uri]$IndexUrl).Host
    try { $ip = [Net.Dns]::GetHostAddresses($hostName) | Select-Object -First 1; Write-Host "  Nom du serveur : $hostName -> $ip" }
    catch { Write-Host "  Nom du serveur : $hostName introuvable en direct (le navigateur passe sans doute par un proxy : option -Proxy)" }
    # uv installe les paquets, hatchling construit le projet : le miroir doit servir les deux.
    foreach ($package in 'uv', 'hatchling') {
        $probe = ($IndexUrl -replace '//[^@/]+@', '//').TrimEnd('/') + "/$package/"
        try { $r = Invoke-WebRequest -UseBasicParsing -Uri $probe -TimeoutSec 15; Write-Host "  Reponse directe du miroir pour $package : $($r.StatusCode)" }
        catch {
            $code = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 0 }
            if ($code -in 401, 403) { Write-Host "  Reponse directe du miroir pour $package : $code (serveur joignable, connexion demandee : jeton)" }
            elseif ($code -eq 404) { Write-Host "  Reponse directe du miroir pour $package : 404 (le miroir ne sert pas ce paquet : le demander au support)" }
            else { Write-Host "  Reponse directe du miroir pour $package : echec ($($_.Exception.Message))" }
        }
    }
    Write-Host "  Proxy utilise par le script : $(if ($Proxy) { Hide-Secret $Proxy } else { 'aucun' })"
    try {
        $ie = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction Stop
        if ($ie.ProxyEnable -eq 1 -and $ie.ProxyServer) { Write-Host "  Proxy du navigateur : $($ie.ProxyServer)  -> essayer -Proxy http://$($ie.ProxyServer -replace '^.*?=|;.*$', '')" }
        if ($ie.AutoConfigURL) { Write-Host "  Configuration automatique du proxy : $($ie.AutoConfigURL) (demander l'adresse du proxy au support)" }
    } catch { }
}
if ($Diagnostic) { Show-Diagnostic; exit 0 }

# 2. Trouver Python 3.14 ou plus recent (l'alias du Microsoft Store n'est pas un vrai Python)
function Find-Python {
    foreach ($candidate in @(@('python'), @('py', '-3'), @('python3'))) {
        $cmd = Get-Command $candidate[0] -ErrorAction SilentlyContinue
        if (-not $cmd -or $cmd.Source -like '*\WindowsApps\*') { continue }
        $args1 = @($candidate | Select-Object -Skip 1)
        $version = & $cmd.Source @args1 -c "import sys; print('.'.join(map(str, sys.version_info[:2])))" 2>$null
        if ($LASTEXITCODE -eq 0 -and $version) { return @{ Path = $cmd.Source; Args = $args1; Version = "$version".Trim() } }
    }
    return $null
}
# Un .venv fait avec un Python plus ancien que 3.14 (postes installes avant le 25/11/2026) est refait : la banque ne
# supporte plus le 3.13, et les paquets ne s'y installent plus.
if (Test-Path -LiteralPath $VenvPython) {
    & $VenvPython -c "import sys; sys.exit(sys.version_info < (3, 14))" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Say 'Environnement .venv fait avec un Python plus ancien que 3.14 : il est refait'
        Remove-Item -LiteralPath (Join-Path $Repo '.venv') -Recurse -Force
    }
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    $py = Find-Python
    if (-not $py) {
        Stop-With ("Python introuvable. Installer Python 3.14 ou plus recent (catalogue logiciel de la banque), en cochant " +
                   "'Add python.exe to PATH', puis fermer et rouvrir PowerShell.")
    }
    $major, $minor = $py.Version.Split('.') | ForEach-Object { [int]$_ }
    if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 14)) { Stop-With "Python $($py.Version) trouve : il faut 3.14 ou plus recent." }
    Say "Python $($py.Version) : creation de l'environnement .venv"
    $venvArgs = @($py.Args) + @('-m', 'venv', '.venv')
    Invoke-Step 'creation de .venv' { & $py.Path @venvArgs }
}

# 3. Paquets : installes par uv au premier lancement et quand pyproject.toml change
$sha = [Security.Cryptography.SHA256]::Create()
$wanted = ([BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes((Join-Path $Repo 'pyproject.toml'))))).Replace('-', '')
$marker = Join-Path (Join-Path $Repo '.venv') 'installed-pyproject.txt'
$extras = '.[web]'
$Lock = Join-Path $Repo 'uv.lock'
# uv.lock fige les versions : le marqueur en tient compte, sinon un verrou plus recent ne reinstallerait rien.
if (Test-Path -LiteralPath $Lock) {
    $wanted = "$wanted-" + ([BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($Lock)))).Replace('-', '')
}
$wanted = "$wanted-$extras-uv"
$done = if (Test-Path -LiteralPath $marker) { ([IO.File]::ReadAllText($marker)).Trim() } else { '' }
if ($done -ne $wanted) {
    # Miroir et proxy passent par l'environnement, jamais par la ligne de commande : le jeton qui peut se
    # trouver dans l'adresse n'apparait alors ni dans les traces, ni dans la liste des processus du poste.
    $env:UV_PYTHON_DOWNLOADS = 'never'          # le poste n'a pas internet : uv se sert du Python deja installe
    if ($IndexUrl) { $env:UV_INDEX_URL = $IndexUrl; $env:PIP_INDEX_URL = $IndexUrl }
    if ($Proxy) { $env:HTTP_PROXY = $Proxy; $env:HTTPS_PROXY = $Proxy; $env:PIP_PROXY = $Proxy }

    # Les paquets sont installes par uv, comme partout ailleurs sur ce projet. uv n'est pas livre avec Python :
    # s'il est deja sur le poste on s'en sert, sinon on le pose dans .venv par le meme miroir que les paquets.
    # C'est le seul endroit ou pip sert encore, et seulement pour aller chercher uv.
    $Uv = Join-Path $Bin "uv$Exe"
    if (-not (Test-Path -LiteralPath $Uv)) {
        $onPath = Get-Command 'uv' -ErrorAction SilentlyContinue
        if ($onPath) { $Uv = $onPath.Source; Say "uv trouve sur le poste : $($onPath.Source)" }
        else {
            Say 'Installation de uv (l''installeur de paquets)'
            & $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', 'uv')
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Uv)) {
                Show-Diagnostic
                Stop-With ("Echec : installation de uv (code $LASTEXITCODE). Le miroir doit servir le paquet uv ; " +
                           "envoyer les lignes ci-dessus au support (le jeton y est masque).")
            }
        }
    }

    # Les versions viennent de uv.lock, celles que le poste de developpement a figees : le poste installe la meme chose, et non
    # ce que le miroir a de plus recent le jour ou on lance. uv ecrit d'abord le verrou en liste de versions.
    # Sans empreintes : le miroir interne peut reconstruire un paquet, et une empreinte qui ne correspond pas
    # arreterait tout pour une difference qui ne change rien. Les versions, elles, sont exactes.
    $locked = $false
    $Frozen = Join-Path (Join-Path $Repo '.venv') 'paquets-verrouilles.txt'
    if (Test-Path -LiteralPath $Lock) {
        $exportArgs = @('export', '--frozen', '--no-emit-project', '--no-hashes', '--quiet', '-o', $Frozen)
        if ($extras -match '\[(.+)\]') { foreach ($name in $Matches[1].Split(',')) { $exportArgs += @('--extra', $name.Trim()) } }
        & $Uv @exportArgs
        $locked = ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $Frozen))
        if (-not $locked) {
            Write-Host '  uv.lock n''a pas pu etre lu : les versions seront resolues librement.' -ForegroundColor Yellow
        }
    }
    # pip install -r, et non pip sync : sync desinstallerait tout ce qui n'est pas dans le verrou, dont le uv
    # pose dans .venv, que Windows ne laisse pas supprimer pendant qu'il tourne.
    # Certificats de la banque, pris dans le magasin de Windows : --system-certs depuis que uv a deprecie --native-tls
    # (07/10/2026, avertissement sur le poste) ; --native-tls pour un uv plus ancien deja installe sur le poste.
    $TlsFlag = '--native-tls'
    if ($OnWindows) {
        try { $aide = & { $ErrorActionPreference = 'Continue'; & $Uv pip install --help 2>&1 | Out-String }; if ($aide.Contains('--system-certs')) { $TlsFlag = '--system-certs' } } catch { }
    }
    $uvArgs = if ($locked) { @('pip', 'install', '--python', $VenvPython, '-r', $Frozen) }
              else { @('pip', 'install', '--python', $VenvPython, '-e', $extras) }
    if ($OnWindows) { $uvArgs += $TlsFlag }
    $depuis = if ($IndexUrl) { "depuis le miroir $(Hide-Secret $IndexUrl)" } else { 'depuis internet (quelques minutes la premiere fois)' }
    Say $(if ($locked) { "Installation des paquets aux versions de uv.lock, $depuis" } else { "Installation des paquets $depuis" })
    if ($Proxy) { Say "Par le proxy $(Hide-Secret $Proxy)" }
    & $Uv @uvArgs
    if ($LASTEXITCODE -ne 0) {
        Show-Diagnostic
        Stop-With "Echec : installation des paquets (code $LASTEXITCODE). Voir le diagnostic ci-dessus ; envoyer ces lignes (le jeton y est masque)."
    }
    if ($locked) {
        # Le verrou ne porte que les dependances : le projet lui-meme s'installe ensuite, sans y toucher.
        $projectArgs = @('pip', 'install', '--python', $VenvPython, '--no-deps', '-e', '.')
        if ($OnWindows) { $projectArgs += $TlsFlag }
        & $Uv @projectArgs
        if ($LASTEXITCODE -ne 0) {
            Show-Diagnostic
            Stop-With "Echec : installation du projet lui-meme (code $LASTEXITCODE). Voir le diagnostic ci-dessus."
        }
    }
    [IO.File]::WriteAllText($marker, $wanted)
}

# 3 bis. Librairies du CTO Office (comme GovCo) : cto-office (modele de langage, 19/10/2026) et sso-cib (SSO de la
# banque, 20/10/2026) ne sont que sur les depots de la banque ; le depot en designe des doublures pour le poste de
# developpement, jamais installees ici (extras llm et sso non demandes ci-dessus). Les vrais paquets sont cherches dans
# chaque depot connu du poste : le miroir, puis
# les depots de deploiement-bnp.psd1 (07/10/2026 : le miroir repondait 403, acces refuse, et ces paquets vivent souvent
# dans le depot de l'equipe), avec l'identifiant du miroir quand c'est le meme serveur. Sans bloquer : s'il en manque un,
# l'application tourne sans lui (ia-project-hub check le dit), et il est recherche a chaque lancement jusqu'a ce qu'il arrive
# (un droit de lecture accorde plus tard est pris tout seul). Jamais depuis internet : ces noms y sont libres.
$BankRetry = Join-Path (Join-Path $Repo '.venv') 'banque-a-reprendre.txt'
if ($IndexUrl -and ($done -ne $wanted -or (Test-Path -LiteralPath $BankRetry))) {
    if (-not $Uv) {
        $Uv = Join-Path $Bin "uv$Exe"
        if (-not (Test-Path -LiteralPath $Uv)) { $onPath = Get-Command 'uv' -ErrorAction SilentlyContinue; $Uv = if ($onPath) { $onPath.Source } else { $null } }
    }
    if (-not $TlsFlag) {
        $TlsFlag = '--native-tls'
        if ($OnWindows -and $Uv) {
            try { $aide = & { $ErrorActionPreference = 'Continue'; & $Uv pip install --help 2>&1 | Out-String }; if ($aide.Contains('--system-certs')) { $TlsFlag = '--system-certs' } } catch { }
        }
    }
    $indexes = @($IndexUrl)
    $login = [regex]::Match($IndexUrl, '^https?://([^@/]+)@([^/]+)')
    $deploiement = Join-Path $(if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }) 'deploiement-bnp.psd1'
    if (Test-Path -LiteralPath $deploiement) {
        try { $deploy = Import-PowerShellDataFile $deploiement } catch { $deploy = @{} }
        foreach ($url in @("$($deploy.UV_INDEX)" -split '\s+' | Where-Object { $_ -match '^https?://[^@/]+/' })) {
            if ($login.Success -and ([Uri]$url).Authority -eq $login.Groups[2].Value) {
                $parts = [regex]::Match($url, '^(https?://)(.*)$'); $url = $parts.Groups[1].Value + $login.Groups[1].Value + '@' + $parts.Groups[2].Value
            }
            $indexes += $url
        }
    }
    $seen = @{}; $indexes = @($indexes | Where-Object { $k = (Hide-Secret $_).TrimEnd('/'); if ($seen.ContainsKey($k)) { $false } else { $seen[$k] = $true; $true } })
    if ($Proxy) { $env:HTTP_PROXY = $Proxy; $env:HTTPS_PROXY = $Proxy }
    $before = $env:UV_INDEX_URL; $missing = @()
    try {
        foreach ($bank in @(@('cto-office', 'modele de langage'), @('sso-cib', 'SSO de la banque'))) {
            $tries = @(); $found = $false
            foreach ($index in $indexes) {
                # l'adresse (et son jeton) passe par l'environnement, jamais par la ligne de commande
                $env:UV_INDEX_URL = $index
                $bankArgs = @('pip', 'install', '--python', $VenvPython, $bank[0])
                if ($OnWindows) { $bankArgs += $TlsFlag }
                $out = & { $ErrorActionPreference = 'Continue'; & $Uv @bankArgs 2>&1 | Out-String }
                if ($LASTEXITCODE -eq 0) { Say "$($bank[0]) ($($bank[1])) installe depuis $(Hide-Secret $index)"; $found = $true; break }
                $why = if ($out -match '\b403\b') { 'acces refuse (403)' } elseif ($out -match '\b401\b') { 'identifiant refuse (401)' }
                       elseif ($out -match 'not found in the package registry') { 'absent' } else { 'echec' }
                $tries += ('{0} dans {1}' -f $why, (Hide-Secret $index))
            }
            if (-not $found) {
                $missing += $bank[0]
                Write-Host ("  {0} indisponible ({1}) : {2}." -f $bank[0], $bank[1], ($tries -join ' ; ')) -ForegroundColor Yellow
            }
        }
    } finally { if ($null -eq $before) { Remove-Item Env:UV_INDEX_URL -ErrorAction SilentlyContinue } else { $env:UV_INDEX_URL = $before } }
    if ($missing) {
        Write-Host '  L''application tourne sans (ia-project-hub check le dit). Un 403 se regle par le droit de lecture sur l''Artifactory (CTO Office) ; nouvel essai a chaque lancement.' -ForegroundColor Yellow
        [IO.File]::WriteAllText($BankRetry, ($missing -join "`n"))
    } elseif (Test-Path -LiteralPath $BankRetry) { Remove-Item -LiteralPath $BankRetry -Force }
}

# 4. Reglages et base
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item '.env.example' '.env'; Say '.env cree depuis .env.example' }
New-Item -ItemType Directory -Force -Path (Join-Path $Repo 'data') | Out-Null
$Cli = Join-Path $Bin "ia-project-hub$Exe"
$Db = Join-Path (Join-Path $Repo 'data') 'ia_project_hub.db'
# -Reset n'efface jamais la base (10/10/2026, le responsable du kit : "on fait bien gaffe a jamais supprimer cette base") : elle est
# mise de cote dans data\backups, datee, et une base neuve est creee.
if ($Reset -and (Test-Path -LiteralPath $Db)) {
    $backups = Join-Path (Join-Path $Repo 'data') 'backups'
    New-Item -ItemType Directory -Force -Path $backups | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    foreach ($f in (Get-ChildItem -LiteralPath (Join-Path $Repo 'data') -Filter 'ia_project_hub.db*' -File)) {
        Move-Item -LiteralPath $f.FullName -Destination (Join-Path $backups ('avant-reset-{0}-{1}' -f $stamp, $f.Name))
    }
    Say "Base mise de cote dans $backups (avant-reset-$stamp-...) : une base neuve va etre creee"
}
if (-not (Test-Path -LiteralPath $Db)) {
    Say 'Base : creation'
    Invoke-Step 'creation de la base' { & $Cli seed-demo }
} else {
    Say 'Base : mise a jour des tables (ce qui a ete modifie est garde ; -Reset pour repartir de zero)'
    Invoke-Step 'creation de la base' { & $Cli init-db }
}
if ($SetupOnly) { Say 'Pret. Relancer sans -SetupOnly pour demarrer.'; exit 0 }

# 5. Lancer, ouvrir le navigateur quand l'application repond
$Url = "http://localhost:$Port"
# Ou changer un reglage, et comment relancer apres (repris de GovCo, 08/10/2026, le responsable du kit : "je veux voir clairement ou
# sont les variables a modifier et comment lancer l'app si je dois l'arreter apres un changement de variable")
$EnvFile = Join-Path $Repo '.env'
$Relaunch = 'powershell -ExecutionPolicy Bypass -File "{0}"' -f (Join-Path $PSScriptRoot 'lancer-local.ps1')
Write-Host ''
Write-Host '  Reglages de l''application (lus au demarrage seulement) :' -ForegroundColor Yellow
Write-Host "      $EnvFile"
Write-Host "      pour le modifier :  notepad `"$EnvFile`""
Write-Host '  Apres un changement : Ctrl+C dans cette fenetre pour arreter, puis relancer :' -ForegroundColor Yellow
Write-Host "      $Relaunch"
Write-Host ''
Say "Demarrage sur $Url  (Ctrl+C pour arreter)"
# -WorkingDirectory est indispensable : sans lui, Start-Process demarre uvicorn dans le dossier courant du
# processus, qui ne suit pas le Set-Location du script. DATABASE_URL etant relatif (data\ia_project_hub.db), l'application
# lisait alors une autre base que celle que seed-demo venait de remplir : ecran de connexion vide, puis 401.
$server = Start-Process -FilePath (Join-Path $Bin "uvicorn$Exe") -NoNewWindow -PassThru -WorkingDirectory $Repo `
    -ArgumentList @('ia_project_hub.ui_web.app:create_app', '--factory', '--host', '127.0.0.1', '--port', "$Port")
$ready = $false
for ($i = 0; $i -lt 60 -and -not $server.HasExited; $i++) {
    try { Invoke-WebRequest -UseBasicParsing -Uri "$Url/health" -TimeoutSec 2 | Out-Null; $ready = $true; break } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force }
    Stop-With "L'application n'a pas demarre (port $Port deja pris ? relancer avec -Port 8810). Le message ci-dessus donne la raison."
}
Write-Host ''
Write-Host "IA Project Hub tourne sur $Url" -ForegroundColor Green
Write-Host "Reglages : $EnvFile  -  apres un changement, Ctrl+C ici puis : $Relaunch" -ForegroundColor Yellow
if (-not $NoBrowser -and $OnWindows) { Start-Process $Url }
try { Wait-Process -Id $server.Id } finally { if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force } }
