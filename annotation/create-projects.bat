@echo off
rem Creates one Label Studio project per annotator and loads the pilot messages. Label Studio must be running.
cd /d "%~dp0"
.venv\Scripts\python.exe create_projects.py
pause
