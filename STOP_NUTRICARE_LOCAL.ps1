$ErrorActionPreference = "Stop"

$PidFile = Join-Path $env:TEMP "nutricare_local_pids.json"
if (-not (Test-Path $PidFile)) {
    Write-Output "No launcher PID file found at $PidFile. No processes were terminated."
    exit 0
}

$data = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($name in @("main_backend", "chatbot", "ml_service")) {
    $procId = $data.$name
    if ($procId) {
        $proc = Get-Process -Id ([int]$procId) -ErrorAction SilentlyContinue
        if ($proc) {
            Stop-Process -Id ([int]$procId) -Force -ErrorAction SilentlyContinue
            Write-Output "STOPPED: $name (PID $procId)"
        } else {
            Write-Output "ALREADY_STOPPED: $name (PID $procId)"
        }
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Output "DONE: Only NutriCare launcher-owned processes were stopped. PostgreSQL cluster left intact."
