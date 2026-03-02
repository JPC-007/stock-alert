from __future__ import annotations

from collections.abc import Callable
import json
import time
from dataclasses import dataclass

import httpx

from app.config import get_settings


@dataclass
class SmsResult:
    ok: bool
    code: str
    message: str
    biz_id: str | None


class SmsNotifier:
    def send(self, template_params: dict[str, str]) -> SmsResult:
        raise NotImplementedError

    def send_text(self, text: str) -> SmsResult:
        return SmsResult(
            ok=False,
            code="UNSUPPORTED_TEXT_MESSAGE",
            message="plain text is not supported by this notifier",
            biz_id=None,
        )


class ConsoleSmsNotifier(SmsNotifier):
    """Local fallback notifier that prints payload."""

    def send(self, template_params: dict[str, str]) -> SmsResult:
        print("[SMS-MOCK]", json.dumps(template_params, ensure_ascii=False))
        return SmsResult(ok=True, code="OK", message="mock sent", biz_id="mock-biz-id")

    def send_text(self, text: str) -> SmsResult:
        print("[TEXT-MOCK]", text)
        return SmsResult(ok=True, code="OK", message="mock sent", biz_id="mock-biz-id")


class AliyunSmsNotifier(SmsNotifier):
    def __init__(self) -> None:
        self.settings = get_settings()

    def send(self, template_params: dict[str, str]) -> SmsResult:
        try:
            from alibabacloud_dysmsapi20170525.client import Client as Dysmsapi20170525Client
            from alibabacloud_dysmsapi20170525 import models as dysms_models
            from alibabacloud_tea_openapi import models as open_api_models
        except Exception as exc:
            return SmsResult(ok=False, code="SDK_IMPORT_ERROR", message=str(exc), biz_id=None)

        if not self.settings.aliyun_access_key_id or not self.settings.aliyun_access_key_secret:
            return SmsResult(ok=False, code="MISSING_CREDENTIAL", message="empty AK/SK", biz_id=None)

        config = open_api_models.Config(
            access_key_id=self.settings.aliyun_access_key_id,
            access_key_secret=self.settings.aliyun_access_key_secret,
        )
        config.endpoint = "dysmsapi.aliyuncs.com"
        client = Dysmsapi20170525Client(config)

        req = dysms_models.SendSmsRequest(
            sign_name=self.settings.aliyun_sms_sign_name,
            template_code=self.settings.aliyun_sms_template_code,
            phone_numbers=",".join(self.settings.aliyun_sms_phones),
            template_param=json.dumps(template_params, ensure_ascii=False),
        )
        try:
            resp = client.send_sms(req)
            body = resp.body
            ok = body.code == "OK"
            return SmsResult(
                ok=ok,
                code=body.code or "UNKNOWN",
                message=body.message or "",
                biz_id=body.biz_id,
            )
        except Exception as exc:
            return SmsResult(ok=False, code="SMS_EXCEPTION", message=str(exc), biz_id=None)


class FeishuWebhookNotifier(SmsNotifier):
    def __init__(self) -> None:
        self.settings = get_settings()

    def _post_text(self, text: str) -> SmsResult:
        if not self.settings.feishu_webhook_url:
            return SmsResult(ok=False, code="MISSING_FEISHU_WEBHOOK", message="empty webhook", biz_id=None)
        body = {"msg_type": "text", "content": {"text": text}}
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(self.settings.feishu_webhook_url, json=body)
            if resp.status_code != 200:
                return SmsResult(
                    ok=False,
                    code=f"HTTP_{resp.status_code}",
                    message=resp.text[:200],
                    biz_id=None,
                )
            data = resp.json()
            ok = data.get("StatusCode", 0) in (0, "0")
            return SmsResult(
                ok=ok,
                code=str(data.get("StatusCode", "UNKNOWN")),
                message=str(data.get("StatusMessage", "")),
                biz_id=None,
            )
        except Exception as exc:
            return SmsResult(ok=False, code="FEISHU_EXCEPTION", message=str(exc), biz_id=None)

    def send(self, template_params: dict[str, str]) -> SmsResult:
        text = (
            f"A股WL预警\n"
            f"股票: {template_params.get('name', '')}({template_params.get('code', '')})\n"
            f"当前价: {template_params.get('price', '')}\n"
            f"WL: {template_params.get('wl', '')}\n"
            f"时间: {template_params.get('time', '')}"
        )
        return self._post_text(text)

    def send_text(self, text: str) -> SmsResult:
        return self._post_text(text)


class FeishuAppBotNotifier(SmsNotifier):
    def __init__(self) -> None:
        self.settings = get_settings()

    def _build_text(self, template_params: dict[str, str]) -> str:
        return (
            f"A股WL预警\n"
            f"股票: {template_params.get('name', '')}({template_params.get('code', '')})\n"
            f"当前价: {template_params.get('price', '')}\n"
            f"WL: {template_params.get('wl', '')}\n"
            f"时间: {template_params.get('time', '')}"
        )

    def send_text_message(
        self,
        text: str,
        receive_id: str | None = None,
        receive_id_type: str | None = None,
    ) -> SmsResult:
        target_id = receive_id or self.settings.feishu_receive_id
        target_type = receive_id_type or self.settings.feishu_receive_id_type or "chat_id"

        if not self.settings.feishu_app_id or not self.settings.feishu_app_secret:
            return SmsResult(
                ok=False,
                code="MISSING_FEISHU_APP_CREDENTIAL",
                message="empty app credential",
                biz_id=None,
            )
        if not target_id:
            return SmsResult(ok=False, code="MISSING_FEISHU_RECEIVE_ID", message="empty receive id", biz_id=None)
        if target_type not in {"chat_id", "open_id", "user_id", "union_id", "email"}:
            return SmsResult(ok=False, code="INVALID_RECEIVE_ID_TYPE", message=target_type, biz_id=None)

        body = {
            "receive_id": target_id,
            "msg_type": "text",
            "content": json.dumps({"text": text}, ensure_ascii=False),
        }
        url = f"https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type={target_type}"
        try:
            with httpx.Client(timeout=10.0) as client:
                token = self._tenant_access_token(client)
                headers = {"Authorization": f"Bearer {token}"}
                resp = client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                return SmsResult(ok=False, code=f"HTTP_{resp.status_code}", message=resp.text[:200], biz_id=None)
            data = resp.json()
            if data.get("code", -1) != 0:
                return SmsResult(
                    ok=False,
                    code=str(data.get("code", "UNKNOWN")),
                    message=str(data.get("msg", "")),
                    biz_id=None,
                )
            msg_id = (((data.get("data") or {}).get("message_id")) or "")
            return SmsResult(ok=True, code="0", message="ok", biz_id=msg_id or None)
        except Exception as exc:
            return SmsResult(ok=False, code="FEISHU_APP_EXCEPTION", message=str(exc), biz_id=None)

    def _tenant_access_token(self, client: httpx.Client) -> str:
        token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.settings.feishu_app_id,
            "app_secret": self.settings.feishu_app_secret,
        }
        resp = client.post(token_url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code", -1) != 0:
            raise RuntimeError(f"token_error: {data.get('msg', 'unknown')}")
        token = data.get("tenant_access_token", "")
        if not token:
            raise RuntimeError("empty tenant_access_token")
        return token

    def send(self, template_params: dict[str, str]) -> SmsResult:
        return self.send_text_message(self._build_text(template_params))

    def send_text(self, text: str) -> SmsResult:
        return self.send_text_message(text)


class RetryingNotifier(SmsNotifier):
    def __init__(self, delegate: SmsNotifier) -> None:
        self.delegate = delegate
        self.settings = get_settings()
        self._window_started = time.monotonic()
        self._window_count = 0

    def send(self, template_params: dict[str, str]) -> SmsResult:
        return self._dispatch(lambda: self.delegate.send(template_params))

    def send_text(self, text: str) -> SmsResult:
        return self._dispatch(lambda: self.delegate.send_text(text))

    def _dispatch(self, sender: Callable[[], SmsResult]) -> SmsResult:
        attempts = max(1, self.settings.alert_send_max_retries + 1)
        last = SmsResult(ok=False, code="NO_ATTEMPT", message="no send attempted", biz_id=None)
        for attempt in range(1, attempts + 1):
            if not self._reserve_slot():
                return SmsResult(
                    ok=False,
                    code="RATE_LIMITED",
                    message="per-minute send limit reached",
                    biz_id=None,
                )
            last = sender()
            if last.ok or not self._is_retryable(last):
                return last
            if attempt < attempts:
                time.sleep(self.settings.alert_send_retry_backoff_seconds * attempt)
        return last

    def _reserve_slot(self) -> bool:
        limit = max(1, self.settings.alert_send_rate_limit_per_minute)
        now = time.monotonic()
        if now - self._window_started >= 60:
            self._window_started = now
            self._window_count = 0
        if self._window_count >= limit:
            return False
        self._window_count += 1
        return True

    @staticmethod
    def _is_retryable(result: SmsResult) -> bool:
        if result.ok:
            return False
        if result.code.startswith("HTTP_5"):
            return True
        return result.code in {
            "SMS_EXCEPTION",
            "FEISHU_EXCEPTION",
            "FEISHU_APP_EXCEPTION",
            "RATE_LIMITED_BY_UPSTREAM",
        }
