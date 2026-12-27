@echo off
rem Installs Label Studio in its own folder (annotation\.venv). Run once.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -m pip install --retries 10 --timeout 60 label-studio==1.23.2 "sentry-sdk>=2.16,<3"
if errorlevel 1 (echo. & echo Install FAILED. Check the internet connection and run this again.) else (echo. & echo Done. Now run start-label-studio.bat)
pause
