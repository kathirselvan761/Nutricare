param(
    [switch]$LockPredictions,
    [switch]$UseIsolatedPg,
    [switch]$BuildAndInstall,
    [switch]$LaunchApp,
    [switch]$WaitDaemon,
    [string]$DeviceSerial = ""
)

$ErrorActionPreference = "Stop"

$AndroidDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$MainBackendDir = Join-Path $AndroidDir "backend"
$ChatbotDir = Join-Path $AndroidDir "chatbot_service"
$MlRootDir = Join-Path $AndroidDir "ml_service"
$MlDeploymentDir = Join-Path $MlRootDir "deployment"
$AdbExe = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$JavaHome = "C:\Program Files\Android\Android Studio\jbr"
$PidFile = Join-Path $env:TEMP "nutricare_local_pids.json"
$LogDir = Join-Path $env:TEMP "nutricare_local_logs"

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

# Ensure we don't leave stale launcher-owned processes running
if (Test-Path $PidFile) {
    $stopScript = Join-Path $AndroidDir "STOP_NUTRICARE_LOCAL.ps1"
    if (Test-Path $stopScript) {
        & $stopScript | Out-Null
    }
}

# Verify Python virtual environments (prefer service-local venv, fallback to backend\venv)
$BackendPython = Join-Path $MainBackendDir "venv\Scripts\python.exe"
$MlPython = if (Test-Path (Join-Path $MlRootDir ".venv\Scripts\python.exe")) {
    Join-Path $MlRootDir ".venv\Scripts\python.exe"
} else {
    $BackendPython
}
$ChatbotPython = if (Test-Path (Join-Path $ChatbotDir ".venv312\Scripts\python.exe")) {
    Join-Path $ChatbotDir ".venv312\Scripts\python.exe"
} elseif (Test-Path (Join-Path $ChatbotDir ".venv\Scripts\python.exe")) {
    Join-Path $ChatbotDir ".venv\Scripts\python.exe"
} else {
    $BackendPython
}
foreach ($entry in @(
    @{ Name = "Backend"; Path = $BackendPython },
    @{ Name = "ML"; Path = $MlPython },
    @{ Name = "Chatbot"; Path = $ChatbotPython }
)) {
    if (-not (Test-Path $entry.Path)) {
        throw "$($entry.Name) Python venv not found at: $($entry.Path)"
    }
}

# Check for unrelated processes already listening on target ports
foreach ($port in @(8011, 8019, 8020)) {
    $existing = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($existing) {
        $owners = ($existing | Select-Object -ExpandProperty OwningProcess -Unique) -join ", "
        throw "Port $port is already occupied by PID(s): $owners. Refusing to terminate unrelated processes."
    }
}

# 1. Database configuration (use backend\.env by default, or isolated local PostgreSQL when -UseIsolatedPg is passed)
$pgDbUrl = ""
if ($UseIsolatedPg -or -not (Test-Path (Join-Path $MainBackendDir ".env"))) {
    $pgDbUrl = (& $BackendPython -c "import sys; sys.path.insert(0, r'$MainBackendDir\scripts'); import verify_local_pg_migrations as pg; print(pg.ensure_pg_cluster_running())") | Select-Object -Last 1
    if (-not $pgDbUrl) {
        throw "Isolated PostgreSQL 16.16 failed to start."
    }
    Write-Output "POSTGRESQL_ISOLATED: READY (127.0.0.1:55432 / nutricare_test)"
} else {
    Write-Output "DATABASE_CONFIG: Using backend/.env"
}

# 2. Ephemeral local-only inter-service secrets (strictly in memory, never logged)
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
function New-EphemeralSecret {
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    return ([Convert]::ToBase64String($bytes) -replace '[+/=]', 'a')
}
$ServiceKey = New-EphemeralSecret
$JwtSecret = New-EphemeralSecret
$MlResearchKey = New-EphemeralSecret
$MlRecKey = New-EphemeralSecret

# 3. Start ML & Recommendation Service (port 8020)
$env:ENABLE_RESEARCH_PREDICTIONS = if ($LockPredictions) { "false" } else { "true" }
$env:RESEARCH_API_KEY = $MlResearchKey
$env:ENABLE_RECOMMENDATION_RESEARCH = "true"
$env:RECOMMENDATION_API_KEY = $MlRecKey
$mlProc = Start-Process -FilePath $MlPython `
    -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8020") `
    -WorkingDirectory $MlDeploymentDir -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $LogDir "ml_stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "ml_stderr.log") -PassThru

# 4. Start Chatbot & Unified Bridge Service (port 8019)
$env:ENABLE_RESEARCH_PREDICTIONS = "false"
Remove-Item Env:RESEARCH_API_KEY -ErrorAction SilentlyContinue
$env:RAG_RETRIEVAL_MODE = "bm25_lightweight"
$env:CHATBOT_SERVICE_KEY = $ServiceKey
$env:NUTRICARE_BACKEND_SERVICE_KEY = $ServiceKey
$env:CHATBOT_JWT_SECRET = $JwtSecret
$env:CHATBOT_RESEARCH_ENABLED = "false"
$env:ML_RESEARCH_ENABLED = "false"
$env:ML_API_BASE_URL = "http://127.0.0.1:8020"
$env:NUTRICARE_ML_REPO_DIR = $MlRootDir
$env:CHATBOT_DB_PATH = (Join-Path $env:TEMP "nutricare_chatbot_local.sqlite3")
$botProc = Start-Process -FilePath $ChatbotPython `
    -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8019") `
    -WorkingDirectory $ChatbotDir -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $LogDir "chatbot_stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "chatbot_stderr.log") -PassThru

# 5. Start Main FastAPI Backend (port 8011)
if ($pgDbUrl) {
    $env:DATABASE_URL = $pgDbUrl
    $env:DB_SSLMODE = "disable"
} else {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
}
$env:JWT_SECRET_KEY = $JwtSecret
$env:CHATBOT_SERVICE_URL = "http://127.0.0.1:8019"
$env:CHATBOT_SERVICE_KEY = $ServiceKey
$env:ML_SERVICE_URL = "http://127.0.0.1:8020"
$env:ML_RESEARCH_API_KEY = $MlResearchKey
$env:ML_RECOMMENDATION_API_KEY = $MlRecKey
$env:ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = if ($LockPredictions) { "false" } else { "true" }
$mainProc = Start-Process -FilePath $BackendPython `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011") `
    -WorkingDirectory $MainBackendDir -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $LogDir "main_stdout.log") `
    -RedirectStandardError (Join-Path $LogDir "main_stderr.log") -PassThru

# Clear temporary secrets from caller environment
foreach ($v in @("CHATBOT_SERVICE_KEY","NUTRICARE_BACKEND_SERVICE_KEY","CHATBOT_JWT_SECRET","JWT_SECRET_KEY","ML_RESEARCH_API_KEY","ML_RECOMMENDATION_API_KEY","RECOMMENDATION_API_KEY","DATABASE_URL")) {
    Remove-Item "Env:$v" -ErrorAction SilentlyContinue
}

@{
    main_backend = $mainProc.Id
    chatbot = $botProc.Id
    ml_service = $mlProc.Id
    chatbot_dir = $ChatbotDir
    backend_dir = $MainBackendDir
    ml_dir = $MlDeploymentDir
    started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# 6. Wait & verify readiness endpoints
function Wait-Endpoint([string]$Url, [int]$MaxSeconds = 60) {
    $deadline = (Get-Date).AddSeconds($MaxSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 4
            if ($resp.StatusCode -eq 200) {
                return $resp.Content
            }
        } catch {}
        Start-Sleep -Milliseconds 500
    }
    throw "Service readiness timed out at $Url"
}

$mlHealth = Wait-Endpoint "http://127.0.0.1:8020/health"
$mlModels = Wait-Endpoint "http://127.0.0.1:8020/models"
$mlSafety = Wait-Endpoint "http://127.0.0.1:8020/safety"
$recHealth = Wait-Endpoint "http://127.0.0.1:8020/recommendation/health"
$botReady = Wait-Endpoint "http://127.0.0.1:8019/api/v1/chatbot/ready"
$mainHealth = Wait-Endpoint "http://127.0.0.1:8011/health"

Write-Output "ML_HEALTH_200: $mlHealth"
Write-Output "REC_HEALTH_200: $recHealth"
Write-Output "CHATBOT_READY_200: $botReady"
Write-Output "MAIN_HEALTH_200: $mainHealth"

# 7. Configure ADB reverse for connected physical Android device (port 8011 only)
if (Test-Path $AdbExe) {
    if (-not $DeviceSerial) {
        $devLines = & $AdbExe devices | Select-String "\tdevice$"
        if ($devLines) {
            $DeviceSerial = ($devLines[0].Line -split "\s+")[0]
        }
    }
    if ($DeviceSerial) {
        & $AdbExe -s $DeviceSerial reverse tcp:8011 tcp:8011 | Out-Null
        $revList = & $AdbExe -s $DeviceSerial reverse --list
        Write-Output "ADB_REVERSE ($DeviceSerial): $revList"
        if ($BuildAndInstall) {
            $installScript = Join-Path $AndroidDir "INSTALL_NUTRICARE_MOBILE.ps1"
            if (Test-Path $installScript) {
                & $installScript -DeviceSerial $DeviceSerial -Launch:$LaunchApp
            }
        } elseif ($LaunchApp) {
            & $AdbExe -s $DeviceSerial shell am start -n "com.example.nutricare/.MainActivity" | Out-Null
            Write-Output "APP_LAUNCHED: com.example.nutricare/.MainActivity"
        }
    } else {
        Write-Output "ADB_REVERSE: No authorized Android device detected."
    }
}

Write-Output "NUTRICARE_LOCAL_READY: All local services healthy (PID file: $PidFile)."

if ($WaitDaemon) {
    Write-Output "DAEMON_ACTIVE: Holding local stack open until stopped."
    try {
        while (-not $mainProc.HasExited -and -not $botProc.HasExited -and -not $mlProc.HasExited) {
            Start-Sleep -Seconds 3
        }
    } finally {
        & (Join-Path $AndroidDir "STOP_NUTRICARE_LOCAL.ps1")
    }
}
