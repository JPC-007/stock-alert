from __future__ import annotations

from app.bootstrap import build_sms_notifier
from app.logging_util import get_logger

logger = get_logger("admin_alert")


def send_admin_alert(title: str, lines: list[str]) -> None:
    notifier = build_sms_notifier()
    message = "\n".join([title, *lines])
    result = notifier.send_text(message)
    if result.ok:
        return
    logger.error(
        "admin alert failed, code=%s message=%s",
        result.code,
        result.message,
    )
