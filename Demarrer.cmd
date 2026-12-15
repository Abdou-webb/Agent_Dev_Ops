@echo off
setlocal
cd /d "%~dp0"
title Agent DevOps
python scripts\init_env.py
if errorlevel 1 goto failed
docker compose up -d --build --wait --wait-timeout 120
if errorlevel 1 goto failed
start "" chrome.exe "http://127.0.0.1:8765/"
exit /b 0
:failed
echo Verifiez Docker Desktop, Python et le port 8765.
docker compose logs --tail 15 api
pause
exit /b 1
