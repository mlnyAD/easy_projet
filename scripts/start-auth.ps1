

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot

Set-Location $projectRoot

# ----------------------------------------------------------------------
# Authentification réelle
# ----------------------------------------------------------------------

$env:EASY_PROJET_DEV_AUTO_LOGIN = "0"
$env:EASY_PROJET_DEV_AUTO_LOGIN_EMAIL = ""

Write-Host "Mode authentification reelle"
Write-Host ""

# ----------------------------------------------------------------------
# Répertoire des journaux
# ----------------------------------------------------------------------

$varDirectory = Join-Path $projectRoot "var"

if (-not (Test-Path $varDirectory)) {
    New-Item `
        -ItemType Directory `
        -Path $varDirectory `
        -Force `
        | Out-Null
}

$cloudflaredStdout = Join-Path $varDirectory "cloudflared.out.log"
$cloudflaredStderr = Join-Path $varDirectory "cloudflared.err.log"

# Un nom différent à chaque démarrage préserve les anciens journaux
# du service de messagerie.
$runIdentifier = [guid]::NewGuid().ToString("N")

$emailWorkerStdout = Join-Path `
    $varDirectory `
    "communication-worker-$runIdentifier.out.log"

$emailWorkerStderr = Join-Path `
    $varDirectory `
    "communication-worker-$runIdentifier.err.log"

$cloudflaredProcess = $null
$emailWorkerProcess = $null

try {
    # ------------------------------------------------------------------
    # Tunnel Cloudflare
    # ------------------------------------------------------------------

    Write-Host "Demarrage du tunnel Cloudflare..."

    Remove-Item `
        $cloudflaredStdout `
        -Force `
        -ErrorAction SilentlyContinue

    Remove-Item `
        $cloudflaredStderr `
        -Force `
        -ErrorAction SilentlyContinue

    $cloudflaredProcess = Start-Process `
        -FilePath "cloudflared" `
        -ArgumentList @(
            "tunnel",
            "--url",
            "http://127.0.0.1:8000"
        ) `
        -RedirectStandardOutput $cloudflaredStdout `
        -RedirectStandardError $cloudflaredStderr `
        -PassThru `
        -WindowStyle Hidden

    Write-Host "Attente de l'URL publique Cloudflare..."

    $publicUrl = $null
    $timeoutSeconds = 30
    $startTime = Get-Date

    while (-not $publicUrl) {

        $elapsedSeconds = (
            (Get-Date) - $startTime
        ).TotalSeconds

        if ($elapsedSeconds -gt $timeoutSeconds) {
            throw (
                "Impossible de recuperer l'URL Cloudflare " +
                "apres $timeoutSeconds secondes."
            )
        }

        $logFiles = @(
            $cloudflaredStdout,
            $cloudflaredStderr
        )

        foreach ($logFile in $logFiles) {

            if (-not (Test-Path $logFile)) {
                continue
            }

            $match = Select-String `
                -Path $logFile `
                -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" `
                | Select-Object -First 1

            if ($match) {
                $publicUrl = (
                    [regex]::Match(
                        $match.Line,
                        "https://[a-z0-9-]+\.trycloudflare\.com"
                    )
                ).Value

                break
            }
        }

        if (-not $publicUrl) {
            Start-Sleep -Milliseconds 500
        }
    }

    $env:EASY_PROJET_PUBLIC_URL = $publicUrl

    Write-Host ""
    Write-Host "Tunnel Cloudflare actif :"
    Write-Host $publicUrl
    Write-Host ""

    # ------------------------------------------------------------------
    # Service de distribution des e-mails
    # ------------------------------------------------------------------

    Write-Host "Demarrage du service de messagerie..."

    # Utilise le Python trouvé dans le terminal, normalement celui
    # de l'environnement virtuel .venv activé.
    $pythonPath = (Get-Command python -ErrorAction Stop).Source

    $emailWorkerProcess = Start-Process `
        -FilePath $pythonPath `
        -ArgumentList @(
            "-u",
            "manage.py",
            "run_communication_email_worker"
        ) `
        -WorkingDirectory $projectRoot `
        -RedirectStandardOutput $emailWorkerStdout `
        -RedirectStandardError $emailWorkerStderr `
        -PassThru `
        -WindowStyle Hidden

    Write-Host "Service de messagerie lance."
    Write-Host "Journal : $emailWorkerStdout"
    Write-Host "Erreurs : $emailWorkerStderr"
    Write-Host ""

    # ------------------------------------------------------------------
    # Serveur Django
    # ------------------------------------------------------------------

    Write-Host "Demarrage Django sans auto-login..."
    Write-Host ""

    & $pythonPath manage.py runserver 127.0.0.1:8000
}
finally {
    # ------------------------------------------------------------------
    # Arrêt des processus démarrés par ce script
    # ------------------------------------------------------------------

    if ($emailWorkerProcess) {
        Write-Host ""
        Write-Host "Arret du service de messagerie..."

        Stop-Process `
            -Id $emailWorkerProcess.Id `
            -Force `
            -ErrorAction SilentlyContinue
    }

    if ($cloudflaredProcess) {
        Write-Host "Arret du tunnel Cloudflare..."

        Stop-Process `
            -Id $cloudflaredProcess.Id `
            -Force `
            -ErrorAction SilentlyContinue
    }
}