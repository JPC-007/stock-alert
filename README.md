# Stock Alert (A-share WL)

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Configure `STOCK_ALERT_DB_URL` in `.env`, then:

```bash
python scripts/init_db.py
python scripts/run_symbol_sync.py
python scripts/run_weekly_bar_sync.py
python scripts/run_wl_calc.py
python scripts/run_price_watch.py
```

## ECS deploy (isolated)

All deployment assets are scoped to this project and target only `/opt/stock-alert` and `/var/log/stock-alert`.

1. Sync code from local to ECS:

```bash
bash deploy/push_to_ecs.sh <ecs_user> <ecs_host> [ssh_port]
```

2. Login to ECS and bootstrap runtime:

```bash
cd /opt/stock-alert/app
bash deploy/ecs_bootstrap.sh
```

3. Edit env file on ECS:

```bash
vim /opt/stock-alert/config/.env
```

Set at least:

- `STOCK_ALERT_DB_URL`
- `TUSHARE_TOKEN`
- `STOCK_ALERT_DATA_SOURCE` (`tushare` in production; use explicit `mock` only for local dev)
- `TUSHARE_QUOTE_SOURCE` (`dc` recommended)
- `TUSHARE_QUOTE_BATCH_SIZE` (default `50`)
- `ALERT_SEND_MAX_RETRIES` (default `2`)
- `ALERT_SEND_RETRY_BACKOFF_SECONDS` (default `1.5`)
- `ALERT_SEND_RATE_LIMIT_PER_MINUTE` (default `20`)
- `FEISHU_APP_ID` (preferred)
- `FEISHU_APP_SECRET` (preferred)
- `FEISHU_RECEIVE_ID_TYPE` (`chat_id`/`open_id`/`user_id`/`union_id`/`email`)
- `FEISHU_RECEIVE_ID`
- `FEISHU_EVENT_VERIFY_TOKEN` (for event callback)
- `FEISHU_CHAT_BIND_HOST` / `FEISHU_CHAT_BIND_PORT`
- `FEISHU_WEBHOOK_URL` (optional fallback)
- `ALIYUN_ACCESS_KEY_ID` (optional fallback)
- `ALIYUN_ACCESS_KEY_SECRET` (optional fallback)
- `ALIYUN_SMS_SIGN_NAME` (optional fallback)
- `ALIYUN_SMS_TEMPLATE_CODE` (optional fallback)
- `ALIYUN_SMS_PHONES` (optional fallback)
- `STOCK_ALERT_ENV=prod`

4. Initialize DB and run a smoke test:

```bash
cd /opt/stock-alert/app
set -a; source /opt/stock-alert/config/.env; set +a
/opt/stock-alert/venv/bin/python scripts/init_db.py
/opt/stock-alert/venv/bin/python scripts/run_symbol_sync.py
/opt/stock-alert/venv/bin/python scripts/run_weekly_bar_sync.py
/opt/stock-alert/venv/bin/python scripts/run_wl_calc.py
/opt/stock-alert/venv/bin/python scripts/run_price_watch.py
```

5. Enable timers:

```bash
cd /opt/stock-alert/app
bash deploy/install_systemd.sh
```

6. If you want to chat with the Feishu app bot:

```bash
sudo systemctl enable --now stock-chat.service
```

This service uses Feishu long connection and does not require a public callback URL.

Make sure your Feishu app has event subscription enabled for:

- `im.message.receive_v1`

Current chat commands:

- `帮助`
- `状态`
- `最近告警`
- `WL 600000.SH`
- `ping`

7. Optional maintenance timers (included in `install_systemd.sh`):

- `stock-health-check.timer`: weekdays `16:00`
- `stock-full-validate.timer`: Sundays `16:10`

## Current implementation notes

- Data client uses `TuShare` by default. `MockMarketDataClient` is only used when `STOCK_ALERT_DATA_SOURCE=mock` is set explicitly.
- `stock_basic` results are cached for 1 hour to respect low-frequency TuShare quotas.
- Trading-day checks use `TuShare trade_cal` when permitted; if your TuShare token lacks that permission, they fall back to `chinese-calendar` holiday data instead of plain weekday logic.
- TuShare current price first tries `realtime_quote`, then falls back to latest available `daily.close` if real-time quote is unavailable.
- Notifier priority: Feishu app bot > Feishu webhook > Aliyun SMS (prod) > console mock, wrapped with retry and per-process rate limiting.
- Inbound Feishu chat defaults to long connection and replies with simple command-style messages.
- `symbol_sync` now auto-creates default `lte_wl` alert rules for newly synced stocks.
