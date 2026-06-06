@echo off
chcp 65001 >nul 2>&1
echo ============================================
echo   P3June - Starting Frontend & Backend
echo ============================================
echo.

:: Start backend
echo [1/2] Starting backend (FastAPI)...
echo Cleaning old dev processes on ports 8001 and 5173...
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\ProjectYeb\P3June\scripts\stop-dev-ports.ps1"
timeout /t 1 /nobreak >nul

set BACKEND_PORT=8001
powershell -NoProfile -ExecutionPolicy Bypass -Command "$busy=Get-NetTCPConnection -LocalPort 8001 -ErrorAction SilentlyContinue | Where-Object {$_.OwningProcess -gt 0}; if($busy){exit 1}else{exit 0}"
if errorlevel 1 (
  echo Port 8001 is still unavailable. Falling back to 8002.
  set BACKEND_PORT=8002
)

start "P3June Backend" cmd /k "cd /d C:\ProjectYeb\P3June\backend && python -m uvicorn main:app --reload --port %BACKEND_PORT%"

:: Wait a moment for backend to initialize
timeout /t 3 /nobreak >nul

:: Start frontend
echo [2/2] Starting frontend (React)...
start "P3June Frontend" cmd /k "cd /d C:\ProjectYeb\P3June\frontend && set BACKEND_PORT=%BACKEND_PORT%&& npm run dev"

echo.
echo ============================================
echo   Both services starting!
echo   - Frontend: http://localhost:5173
echo   - Backend:  http://localhost:%BACKEND_PORT%
echo   - API Docs: http://localhost:%BACKEND_PORT%/docs
echo ============================================
echo.
pause
