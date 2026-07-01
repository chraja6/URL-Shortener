#!/usr/bin/env bash
set -euo pipefail

PORT="${PORT:-8000}"
APP_HOST="${APP_HOST:-127.0.0.1}"
APP_URL="http://127.0.0.1:${PORT}/ui"
export APP_CONFIG_PATH="${APP_CONFIG_PATH:-./storage.yaml}"
export STORAGE_CONFIG_PATH="${STORAGE_CONFIG_PATH:-${APP_CONFIG_PATH}}"
export BASE_URL="${BASE_URL:-http://localhost:${PORT}}"
export FORCE_JSON_STORAGE="${FORCE_JSON_STORAGE:-false}"

cd "$(dirname "$0")"

echo
echo "========================================"
echo "URL Shortener - One Click Runner"
echo "========================================"
echo

echo "[1/5] Installing dependencies..."
python -m pip install -r requirements.txt

echo
echo "[2/5] Checking storage configuration..."
set +e
python scripts/storage_preflight.py "${STORAGE_CONFIG_PATH}"
storage_preflight=$?
set -e
if [ "${storage_preflight}" = "3" ]; then
  echo
  echo "Storage configuration is invalid. Please fix storage.yaml and rerun this file."
  exit 1
fi
if [ "${storage_preflight}" = "4" ]; then
  echo
  echo "Your DB details are not configured completely."
  read -r -p "Proceed with JSON storage instead? Type Y to continue or N to stop: " use_json
  if [ "${use_json}" = "Y" ] || [ "${use_json}" = "y" ]; then
    export FORCE_JSON_STORAGE="true"
    echo "Continuing with JSON storage."
  else
    echo "Please configure DB details in storage.yaml and rerun run_app.sh."
    exit 1
  fi
fi
if [ "${storage_preflight}" = "2" ]; then
  echo
  echo "Your DB details are incorrect or MySQL is not reachable."
  read -r -p "Proceed with JSON storage instead? Type Y to continue or N to stop: " use_json
  if [ "${use_json}" = "Y" ] || [ "${use_json}" = "y" ]; then
    export FORCE_JSON_STORAGE="true"
    echo "Continuing with JSON storage."
  else
    echo "Please correct the DB details in storage.yaml and rerun run_app.sh."
    exit 1
  fi
fi

echo
echo "[3/5] Checking port ${PORT}..."
if command -v lsof >/dev/null 2>&1; then
  pids="$(lsof -ti tcp:"${PORT}" || true)"
  if [ -n "${pids}" ]; then
    echo "Stopping process(es) on port ${PORT}: ${pids}"
    kill -9 ${pids}
  fi
elif command -v netstat >/dev/null 2>&1; then
  pids="$(netstat -ano | awk -v port=":${PORT}" '$0 ~ port && $0 ~ /LISTEN/ {print $NF}' | sort -u || true)"
  if [ -n "${pids}" ]; then
    echo "Stopping process(es) on port ${PORT}: ${pids}"
    kill -9 ${pids} 2>/dev/null || true
  fi
else
  echo "No port-check tool found; continuing."
fi

echo
echo "[4/5] Starting application..."

python -m uvicorn app.main:app --host "${APP_HOST}" --port "${PORT}" &
SERVER_PID=$!

echo "Waiting for service to start..."
sleep 5

echo
echo "[5/5] Opening application..."
if command -v start >/dev/null 2>&1; then
  start "${APP_URL}"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "${APP_URL}" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
  open "${APP_URL}" >/dev/null 2>&1 || true
else
  echo "Open this URL manually: ${APP_URL}"
fi

echo
echo "Application launched:"
echo "${APP_URL}"
echo
echo "Server PID: ${SERVER_PID}"
wait "${SERVER_PID}"
