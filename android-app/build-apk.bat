@echo off
setlocal
cd /d "%~dp0"

if not defined ANDROID_SDK_ROOT (
    echo Set ANDROID_SDK_ROOT to your Android SDK folder before building.
    exit /b 1
)

if not defined JAVA_HOME (
    echo Set JAVA_HOME to a Java 17 installation before building.
    exit /b 1
)

if not exist "%ANDROID_SDK_ROOT%\platforms\android-35\android.jar" (
    echo Android SDK Platform 35 is missing from ANDROID_SDK_ROOT.
    exit /b 1
)

if not exist "%ANDROID_SDK_ROOT%\build-tools\35.0.0\aapt.exe" (
    echo Android SDK Build-Tools 35.0.0 is missing from ANDROID_SDK_ROOT.
    exit /b 1
)

call gradlew.bat --no-daemon assembleDebug
if errorlevel 1 exit /b 1

copy /Y "app\build\outputs\apk\debug\app-debug.apk" "..\QuizMaker.apk" >nul
if errorlevel 1 exit /b 1
echo Installable APK created at "%~dp0..\QuizMaker.apk"
