@echo off
setlocal
cd /d "%~dp0"
set "APP_DIR=%~dp0"
set "BOT_DIR=%AFK_BOT_DIR%"

if defined BOT_DIR goto :bot_path_ready
set "BOT_DIR=%APP_DIR%bot"
if exist "%BOT_DIR%\package.json" goto :bot_path_ready
set "BOT_DIR=%APP_DIR%..\bot"
if exist "%BOT_DIR%\package.json" goto :bot_path_ready
set "BOT_DIR=%APP_DIR%..\..\gammes\bot"

:bot_path_ready
for %%I in ("%BOT_DIR%") do set "BOT_DIR=%%~fI"
if not exist "%BOT_DIR%\package.json" (
    echo AFK bot project was not found.
    echo Keep the Quiz Python and bot folders beside each other, or set AFK_BOT_DIR to the bot folder.
    pause
    exit /b 1
)

if /i "%~1"=="public" (
    where cloudflared >nul 2>&1
    if errorlevel 1 (
        echo Cloudflare Tunnel is not installed or not available in PATH.
        echo Install it with: winget install --id Cloudflare.cloudflared
        pause
        exit /b 1
    )
)

where node >nul 2>&1
if errorlevel 1 (
    echo Node.js LTS is required to run the AFK bot.
    pause
    exit /b 1
)
where npm >nul 2>&1
if errorlevel 1 (
    echo npm was not found. Reinstall Node.js LTS with its npm option enabled.
    pause
    exit /b 1
)

set "PYTHON_ENV=%APP_DIR%.venv"
set "PYTHON_EXE=%PYTHON_ENV%\Scripts\python.exe"
if not exist "%PYTHON_EXE%" goto :create_python_env
"%PYTHON_EXE%" --version >nul 2>&1
if not errorlevel 1 goto :check_python_dependencies

echo The copied Python environment is not usable on this computer.
echo Creating a new local environment instead...
set "PYTHON_ENV=%APP_DIR%.venv-local"
set "PYTHON_EXE=%PYTHON_ENV%\Scripts\python.exe"
if not exist "%PYTHON_EXE%" goto :create_python_env
"%PYTHON_EXE%" --version >nul 2>&1
if errorlevel 1 (
    echo The local Python environment is incomplete. Remove "%PYTHON_ENV%" and rerun this launcher.
    pause
    exit /b 1
)
goto :check_python_dependencies

:create_python_env
where py >nul 2>&1
if not errorlevel 1 goto :create_with_py
where python >nul 2>&1
if errorlevel 1 (
    echo Python 3 is required. Install Python 3 and select "Add Python to PATH".
    pause
    exit /b 1
)
python -m venv "%PYTHON_ENV%"
goto :python_env_created

:create_with_py
py -3 -m venv "%PYTHON_ENV%"

:python_env_created
if errorlevel 1 (
    echo Could not create the Quiz Maker Python environment.
    pause
    exit /b 1
)
if not exist "%PYTHON_ENV%\Scripts\python.exe" (
    echo Python environment creation did not produce its interpreter.
    pause
    exit /b 1
)
set "PYTHON_EXE=%PYTHON_ENV%\Scripts\python.exe"

if not exist "%APP_DIR%requirements.txt" (
    echo requirements.txt is missing from the Quiz Maker folder.
    pause
    exit /b 1
)
:check_python_dependencies
"%PYTHON_EXE%" -c "import flask, cryptography" >nul 2>&1
if not errorlevel 1 goto :python_requirements_ready
if not exist "%APP_DIR%requirements.txt" (
    echo requirements.txt is missing from the Quiz Maker folder.
    pause
    exit /b 1
)
echo Checking Quiz Maker Python dependencies...
"%PYTHON_EXE%" -m pip install --disable-pip-version-check -r "%APP_DIR%requirements.txt"
if errorlevel 1 (
    echo Could not install Quiz Maker dependencies. Check your internet connection and Python installation.
    pause
    exit /b 1
)

:python_requirements_ready
if exist "%BOT_DIR%\node_modules\express" if exist "%BOT_DIR%\node_modules\minecraft-data" if exist "%BOT_DIR%\node_modules\mineflayer" if exist "%BOT_DIR%\node_modules\mineflayer-pathfinder" goto :start_services
echo Installing AFK bot Node.js dependencies...
pushd "%BOT_DIR%"
call npm install
if errorlevel 1 goto :npm_install_failed_in_bot_dir
popd

:start_services
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo Starting Quiz Maker...
    start "Quiz Maker" /D "%APP_DIR%" "%PYTHON_EXE%" "%APP_DIR%quiz_maker.py"
)

powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 4173 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo Starting AFK bot control service...
    start "AFK Bot Control API" /D "%BOT_DIR%" cmd /c "set PORT=4173&& npm start"
)

echo Waiting for Quiz Maker and the AFK bot service...
set "READY="
for /L %%I in (1,1,30) do (
    curl.exe -k -s --max-time 2 -o nul https://127.0.0.1:5000/admin/login
    if not errorlevel 1 (
        set "READY=1"
        goto :quiz_maker_ready
    )
    timeout /t 1 /nobreak >nul
)

:quiz_maker_ready
if not defined READY (
    echo Quiz Maker did not respond on https://127.0.0.1:5000.
    pause
    exit /b 1
)

set "BOT_READY="
for /L %%I in (1,1,30) do (
    curl.exe -f -s --max-time 2 -o nul http://127.0.0.1:4173/api/status
    if not errorlevel 1 (
        set "BOT_READY=1"
        goto :bot_ready
    )
    timeout /t 1 /nobreak >nul
)

:bot_ready
if not defined BOT_READY (
    echo AFK bot service did not respond on http://127.0.0.1:4173.
    echo Check the AFK Bot Control API window for errors.
    pause
    exit /b 1
)

if /i "%~1"=="public" goto :start_public_tunnel
echo Quiz Maker and AFK Bot are running locally.
echo Open https://localhost:5000 in this computer's browser.
start "" "https://localhost:5000"
exit /b

:start_public_tunnel
echo.
echo Creating a temporary public URL for Quiz Maker and the shared AFK bot.
echo Anyone with the URL can reach the login page. Keep your account password private.
echo Keep this window open and leave this computer on while others use the link.
echo The URL changes next time you start the tunnel.
echo.
cloudflared tunnel --url https://localhost:5000 --no-tls-verify
pause
exit /b

:npm_install_failed_in_bot_dir
popd
echo Could not install AFK bot dependencies. Check your internet connection and Node.js installation.
pause
exit /b 1
