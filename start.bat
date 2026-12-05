@echo off
title Hospital Patient System
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo First time setup: creating Python environment...
    python -m venv .venv || (echo Python is not installed. Install it from https://www.python.org & pause & exit /b 1)
    ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || (echo Install failed & pause & exit /b 1)
)

if not exist ".env" (
    copy .env.example .env >nul
    echo.
    echo A new .env settings file was created. Open it, fill in ADMIN_PASSWORD,
    echo SECRET_KEY and GROQ_API_KEY, then run start.bat again.
    notepad .env
    pause
    exit /b 0
)

start "" /b cmd /c "timeout /t 5 >nul & start http://127.0.0.1:9000"
".venv\Scripts\python.exe" -W ignore main.py
pause
