#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <ecs_user> <ecs_host> [ssh_port]"
  exit 1
fi

ECS_USER="$1"
ECS_HOST="$2"
ECS_PORT="${3:-22}"
TARGET_ROOT="/opt/stock-alert"
TARGET_APP="$TARGET_ROOT/app"

RSYNC_EXCLUDES=(
  "--exclude=.git"
  "--exclude=.venv"
  "--exclude=__pycache__"
  "--exclude=*.pyc"
  "--exclude=._*"
  "--exclude=logs"
)

ssh -p "$ECS_PORT" "$ECS_USER@$ECS_HOST" "sudo mkdir -p $TARGET_APP && sudo chown -R $ECS_USER:$ECS_USER $TARGET_ROOT"

if command -v rsync >/dev/null 2>&1; then
  rsync -az --delete "${RSYNC_EXCLUDES[@]}" -e "ssh -p $ECS_PORT" ./ "$ECS_USER@$ECS_HOST:$TARGET_APP/"
else
  tar \
    --exclude=".git" \
    --exclude=".venv" \
    --exclude="__pycache__" \
    --exclude="*.pyc" \
    --exclude="._*" \
    --exclude="logs" \
    -czf - ./ \
    | ssh -p "$ECS_PORT" "$ECS_USER@$ECS_HOST" "tar xzf - -C $TARGET_APP"
fi

echo "Code synced to $ECS_USER@$ECS_HOST:$TARGET_APP"
echo "Now run on ECS:"
echo "  cd $TARGET_APP && bash deploy/ecs_bootstrap.sh"
echo "  # edit /opt/stock-alert/config/.env"
echo "  cd $TARGET_APP && set -a; source /opt/stock-alert/config/.env; set +a; /opt/stock-alert/venv/bin/python scripts/init_db.py"
echo "  cd $TARGET_APP && bash deploy/install_systemd.sh"
