# Désinstallation de VigieCam pour l'utilisateur courant.
#
#   powershell -ExecutionPolicy Bypass -File uninstall.ps1            (interactif)
#   powershell -ExecutionPolicy Bypass -File uninstall.ps1 -Silent    (sans question)

param(
    [switch]$Silent,
    [switch]$RemoveSettings
)

$ErrorActionPreference = "Stop"
$appName = "VigieCam"
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appName"

$target = $PSScriptRoot
if (Test-Path $uninstallKey) {
    $recorded = (Get-ItemProperty -Path $uninstallKey -ErrorAction SilentlyContinue).InstallLocation
    if ($recorded) { $target = $recorded }
}

if (-not $Silent) {
    Write-Host ""
    Write-Host "  Désinstallation de $appName" -ForegroundColor White
    Write-Host "  Dossier : $target"
    Write-Host ""
    $answer = Read-Host "Confirmer la désinstallation ? (O/n)"
    if ($answer -eq "n") {
        Write-Host "  Opération annulée."
        exit 0
    }
    $answer = Read-Host "Supprimer aussi la configuration et la liste des caméras ? (o/N)"
    if ($answer -eq "o") { $RemoveSettings = $true }
}

if (Get-Process -Name $appName -ErrorAction SilentlyContinue) {
    Stop-Process -Name $appName -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 800
}

$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\$appName.lnk"
$desktop = Join-Path ([Environment]::GetFolderPath("Desktop")) "$appName.lnk"
foreach ($link in @($startMenu, $desktop)) {
    if (Test-Path $link) { Remove-Item $link -Force }
}

Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name $appName -ErrorAction SilentlyContinue
if (Test-Path $uninstallKey) { Remove-Item -Path $uninstallKey -Recurse -Force }

if ($RemoveSettings) {
    $data = Join-Path $env:APPDATA $appName
    if (Test-Path $data) { Remove-Item -Path $data -Recurse -Force }
}

# Supprime le dossier d'installation (sauf le script en cours d'exécution).
if (Test-Path $target) {
    Get-ChildItem -Path $target -Exclude "Desinstaller-VigieCam.ps1" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "  $appName a été désinstallé." -ForegroundColor Green
Write-Host "  La configuration reste dans %APPDATA%\VigieCam (sauf suppression demandée)."
Write-Host ""

if (Test-Path $target) {
    # Le script tourne encore depuis le dossier : on le supprime juste après.
    Start-Process -WindowStyle Hidden -FilePath "cmd.exe" `
        -ArgumentList "/c", "ping 127.0.0.1 -n 3 >nul & rmdir /s /q `"$target`""
}
