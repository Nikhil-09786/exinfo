@echo off
REM ExInfo one-click start (Windows). First run installs everything; later runs just start.
cd /d "%~dp0backend"
where python >nul 2>nul || (echo Python not found. Install Python 3.11+ from python.org and tick "Add to PATH". & pause & exit /b 1)
if not exist .venv (
  echo Setting up ExInfo for the first time...
  python -m venv .venv || (pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install -q --disable-pip-version-check -r requirements.txt || (echo Install failed. & pause & exit /b 1)
if not exist .env copy ..\.env.example .env >nul
echo.
echo ExInfo is running at http://localhost:8000  (close this window to stop)
start "" http://localhost:8000
python -m uvicorn app.main:app --port 8000
pause
