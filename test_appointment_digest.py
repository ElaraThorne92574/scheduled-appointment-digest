from appointment_digest import DigestRequest, Subscriber, recipients_for_digest


def test_digest_excludes_unconsented_and_empty_appointment_subscribers() -> None:
    request = DigestRequest(
        digest_date="2026-09-21",
        subscribers=[
            Subscriber("included@example.com", True, 1),
            Subscriber("no-consent@example.com", False, 3),
            Subscriber("no-appointments@example.com", True, 0),
        ],
    )

    assert recipients_for_digest(request) == ["included@example.com"]


def test_client_uses_required_capability_fields(monkeypatch) -> None:
    from infrai_client import InfraiClient

    monkeypatch.setenv("DIGEST_QUEUE", "test-digests")
    client = InfraiClient(api_key="test")
    calls = []

    def capture(method, path, payload, **kwargs):
        calls.append((path, payload))
        return {}

    monkeypatch.setattr(client, "request", capture)
    client.publish_digest({"recipients": []})
    client.consume_digest_jobs()
    client.acknowledge_digest("message-1")
    client.send_digest_email({"to": "included@example.com"})
    assert calls == [
        ("/v1/queue/publish", {"queue": "test-digests", "payload": {"recipients": []}}),
        ("/v1/queue/consume", {"queue": "test-digests", "max_messages": 10, "visibility_timeout": 60}),
        ("/v1/queue/ack", {"queue": "test-digests", "message_id": "message-1"}),
        ("/v1/email/batch/send", {"messages": [{"to": "included@example.com"}]}),
    ]
