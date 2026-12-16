@echo off
setlocal enabledelayedexpansion
rem Construit l'APK signe de VigieCam (Android) et le copie dans dist\.
rem Prerequis : JDK 17 + SDK Android + Gradle (voir android\README.md).

set "TOOLCHAIN=%LOCALAPPDATA%\AndroidToolchain"
set "SDK=%LOCALAPPDATA%\Android\Sdk"

for /d %%d in ("%TOOLCHAIN%\jdk-*") do set "JAVA_HOME=%%~d"
if not defined JAVA_HOME goto :sans_jdk
if not exist "%TOOLCHAIN%\gradle-8.14\bin\gradle.bat" goto :sans_gradle
if not exist "%SDK%" goto :sans_sdk

set "ANDROID_HOME=%SDK%"
set "ANDROID_SDK_ROOT=%SDK%"
set "PATH=%JAVA_HOME%\bin;%PATH%"

cd /d "%~dp0"
call "%TOOLCHAIN%\gradle-8.14\bin\gradle.bat" --no-daemon assembleRelease %*
if errorlevel 1 exit /b 1

set "APK=%~dp0app\build\outputs\apk\release\app-release.apk"
if not exist "%APK%" goto :sans_apk

if not exist "%~dp0..\dist" mkdir "%~dp0..\dist"
copy /y "%APK%" "%~dp0..\dist\VigieCam-Android.apk" >nul
echo.
echo APK signe : %~dp0..\dist\VigieCam-Android.apk
exit /b 0

:sans_jdk
echo JDK introuvable dans %TOOLCHAIN% (dossier jdk-*).
exit /b 1
:sans_gradle
echo Gradle introuvable : %TOOLCHAIN%\gradle-8.14\bin\gradle.bat
exit /b 1
:sans_sdk
echo SDK Android introuvable : %SDK%
exit /b 1
:sans_apk
echo Compilation terminee mais APK introuvable : %APK%
exit /b 1
