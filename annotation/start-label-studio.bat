@echo off
rem Starts Label Studio at http://localhost:8080 (this computer only). Close this window to stop it.
cd /d "%~dp0"
if not exist .venv\Scripts\label-studio.exe (echo Run install-label-studio.bat first. & pause & exit /b 1)
set PYTHONUTF8=1
.venv\Scripts\python.exe run_label_studio.py
pause
