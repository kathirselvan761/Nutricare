param(
    [string]$BaseUrl = "http://127.0.0.1:8011/",
    [string]$DeviceSerial = "",
    [switch]$SkipBuild,
    [switch]$Launch
)

$ErrorActionPreference = "Stop"

$AndroidDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$JavaHome = "C:\Program Files\Android\Android Studio\jbr"
$AdbExe = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
$ApkPath = Join-Path $AndroidDir "app\build\outputs\apk\debug\app-debug.apk"

if (-not (Test-Path $AdbExe)) {
    throw "ADB not found at $AdbExe"
}

if (-not $SkipBuild) {
    if (Test-Path $JavaHome) {
        $env:JAVA_HOME = $JavaHome
    }
    Push-Location $AndroidDir
    try {
        & ".\gradlew.bat" assembleDebug "-PNUTRICARE_BASE_URL=$BaseUrl" --no-daemon
        if ($LASTEXITCODE -ne 0) {
            throw "Gradle assembleDebug failed with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
}

if (-not (Test-Path $ApkPath)) {
    throw "Debug APK not found at $ApkPath"
}

$hash = (Get-FileHash -Algorithm SHA256 -Path $ApkPath).Hash
$size = (Get-Item $ApkPath).Length
Write-Output "APK_READY: $ApkPath ($size bytes, SHA256=$hash)"

if (-not $DeviceSerial) {
    $devLines = & $AdbExe devices | Select-String "\tdevice$"
    if (-not $devLines) {
        throw "No authorized Android device connected."
    }
    $DeviceSerial = ($devLines[0].Line -split "\s+")[0]
}

& $AdbExe -s $DeviceSerial reverse tcp:8011 tcp:8011 | Out-Null
& $AdbExe -s $DeviceSerial install -r $ApkPath
if ($LASTEXITCODE -ne 0) {
    throw "adb install -r failed with exit code $LASTEXITCODE"
}
Write-Output "APK_INSTALLED: $DeviceSerial"

if ($Launch) {
    & $AdbExe -s $DeviceSerial shell am start -n "com.example.nutricare/.MainActivity"
    Write-Output "APP_LAUNCHED: com.example.nutricare/.MainActivity"
}
