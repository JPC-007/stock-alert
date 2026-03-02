from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    db_url: str
    data_source: str
    tushare_token: str
    tushare_quote_source: str
    tushare_quote_batch_size: int
    alert_send_max_retries: int
    alert_send_retry_backoff_seconds: float
    alert_send_rate_limit_per_minute: int
    aliyun_access_key_id: str
    aliyun_access_key_secret: str
    aliyun_sms_sign_name: str
    aliyun_sms_template_code: str
    aliyun_sms_phones: list[str]
    feishu_webhook_url: str
    feishu_app_id: str
    feishu_app_secret: str
    feishu_receive_id_type: str
    feishu_receive_id: str
    feishu_event_verify_token: str
    feishu_chat_bind_host: str
    feishu_chat_bind_port: int
    log_dir: str
    env: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    phones = os.getenv("ALIYUN_SMS_PHONES", "")
    return Settings(
        db_url=os.getenv(
            "STOCK_ALERT_DB_URL",
            "mysql+pymysql://stock_alert:change_me@127.0.0.1:3306/stock_alert",
        ),
        data_source=os.getenv("STOCK_ALERT_DATA_SOURCE", "tushare").lower(),
        tushare_token=os.getenv("TUSHARE_TOKEN", ""),
        tushare_quote_source=os.getenv("TUSHARE_QUOTE_SOURCE", "dc").lower(),
        tushare_quote_batch_size=int(os.getenv("TUSHARE_QUOTE_BATCH_SIZE", "50")),
        alert_send_max_retries=int(os.getenv("ALERT_SEND_MAX_RETRIES", "2")),
        alert_send_retry_backoff_seconds=float(
            os.getenv("ALERT_SEND_RETRY_BACKOFF_SECONDS", "1.5")
        ),
        alert_send_rate_limit_per_minute=int(
            os.getenv("ALERT_SEND_RATE_LIMIT_PER_MINUTE", "20")
        ),
        aliyun_access_key_id=os.getenv("ALIYUN_ACCESS_KEY_ID", ""),
        aliyun_access_key_secret=os.getenv("ALIYUN_ACCESS_KEY_SECRET", ""),
        aliyun_sms_sign_name=os.getenv("ALIYUN_SMS_SIGN_NAME", ""),
        aliyun_sms_template_code=os.getenv("ALIYUN_SMS_TEMPLATE_CODE", ""),
        aliyun_sms_phones=[x.strip() for x in phones.split(",") if x.strip()],
        feishu_webhook_url=os.getenv("FEISHU_WEBHOOK_URL", ""),
        feishu_app_id=os.getenv("FEISHU_APP_ID", ""),
        feishu_app_secret=os.getenv("FEISHU_APP_SECRET", ""),
        feishu_receive_id_type=os.getenv("FEISHU_RECEIVE_ID_TYPE", "chat_id"),
        feishu_receive_id=os.getenv("FEISHU_RECEIVE_ID", ""),
        feishu_event_verify_token=os.getenv("FEISHU_EVENT_VERIFY_TOKEN", ""),
        feishu_chat_bind_host=os.getenv("FEISHU_CHAT_BIND_HOST", "0.0.0.0"),
        feishu_chat_bind_port=int(os.getenv("FEISHU_CHAT_BIND_PORT", "18080")),
        log_dir=os.getenv("STOCK_ALERT_LOG_DIR", "./logs"),
        env=os.getenv("STOCK_ALERT_ENV", "dev"),
    )
