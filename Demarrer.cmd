@echo off
setlocal
cd /d "%~dp0"
title Agent DevOps - Console locale
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import sklearn" >nul 2>&1
if not errorlevel 1 goto startweb
:setup
python -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:startweb
echo Agent DevOps - http://127.0.0.1:8765 - Ctrl+C pour arreter
".venv\Scripts\python.exe" -m agent.web --open
if not errorlevel 1 exit /b 0
:failed
echo Demarrage impossible. Verifiez Python 3.12 et la disponibilite du port 8765.
pause
exit /b 1
