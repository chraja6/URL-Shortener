@echo off
setlocal

if not defined PORT set "PORT=8000"
if not defined APP_HOST set "APP_HOST=127.0.0.1"
if not defined APP_CONFIG_PATH set "APP_CONFIG_PATH=./storage.yaml"
if not defined STORAGE_CONFIG_PATH set "STORAGE_CONFIG_PATH=%APP_CONFIG_PATH%"
if not defined BASE_URL set "BASE_URL=http://localhost:%PORT%"
if not defined APP_URL set "APP_URL=http://127.0.0.1:%PORT%/ui"
if not defined FORCE_JSON_STORAGE set "FORCE_JSON_STORAGE=false"

cd /d "%~dp0"

echo.
echo ========================================
echo URL Shortener - One Click Runner
echo ========================================
echo.

echo [1/5] Installing dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Dependency installation failed.
  pause
  exit /b 1
)

echo.
echo [2/5] Checking storage configuration...
python scripts\storage_preflight.py "%STORAGE_CONFIG_PATH%"
set STORAGE_PREFLIGHT=%ERRORLEVEL%
if "%STORAGE_PREFLIGHT%"=="3" (
  echo.
  echo Storage configuration is invalid. Please fix storage.yaml and rerun this file.
  pause
  exit /b 1
)
if "%STORAGE_PREFLIGHT%"=="4" (
  echo.
  echo Your DB details are not configured completely.
  choice /C YN /M "Proceed with JSON storage instead"
  if errorlevel 2 (
    echo Please configure DB details in storage.yaml and rerun run_app.bat.
    pause
    exit /b 1
  )
  set "FORCE_JSON_STORAGE=true"
  echo Continuing with JSON storage.
)
if "%STORAGE_PREFLIGHT%"=="2" (
  echo.
  echo Your DB details are incorrect or MySQL is not reachable.
  choice /C YN /M "Proceed with JSON storage instead"
  if errorlevel 2 (
    echo Please correct the DB details in storage.yaml and rerun run_app.bat.
    pause
    exit /b 1
  )
  set "FORCE_JSON_STORAGE=true"
  echo Continuing with JSON storage.
)

echo.
echo [3/5] Checking port %PORT%...
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
  echo Stopping process %%P on port %PORT%...
  taskkill /PID %%P /F >nul 2>&1
)

echo.
echo [4/5] Starting application...

start "URL Shortener API" cmd /k "cd /d ""%~dp0"" && set ""APP_CONFIG_PATH=%APP_CONFIG_PATH%"" && set ""STORAGE_CONFIG_PATH=%STORAGE_CONFIG_PATH%"" && set ""BASE_URL=%BASE_URL%"" && set ""FORCE_JSON_STORAGE=%FORCE_JSON_STORAGE%"" && python -m uvicorn app.main:app --host %APP_HOST% --port %PORT%"

echo Waiting for service to start...
timeout /t 5 /nobreak >nul

echo.
echo [5/5] Opening application...
start "" "%APP_URL%"

echo.
echo Application launched:
echo %APP_URL%
echo.
pause
