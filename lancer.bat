@echo off
chcp 65001 >nul
title Journal de Caisse - Courtage Assurance
cd /d "%~dp0"

echo.
echo ==========================================
echo  Journal de Caisse - Courtage Assurance
echo ==========================================
echo.

rem Verifier/installer les dependances Python requises
python -c "import fastapi" 2>nul || pip install fastapi
python -c "import uvicorn" 2>nul || pip install uvicorn
python -c "import jinja2" 2>nul || pip install jinja2

rem Verifier que la base de donnees existe
if not exist caisse.db (
    echo Creation de la base de donnees...
    python -c "import main; main.init_db()"
)

rem Chercher un port disponible parmi 8000, 8001, 8002
set PORT=
for %%p in (8000 8001 8002) do (
    if not defined PORT (
        python -c "import socket,sys; s=socket.socket(); s.settimeout(1); s.bind(('127.0.0.1',%%p)); s.close()" >nul 2>&1
        if not errorlevel 1 (
            set PORT=%%p
        ) else (
            echo Port %%p occupe, essai du suivant...
        )
    )
)

if not defined PORT (
    echo Aucun port disponible parmi 8000, 8001, 8002.
    pause
    exit /b 1
)

echo.
echo Demarrage du serveur HTTP sur http://127.0.0.1:%PORT%
echo.
echo Appuyez sur Ctrl+C pour arreter le serveur
echo.

set PORT=%PORT%
python main.py

echo.
echo Serveur arrete.
pause
