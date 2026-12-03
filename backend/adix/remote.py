"""Bounded phone-companion authentication and notification storage helpers."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import time
import uuid
from dataclasses import dataclass


PAIRING_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LOGGER = logging.getLogger("adix.remote")


def digest_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_pairing_code() -> str:
    return "".join(secrets.choice(PAIRING_CODE_ALPHABET) for _ in range(10))


def new_device_token() -> str:
    return secrets.token_urlsafe(32)


@dataclass(frozen=True)
class RemotePairing:
    pairing_id: str
    code: str
    expires_at: float


class RemoteCompanion:
    """Issue expiring pairing codes and revocable device tokens.

    Pairing codes are short-lived and one-time. Device tokens are never stored
    in plaintext, so a database copy alone cannot authenticate a phone.
    """

    def __init__(self, store, pairing_ttl_seconds: int = 300, device_ttl_seconds: int = 30 * 24 * 3600):
        self.store = store
        self.pairing_ttl_seconds = pairing_ttl_seconds
        self.device_ttl_seconds = device_ttl_seconds
        self.active_requests = 0
        self.last_activity_at = 0.0
        self.last_activity_kind = ""

    def begin_activity(self, kind: str) -> None:
        self.active_requests += 1
        self.last_activity_at = time.time()
        self.last_activity_kind = kind

    def end_activity(self, kind: str) -> None:
        self.active_requests = max(0, self.active_requests - 1)
        self.last_activity_at = time.time()
        self.last_activity_kind = kind

    def activity(self) -> dict:
        return {
            "active": self.active_requests > 0,
            "active_requests": self.active_requests,
            "last_activity_at": self.last_activity_at,
            "last_activity_kind": self.last_activity_kind or None,
        }

    def create_pairing(self, device_name: str | None = None) -> RemotePairing:
        code = new_pairing_code()
        pairing_id = str(uuid.uuid4())
        expires_at = time.time() + self.pairing_ttl_seconds
        self.store.create_remote_pairing(
            pairing_id=pairing_id,
            code_hash=digest_secret(code),
            device_name=(device_name or "ADEX phone")[:80],
            expires_at=expires_at,
        )
        return RemotePairing(pairing_id=pairing_id, code=code, expires_at=expires_at)

    def exchange(self, code: str, device_name: str | None = None) -> dict | None:
        normalized = "".join(str(code or "").upper().split())
        if len(normalized) != 10 or any(char not in PAIRING_CODE_ALPHABET for char in normalized):
            return None
        pairing = self.store.consume_remote_pairing(digest_secret(normalized))
        if pairing is None:
            return None
        token = new_device_token()
        device_id = str(uuid.uuid4())
        expires_at = time.time() + self.device_ttl_seconds
        self.store.create_remote_device(
            device_id=device_id,
            device_name=(device_name or pairing["device_name"] or "ADEX phone")[:80],
            token_hash=digest_secret(token),
            created_at=time.time(),
            expires_at=expires_at,
        )
        return {
            "device_id": device_id,
            "device_name": (device_name or pairing["device_name"] or "ADEX phone")[:80],
            "token": token,
            "expires_at": expires_at,
        }

    def authenticate(self, token: str | None) -> dict | None:
        if not token or len(token) > 256:
            return None
        device = self.store.get_remote_device(digest_secret(token))
        if device is None or device["revoked_at"] is not None or device["expires_at"] <= time.time():
            return None
        self.store.touch_remote_device(device["device_id"], time.time())
        return device

    def revoke(self, device_id: str) -> bool:
        return self.store.revoke_remote_device(device_id, time.time())

    def add_notification(self, title: str, body: str, level: str = "info") -> str:
        notification_id = self.store.add_remote_notification(
            notification_id=str(uuid.uuid4()),
            title=title[:120],
            body=body[:2000],
            level=level if level in {"info", "success", "warning", "error"} else "info",
            created_at=time.time(),
        )
        self._send_push(title[:120], body[:2000], level)
        return notification_id

    def notifications(self, after_id: str | None = None, limit: int = 50) -> list[dict]:
        return self.store.remote_notifications(after_id=after_id, limit=min(max(limit, 1), 100))

    def push_config(self) -> dict:
        public_key = os.environ.get("ADIX_WEB_PUSH_VAPID_PUBLIC_KEY", "").strip()
        subject = os.environ.get("ADIX_WEB_PUSH_VAPID_SUBJECT", "").strip()
        return {
            "enabled": bool(public_key and subject and os.environ.get("ADIX_WEB_PUSH_VAPID_PRIVATE_KEY", "").strip()),
            "public_key": public_key or None,
            "subject": subject or None,
        }

    def register_push_subscription(self, device_id: str, endpoint: str, keys: dict[str, str]):
        p256dh = keys.get("p256dh", "")
        auth = keys.get("auth", "")
        if not p256dh or not auth:
            raise ValueError("Push subscription keys are incomplete.")
        self.store.upsert_remote_push_subscription(
            subscription_id=str(uuid.uuid4()),
            device_id=device_id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            created_at=time.time(),
        )

    def _send_push(self, title: str, body: str, level: str):
        config = self.push_config()
        if not config["enabled"]:
            return
        try:
            from pywebpush import WebPushException, webpush
            from requests import RequestException
        except ImportError:
            LOGGER.warning("Web Push is configured but pywebpush is not installed.")
            return
        payload = json.dumps({"title": title, "body": body, "level": level})
        for subscription in self.store.remote_push_subscriptions():
            subscription_info = {
                "endpoint": subscription["endpoint"],
                "keys": {"p256dh": subscription["p256dh"], "auth": subscription["auth"]},
            }
            try:
                webpush(
                    subscription_info=subscription_info,
                    data=payload,
                    vapid_private_key=os.environ["ADIX_WEB_PUSH_VAPID_PRIVATE_KEY"],
                    vapid_claims={"sub": config["subject"]},
                )
            except (WebPushException, RequestException, OSError, ValueError) as error:
                status_code = getattr(getattr(error, "response", None), "status_code", None)
                if status_code in {404, 410}:
                    self.store.revoke_remote_push_subscription(subscription["endpoint"])
                else:
                    LOGGER.warning("Web Push delivery failed for a paired device: %s", error)
