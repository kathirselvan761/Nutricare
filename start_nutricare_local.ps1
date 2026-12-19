param(
    [switch]$Stop,
    [switch]$LockPredictions,
    [switch]$WaitDaemon,
    [string]$DeviceSerial = ""
)

$ErrorActionPreference = "Stop"

$MainBackendDir = "C:\Users\welcome\AndroidStudioProjects\Nutricare\backend"
$ChatbotDir = "C:\Users\welcome\AndroidStudioProjects\NutriCare_AI_Chatbot"
$MlDeploymentDir = "D:\NutriCare_AI_ML\deployment"
$MlRootDir = "D:\NutriCare_AI_ML"
$AdbExe = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$PidFile = Join-Path $env:TEMP "nutricare_local_pids.json"
$LogDir = Join-Path $env:TEMP "nutricare_local_logs"

function Stop-LocalNutricareStack {
    if (Test-Path $PidFile) {
        try {
            $data = Get-Content $PidFile -Raw | ConvertFrom-Json
            foreach ($name in @("main_backend", "chatbot", "ml_service")) {
                $procId = $data.$name
                if ($procId) {
                    Stop-Process -Id ([int]$procId) -Force -ErrorAction SilentlyContinue
                }
            }
        } catch {
            Write-Warning "Failed reading PID state: $($_.Exception.Message)"
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
    foreach ($p in @(8011, 8019, 8020)) {
        $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Output "STOPPED: Ports 8011, 8019, 8020 cleaned up. Isolated PostgreSQL cluster left intact."
}

if ($Stop) {
    Stop-LocalNutricareStack
    exit 0
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Stop-LocalNutricareStack

# 1. Start / verify isolated local PostgreSQL 16.16 (port 55432, database nutricare_test)
$pgPython = Join-Path $MainBackendDir "venv\Scripts\python.exe"
$pgDbUrl = (& $pgPython -c "import sys; sys.path.insert(0, r'$MainBackendDir\scripts'); import verify_local_pg_migrations as pg; print(pg.ensure_pg_cluster_running())") | Select-Object -Last 1
if (-not $pgDbUrl) {
    throw "Isolated PostgreSQL 16.16 failed to start."
}
Write-Output "POSTGRESQL_ISOLATED: READY (127.0.0.1:55432 / nutricare_test)"

# 2. Ephemeral local-only inter-service secrets (kept strictly in memory, never logged)
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
function New-EphemeralSecret {
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    return ([Convert]::ToBase64String($bytes) -replace '[+/=]','a')
}
$ServiceKey = New-EphemeralSecret
$JwtSecret = New-EphemeralSecret
$MlResearchKey = New-EphemeralSecret
$MlRecKey = New-EphemeralSecret

# 3. Start ML & Recommendation Service (port 8020)
$mlArgs = @(
    "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8020"
)
$env:ENABLE_RESEARCH_PREDICTIONS = if ($LockPredictions) { "false" } else { "true" }
$env:RESEARCH_API_KEY = $MlResearchKey
$env:ENABLE_RECOMMENDATION_RESEARCH = "true"
$env:RECOMMENDATION_API_KEY = $MlRecKey
$mlProc = Start-Process -FilePath (Join-Path $MlRootDir ".venv\Scripts\python.exe") -ArgumentList $mlArgs -WorkingDirectory $MlDeploymentDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir "ml_stdout.log") -RedirectStandardError (Join-Path $LogDir "ml_stderr.log") -PassThru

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
$botProc = Start-Process -FilePath (Join-Path $ChatbotDir ".venv312\Scripts\python.exe") -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8019") -WorkingDirectory $ChatbotDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir "chatbot_stdout.log") -RedirectStandardError (Join-Path $LogDir "chatbot_stderr.log") -PassThru

# 5. Start Main FastAPI Backend (port 8011)
$env:DATABASE_URL = $pgDbUrl
$env:DB_SSLMODE = "disable"
$env:JWT_SECRET_KEY = $JwtSecret
$env:CHATBOT_SERVICE_URL = "http://127.0.0.1:8019"
$env:CHATBOT_SERVICE_KEY = $ServiceKey
$env:ML_SERVICE_URL = "http://127.0.0.1:8020"
$env:ML_RESEARCH_API_KEY = $MlResearchKey
$env:ML_RECOMMENDATION_API_KEY = $MlRecKey
$env:ALLOW_SYNTHETIC_ML_RESEARCH_PROXY = if ($LockPredictions) { "false" } else { "true" }
$mainProc = Start-Process -FilePath $pgPython -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011") -WorkingDirectory $MainBackendDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir "main_stdout.log") -RedirectStandardError (Join-Path $LogDir "main_stderr.log") -PassThru

# Clear temporary keys from caller environment
foreach ($v in @("CHATBOT_SERVICE_KEY","NUTRICARE_BACKEND_SERVICE_KEY","CHATBOT_JWT_SECRET","JWT_SECRET_KEY","ML_RESEARCH_API_KEY","ML_RECOMMENDATION_API_KEY","RECOMMENDATION_API_KEY","DATABASE_URL")) {
    Remove-Item "Env:$v" -ErrorAction SilentlyContinue
}

@{
    main_backend = $mainProc.Id
    chatbot = $botProc.Id
    ml_service = $mlProc.Id
    started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# 6. Wait & verify readiness endpoints
function Wait-Endpoint([string]$Url, [int]$MaxSeconds = 45) {
    $deadline = (Get-Date).AddSeconds($MaxSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($resp.StatusCode -eq 200) {
                return $resp.Content
            }
        } catch {
        }
        Start-Sleep -Milliseconds 400
    }
    throw "Service readiness timed out at $Url"
}

$mlHealth = Wait-Endpoint "http://127.0.0.1:8020/health"
$recHealth = Wait-Endpoint "http://127.0.0.1:8020/recommendation/health"
$botReady = Wait-Endpoint "http://127.0.0.1:8019/api/v1/chatbot/ready"
$mainHealth = Wait-Endpoint "http://127.0.0.1:8011/health"

Write-Output "ML_HEALTH_200: $mlHealth"
Write-Output "REC_HEALTH_200: $recHealth"
Write-Output "CHATBOT_READY_200: $botReady"
Write-Output "MAIN_HEALTH_200: $mainHealth"

# 7. Configure ADB reverse for physical mobile device (port 8011 only)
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
    } else {
        Write-Output "ADB_REVERSE: No authorized device detected."
    }
}

if ($WaitDaemon) {
    Write-Output "DAEMON_ACTIVE: Holding local stack open until stopped."
    try {
        while (-not $mainProc.HasExited -and -not $botProc.HasExited -and -not $mlProc.HasExited) {
            Start-Sleep -Seconds 3
        }
    } finally {
        Stop-LocalNutricareStack
    }
}
