from __future__ import annotations

import json

import lark_oapi as lark

from app.clients.sms import FeishuAppBotNotifier
from app.config import get_settings
from app.db import get_session
from app.logging_util import get_logger
from app.services.chat_bot import build_reply

logger = get_logger("feishu_chat_ws")
settings = get_settings()


def _handle_message(data: lark.im.v1.P2ImMessageReceiveV1) -> None:
    event = data.event
    if event is None or event.sender is None or event.message is None:
        return
    if event.sender.sender_type != "user":
        return
    if event.message.message_type != "text":
        return

    sender_id = event.sender.sender_id
    sender_open_id = (sender_id.open_id if sender_id else "") or ""
    if not sender_open_id:
        logger.info("ignored message without sender open_id")
        return

    try:
        content = json.loads(event.message.content or "{}")
    except Exception:
        content = {}
    text = (content.get("text") or "").strip()

    with get_session() as session:
        reply = build_reply(session, text)

    result = FeishuAppBotNotifier().send_text_message(
        reply,
        receive_id=sender_open_id,
        receive_id_type="open_id",
    )
    logger.info(
        "ws reply sent ok=%s code=%s sender=%s msg_id=%s",
        result.ok,
        result.code,
        sender_open_id,
        event.message.message_id,
    )


def run() -> None:
    if not settings.feishu_app_id or not settings.feishu_app_secret:
        raise RuntimeError("FEISHU_APP_ID / FEISHU_APP_SECRET is required")

    handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(_handle_message)
        .build()
    )
    logger.info("starting feishu long-connection client")
    client = lark.ws.Client(
        settings.feishu_app_id,
        settings.feishu_app_secret,
        log_level=lark.LogLevel.INFO,
        event_handler=handler,
    )
    client.start()
