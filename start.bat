@echo off
rem Un double-clic installe le projet la premiere fois, puis lance l'application.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Arnaquoscope

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creation de l'environnement Python 3.12...
    rem pickletools sert a PyTorch : son absence revele une installation de Python incomplete.
    py -3.12 -c "import pickletools" || goto :python_absent
    py -3.12 -m venv .venv || goto :python_absent
)

rem fc compare les dependances installees avec requirements.txt : on n'installe que si besoin.
fc /b requirements.txt ".venv\installe.txt" >nul 2>&1
if errorlevel 1 (
    echo [2/3] Installation des dependances, quelques minutes la premiere fois...
    ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto :erreur
    copy /y requirements.txt ".venv\installe.txt" >nul
)

if not exist ".env" (
    echo.
    echo Cle Groq gratuite : https://console.groq.com/keys
    set /p CLE="Collez votre cle puis Entree : "
    call :ecrire_cle
)

echo [3/3] Demarrage. Le navigateur s'ouvrira sur http://localhost:8000
echo       Fermez cette fenetre pour arreter l'application.
".venv\Scripts\python.exe" app.py --navigateur || goto :erreur
goto :eof

:ecrire_cle
>.env echo GROQ_API_KEY=%CLE%
goto :eof

:python_absent
echo Python 3.12 est introuvable ou incomplet, installez-le : https://www.python.org/downloads/release/python-3120/
pause
exit /b 1

:erreur
echo.
echo Le lancement a echoue. Lisez le message ci-dessus.
pause
exit /b 1
