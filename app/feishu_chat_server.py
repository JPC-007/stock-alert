from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.clients.sms import FeishuAppBotNotifier
from app.config import get_settings
from app.db import get_session
from app.logging_util import get_logger
from app.services.chat_bot import build_reply

logger = get_logger("feishu_chat_server")
settings = get_settings()
_SEEN_EVENT_IDS: set[str] = set()


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class FeishuEventHandler(BaseHTTPRequestHandler):
    server_version = "StockAlertFeishu/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            _json_response(self, HTTPStatus.OK, {"ok": True})
            return
        _json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "message": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/feishu/events":
            _json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "message": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            payload = json.loads(raw or b"{}")
        except Exception as exc:
            logger.warning("bad request body: %s", exc)
            _json_response(self, HTTPStatus.BAD_REQUEST, {"ok": False, "message": "bad json"})
            return

        if "encrypt" in payload:
            _json_response(
                self,
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "message": "disable event encryption for this endpoint"},
            )
            return

        if payload.get("type") == "url_verification" and payload.get("challenge"):
            _json_response(self, HTTPStatus.OK, {"challenge": payload["challenge"]})
            return

        header = payload.get("header") or {}
        event = payload.get("event") or {}
        event_type = header.get("event_type", "")
        event_id = header.get("event_id", "")
        verify_token = header.get("token") or payload.get("token") or ""

        if settings.feishu_event_verify_token and verify_token != settings.feishu_event_verify_token:
            logger.warning("invalid verify token")
            _json_response(self, HTTPStatus.FORBIDDEN, {"ok": False, "message": "invalid token"})
            return

        if event_id:
            if event_id in _SEEN_EVENT_IDS:
                _json_response(self, HTTPStatus.OK, {"ok": True, "duplicate": True})
                return
            _SEEN_EVENT_IDS.add(event_id)
            if len(_SEEN_EVENT_IDS) > 1000:
                _SEEN_EVENT_IDS.pop()

        if event_type != "im.message.receive_v1":
            _json_response(self, HTTPStatus.OK, {"ok": True, "ignored": event_type or "unknown"})
            return

        sender = event.get("sender") or {}
        if sender.get("sender_type") != "user":
            _json_response(self, HTTPStatus.OK, {"ok": True, "ignored": "non-user"})
            return

        message = event.get("message") or {}
        if message.get("message_type") != "text":
            _json_response(self, HTTPStatus.OK, {"ok": True, "ignored": "non-text"})
            return

        sender_open_id = (((sender.get("sender_id") or {}).get("open_id")) or "").strip()
        if not sender_open_id:
            _json_response(self, HTTPStatus.OK, {"ok": True, "ignored": "missing sender"})
            return

        try:
            content = json.loads(message.get("content") or "{}")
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
            "reply sent event_id=%s ok=%s code=%s sender=%s",
            event_id,
            result.ok,
            result.code,
            sender_open_id,
        )
        _json_response(self, HTTPStatus.OK, {"ok": result.ok, "code": result.code})

    def log_message(self, format: str, *args: object) -> None:
        logger.info("http %s", format % args)


def run() -> None:
    server = ThreadingHTTPServer(
        (settings.feishu_chat_bind_host, settings.feishu_chat_bind_port),
        FeishuEventHandler,
    )
    logger.info(
        "feishu chat server listening on %s:%s",
        settings.feishu_chat_bind_host,
        settings.feishu_chat_bind_port,
    )
    server.serve_forever()
