#!/usr/bin/env bash
set -euo pipefail

UNIT_DIR="/etc/systemd/system"

sudo mkdir -p "$UNIT_DIR"

sudo cp deploy/stock-watch.service "$UNIT_DIR/"
sudo cp deploy/stock-watch.timer "$UNIT_DIR/"
sudo cp deploy/stock-symbol-sync.service "$UNIT_DIR/"
sudo cp deploy/stock-symbol-sync.timer "$UNIT_DIR/"
sudo cp deploy/stock-weekly-sync.service "$UNIT_DIR/"
sudo cp deploy/stock-weekly-sync.timer "$UNIT_DIR/"
sudo cp deploy/stock-wl-calc.service "$UNIT_DIR/"
sudo cp deploy/stock-wl-calc.timer "$UNIT_DIR/"
sudo cp deploy/stock-health-check.service "$UNIT_DIR/"
sudo cp deploy/stock-health-check.timer "$UNIT_DIR/"
sudo cp deploy/stock-full-validate.service "$UNIT_DIR/"
sudo cp deploy/stock-full-validate.timer "$UNIT_DIR/"
sudo cp deploy/stock-chat.service "$UNIT_DIR/"

sudo systemctl daemon-reload
sudo systemctl enable --now stock-watch.timer
sudo systemctl enable --now stock-symbol-sync.timer
sudo systemctl enable --now stock-weekly-sync.timer
sudo systemctl enable --now stock-wl-calc.timer
sudo systemctl enable --now stock-health-check.timer
sudo systemctl enable --now stock-full-validate.timer
sudo systemctl enable --now stock-chat.service

sudo systemctl status stock-watch.timer --no-pager || true
sudo systemctl status stock-symbol-sync.timer --no-pager || true
sudo systemctl status stock-weekly-sync.timer --no-pager || true
sudo systemctl status stock-wl-calc.timer --no-pager || true
sudo systemctl status stock-health-check.timer --no-pager || true
sudo systemctl status stock-full-validate.timer --no-pager || true
sudo systemctl status stock-chat.service --no-pager || true
