# Installation de VigieCam pour l'utilisateur courant (aucun droit administrateur).
#
#   powershell -ExecutionPolicy Bypass -File install.ps1
#   powershell -ExecutionPolicy Bypass -File install.ps1 -Target "D:\Apps\VigieCam"
#
# Le dossier « VigieCam » doit se trouver à côté de ce script.

param(
    [string]$Target = (Join-Path $env:LOCALAPPDATA "Programs\VigieCam"),
    [switch]$DesktopShortcut,
    [switch]$Autostart,
    [switch]$Silent
)

$ErrorActionPreference = "Stop"
$appName = "VigieCam"
$source = Join-Path $PSScriptRoot $appName

function Write-Step($message) {
    Write-Host "  $message" -ForegroundColor Cyan
}

if (-not (Test-Path (Join-Path $source "$appName.exe"))) {
    Write-Host "Dossier « $appName » introuvable à côté de l'installateur." -ForegroundColor Red
    exit 1
}

if (-not $Silent) {
    $answer = Read-Host "Créer un raccourci sur le Bureau ? (O/n)"
    if ($answer -ne "n") { $DesktopShortcut = $true }
    $answer = Read-Host "Lancer $appName à l'ouverture de session ? (o/N)"
    if ($answer -eq "o") { $Autostart = $true }
    Write-Host ""
}

Write-Host ""
Write-Host "  Installation de $appName" -ForegroundColor White
Write-Host "  Source : $source"
Write-Host "  Cible  : $Target"
Write-Host ""

# Ferme l'application si elle tourne (sinon les fichiers restent verrouillés).
if (Get-Process -Name $appName -ErrorAction SilentlyContinue) {
    Write-Step "Fermeture de $appName en cours…"
    Stop-Process -Name $appName -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 800
}

if (Test-Path $Target) {
    Write-Step "Remplacement de l'installation existante…"
    Remove-Item -Path $Target -Recurse -Force
}
New-Item -ItemType Directory -Path $Target -Force | Out-Null

Write-Step "Copie des fichiers (environ 220 Mo)…"
Copy-Item -Path (Join-Path $source "*") -Destination $Target -Recurse -Force

$exe = Join-Path $Target "$appName.exe"
if (-not (Test-Path $exe)) {
    Write-Host "La copie a échoué." -ForegroundColor Red
    exit 1
}

# Désinstallateur embarqué (copié depuis l'installateur).
$uninstallerPs1 = Join-Path $Target "Desinstaller-VigieCam.ps1"
$uninstallerCmd = Join-Path $Target "Desinstaller-VigieCam.cmd"
Copy-Item -Path (Join-Path $PSScriptRoot "uninstall.ps1") -Destination $uninstallerPs1 -Force
@"
@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Desinstaller-VigieCam.ps1"
pause
"@ | Set-Content -Path $uninstallerCmd -Encoding ASCII

Write-Step "Création des raccourcis…"
$shell = New-Object -ComObject WScript.Shell
$startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
$shortcut = $shell.CreateShortcut((Join-Path $startMenu "$appName.lnk"))
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $Target
$shortcut.IconLocation = "$exe,0"
$shortcut.Description = "VigieCam — visualisation de caméras RTSP"
$shortcut.Save()

if ($DesktopShortcut) {
    $desktop = [Environment]::GetFolderPath("Desktop")
    $shortcut = $shell.CreateShortcut((Join-Path $desktop "$appName.lnk"))
    $shortcut.TargetPath = $exe
    $shortcut.WorkingDirectory = $Target
    $shortcut.IconLocation = "$exe,0"
    $shortcut.Description = "VigieCam — visualisation de caméras RTSP"
    $shortcut.Save()
}

Write-Step "Enregistrement dans « Applications et fonctionnalités »…"
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$appName"
New-Item -Path $uninstallKey -Force | Out-Null
Set-ItemProperty -Path $uninstallKey -Name DisplayName -Value $appName
Set-ItemProperty -Path $uninstallKey -Name DisplayVersion -Value "1.0.0"
Set-ItemProperty -Path $uninstallKey -Name Publisher -Value $appName
Set-ItemProperty -Path $uninstallKey -Name DisplayIcon -Value $exe
Set-ItemProperty -Path $uninstallKey -Name InstallLocation -Value $Target
Set-ItemProperty -Path $uninstallKey -Name UninstallString -Value "powershell -ExecutionPolicy Bypass -File `"$uninstallerPs1`""
Set-ItemProperty -Path $uninstallKey -Name NoModify -Value 1 -Type DWord
Set-ItemProperty -Path $uninstallKey -Name NoRepair -Value 1 -Type DWord

$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
if ($Autostart) {
    Set-ItemProperty -Path $runKey -Name $appName -Value "`"$exe`" --minimized"
    Write-Step "Démarrage automatique activé."
}

Write-Host ""
Write-Host "  $appName est installé." -ForegroundColor Green
Write-Host "  Lancement : menu Démarrer → $appName"
Write-Host "  Désinstallation : Paramètres → Applications, ou « Desinstaller-VigieCam.cmd »"
Write-Host ""

if (-not $Silent) {
    $answer = Read-Host "Lancer $appName maintenant ? (O/n)"
    if ($answer -ne "n") {
        Start-Process -FilePath $exe -WorkingDirectory $Target
    }
}
