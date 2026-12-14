@echo off
rem Talk2Post launcher: double-click this file to start the app and open the browser.
cd /d "%~dp0"

rem Find Python: project venv, then a venv one folder up, then system Python.
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY if exist "..\.venv\Scripts\python.exe" set "PY=..\.venv\Scripts\python.exe"
if not defined PY set "PY=python"

if not exist ".env" goto noenv

echo Starting Talk2Post...
echo Keep this window open while you use the app. Close it to stop.
echo.

rem Open the browser after a short delay so the server has time to start.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:5000"

"%PY%" app.py
echo.
echo The app has stopped. If this was unexpected, read the messages above.
pause
exit /b 0

:noenv
echo No .env file found.
echo Copy .env.example to .env and put your GEMINI_API_KEY in it, then run this again.
echo.
pause
exit /b 1
