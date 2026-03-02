#!/usr/bin/env bash
set -euo pipefail

APP_ROOT="/opt/stock-alert"
APP_DIR="$APP_ROOT/app"
VENV_DIR="$APP_ROOT/venv"
CFG_DIR="$APP_ROOT/config"
LOG_DIR="/var/log/stock-alert"

if command -v apt >/dev/null 2>&1; then
  sudo apt update
  sudo apt install -y python3.11 python3.11-venv python3-pip
elif command -v yum >/dev/null 2>&1; then
  sudo yum install -y python3.11 python3.11-pip python3.11-setuptools python3.11-wheel || true
  sudo yum install -y python3 python3-pip || true
fi

sudo mkdir -p "$APP_ROOT" "$CFG_DIR" "$LOG_DIR"
sudo chown -R "$USER":"$USER" "$APP_ROOT"
sudo chown -R "$USER":"$USER" "$LOG_DIR"

cd "$APP_DIR"

PYBIN=""
if command -v python3.11 >/dev/null 2>&1; then
  PYBIN="python3.11"
elif command -v python3 >/dev/null 2>&1; then
  PYBIN="python3"
else
  echo "No python3 executable found"
  exit 1
fi

PYVER="$($PYBIN -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
PYMAJOR="${PYVER%%.*}"
PYMINOR="${PYVER##*.}"
if [ "$PYMAJOR" -lt 3 ] || { [ "$PYMAJOR" -eq 3 ] && [ "$PYMINOR" -lt 9 ]; }; then
  echo "Python $PYVER is too old. Need >= 3.9"
  exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
  "$PYBIN" -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/python" -m pip install -U pip
"$VENV_DIR/bin/pip" install -r requirements.txt

if [ ! -f "$CFG_DIR/.env" ]; then
  cp .env.example "$CFG_DIR/.env"
  echo "Created $CFG_DIR/.env, please edit it before running production jobs."
fi

echo "Bootstrap completed with $($VENV_DIR/bin/python -V)."
echo "Next: edit $CFG_DIR/.env and run:"
echo "  cd $APP_DIR && set -a; source $CFG_DIR/.env; set +a; $VENV_DIR/bin/python scripts/init_db.py"
