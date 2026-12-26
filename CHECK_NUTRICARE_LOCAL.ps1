param(
    [string]$DeviceSerial = ""
)

$AdbExe = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$PidFile = Join-Path $env:TEMP "nutricare_local_pids.json"

Write-Host "=== PID STATE ==="
if (Test-Path $PidFile) {
    Get-Content $PidFile
} else {
    Write-Host "No active launcher PID file."
}

Write-Host "=== ENDPOINTS ==="
foreach ($ep in @(
    "http://127.0.0.1:8011/health",
    "http://127.0.0.1:8019/api/v1/chatbot/ready",
    "http://127.0.0.1:8020/health",
    "http://127.0.0.1:8020/models",
    "http://127.0.0.1:8020/safety",
    "http://127.0.0.1:8020/recommendation/health"
)) {
    try {
        $resp = Invoke-WebRequest -Uri $ep -UseBasicParsing -TimeoutSec 5
        Write-Host "[OK $($resp.StatusCode)] $ep"
        Write-Host "  $($resp.Content)"
    } catch {
        Write-Host "[FAIL] $ep -> $($_.Exception.Message)"
    }
}

Write-Host "=== POSTGRESQL ==="
$pgStatus = Get-NetTCPConnection -LocalPort 55432 -State Listen -ErrorAction SilentlyContinue
if ($pgStatus) {
    Write-Host "[OK] 127.0.0.1:55432 listening (PID $($pgStatus[0].OwningProcess))"
} else {
    Write-Host "[FAIL] 127.0.0.1:55432 not listening"
}

Write-Host "=== ADB ==="
if (Test-Path $AdbExe) {
    & $AdbExe devices -l
    if (-not $DeviceSerial) {
        $devLines = & $AdbExe devices | Select-String "\tdevice$"
        if ($devLines) { $DeviceSerial = ($devLines[0].Line -split "\s+")[0] }
    }
    if ($DeviceSerial) {
        Write-Host "Reverse rules ($DeviceSerial):"
        & $AdbExe -s $DeviceSerial reverse --list
    }
}
