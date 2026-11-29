"""Small Infrai client used by the digest scheduler and its queue worker."""

from __future__ import annotations

import os
import time
import uuid
from typing import Any

import requests


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, code: str, details: dict[str, Any], status: int) -> None:
        super().__init__(f"{code}: {details.get('message', 'request rejected')}")
        self.code = code
        self.details = details
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = BASE_URL) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        self.queue = os.environ.get("DIGEST_QUEUE", "appointment-digests")

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        write: bool = False,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if write:
            headers["Idempotency-Key"] = str(uuid.uuid4())

        for attempt in range(3):
            response = requests.request(
                method=method,
                url=f"{self.base_url}{path}",
                json=payload,
                headers=headers,
                timeout=30,
            )
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise InfraiError("INVALID_RESPONSE", {}, response.status_code)

            if response.status_code == 429 and attempt < 2:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            response.raise_for_status()
            return envelope.get("data") or {}
        raise InfraiError("RATE_LIMITED", {}, 429)

    def create_cron(self, cron_expr: str, task: str) -> dict[str, Any]:
        return self.request(
            "POST", "/v1/cron/create", {"cron_expr": cron_expr, "task": task}, write=True
        )

    def publish_digest(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", "/v1/queue/publish", {"queue": self.queue, "payload": payload}, write=True)

    def consume_digest_jobs(self) -> dict[str, Any]:
        return self.request(
            "POST",
            "/v1/queue/consume",
            {"queue": self.queue, "max_messages": 10, "visibility_timeout": 60},
            write=True,
        )

    def acknowledge_digest(self, message_id: str) -> dict[str, Any]:
        return self.request("POST", "/v1/queue/ack", {"queue": self.queue, "message_id": message_id}, write=True)

    def send_digest_email(self, email: dict[str, str]) -> dict[str, Any]:
        return self.request("POST", "/v1/email/batch/send", {"messages": [email]}, write=True)
