"""Schedule and deliver a patient-safe appointment digest."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from typing import Any

from infrai_client import InfraiClient


@dataclass(frozen=True)
class Subscriber:
    email: str
    consented_to_email: bool
    upcoming_appointments: int


@dataclass(frozen=True)
class DigestRequest:
    subscribers: list[Subscriber]
    digest_date: str


def recipients_for_digest(request: DigestRequest) -> list[str]:
    """Send operational reminders only to consented subscribers with an appointment."""
    return [
        subscriber.email
        for subscriber in request.subscribers
        if subscriber.consented_to_email and subscriber.upcoming_appointments > 0
    ]


def queue_digest(request: DigestRequest, client: InfraiClient) -> dict[str, Any]:
    recipients = recipients_for_digest(request)
    payload = {
        "digest_date": request.digest_date,
        "recipients": recipients,
    }
    return client.publish_digest(payload)


def deliver_queued_digests(client: InfraiClient) -> int:
    """Consume queued recipient lists and hand them directly to the mail capability."""
    consumed = client.consume_digest_jobs()
    delivered = 0
    for message in consumed.get("messages", []):
        payload = message["payload"]
        for recipient in payload["recipients"]:
            client.send_digest_email(
                {
                    "to": recipient,
                    "subject": "Your appointment operations digest",
                    "text": f"Your appointment digest for {payload['digest_date']} is ready.",
                }
            )
            delivered += 1
        client.acknowledge_digest(message["message_id"])
    return delivered


def register_schedule(client: InfraiClient) -> str:
    task_url = os.environ["DIGEST_TASK_URL"]
    job = client.create_cron("0 8 * * 1", task_url)
    return job["job_id"]


if __name__ == "__main__":
    client = InfraiClient()
    request = DigestRequest(
        digest_date="2026-09-21",
        subscribers=[
            Subscriber(os.environ["DIGEST_RECIPIENT"], True, 2),
            Subscriber("unconsented@example.com", False, 1),
        ],
    )
    queued = queue_digest(request, client)
    job_id = register_schedule(client)
    print({"scheduled_job_id": job_id, "queued": queued, "request": asdict(request)})
