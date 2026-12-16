@echo off
setlocal
cd /d "%~dp0"

echo ==================================================
echo  Swiggy Campus Collective - Stage 1 Local Launcher
echo ==================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at .venv\Scripts\python.exe
    echo Please run the setup steps in README.md first.
    pause
    exit /b 1
)

if not exist ".env" if exist ".env.example" (
    copy ".env.example" ".env" >nul
)

set "PATH=C:\Program Files\nodejs;%PATH%"
where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js / npm.cmd not found in PATH or C:\Program Files\nodejs.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo Installing frontend dependencies for the first time...
    pushd frontend
    call npm.cmd install
    popd
)

echo Seeding SQLite database (idempotent)...
.venv\Scripts\python.exe -m backend.seed
if errorlevel 1 (
    echo [ERROR] Failed to seed database.
    pause
    exit /b 1
)

echo Starting Backend API on http://127.0.0.1:8000 ...
start "Campus Collective - Backend (8000)" /D "%~dp0" cmd /k .venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

echo Starting Frontend Dev Server on http://localhost:5173 ...
start "Campus Collective - Frontend (5173)" /D "%~dp0frontend" cmd /k npm.cmd run dev

echo Waiting for servers to initialize...
timeout /t 3 /nobreak >nul

echo Opening http://localhost:5173 in your browser...
start "" "http://localhost:5173"

echo.
echo Both servers are launching in separate windows.
echo   Frontend : http://localhost:5173
echo   Backend  : http://127.0.0.1:8000
echo   API Docs : http://127.0.0.1:8000/docs
echo.
echo To stop the app, close the two server windows (or press Ctrl+C in each).
timeout /t 5 /nobreak >nul
