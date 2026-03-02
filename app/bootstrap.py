from __future__ import annotations

from app.clients.market_data import MarketDataClient, MockMarketDataClient, TushareMarketDataClient
from app.clients.sms import (
    AliyunSmsNotifier,
    ConsoleSmsNotifier,
    FeishuAppBotNotifier,
    FeishuWebhookNotifier,
    RetryingNotifier,
    SmsNotifier,
)
from app.config import get_settings


def build_market_client() -> MarketDataClient:
    settings = get_settings()
    if settings.data_source == "mock":
        return MockMarketDataClient()
    if settings.data_source not in {"", "tushare"}:
        raise RuntimeError(
            f"unsupported STOCK_ALERT_DATA_SOURCE={settings.data_source!r}; "
            "use 'tushare' or explicit 'mock'"
        )
    if not settings.tushare_token:
        raise RuntimeError(
            "TUSHARE_TOKEN is required when STOCK_ALERT_DATA_SOURCE is not 'mock'"
        )
    return TushareMarketDataClient()


def build_sms_notifier() -> SmsNotifier:
    settings = get_settings()
    notifier: SmsNotifier
    if settings.feishu_app_id and settings.feishu_app_secret and settings.feishu_receive_id:
        notifier = FeishuAppBotNotifier()
    elif settings.feishu_webhook_url:
        notifier = FeishuWebhookNotifier()
    elif settings.env == "prod":
        notifier = AliyunSmsNotifier()
    else:
        notifier = ConsoleSmsNotifier()
    return RetryingNotifier(notifier)
