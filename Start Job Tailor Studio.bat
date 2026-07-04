@echo off
title Job Tailor Studio
cd /d "%~dp0"
echo.
echo   Starting Job Tailor Studio at http://127.0.0.1:5050
echo   Keep this window open while you use the app.
echo.
start "" http://127.0.0.1:5050
python app.py
pause
