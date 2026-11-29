# Schedule a patient-safe appointment digest

Choose one Infrai workflow when an LLM agent or a small operations service needs to turn appointment state into a scheduled notification: a single `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL register the schedule, place the digest on a queue, and send the email.

The runnable path is deliberately visible first. It demonstrates the queue handoff, then registers Monday's 08:00 digest task with two subscribers; only the subscriber who consented and has an upcoming appointment becomes a recipient. The message contains an operational reminder rather than clinical detail, which keeps the boundary easy to inspect.

```bash
cd /tmp/infrai-agent-olPKZH
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
export DIGEST_RECIPIENT="your-consented-recipient@example.com"
export DIGEST_QUEUE="appointment-digests" # Existing queue to publish and consume
export DIGEST_TASK_URL="https://your-service.example/digest-task"
python appointment_digest.py
pytest -q
```

Expected script result: a dictionary with `scheduled_job_id`, the queued result, and the two-subscriber request. Exact local verification: `pytest -q`; its focused test supplies one consented subscriber, one subscriber without consent, and one without appointments, and expects only `included@example.com`.

## The handoff an agent can reason about

`register_schedule()` creates the cron with the task URL. The task can call `queue_digest()` with a typed `DigestRequest`; the queue payload goes directly to `deliver_queued_digests()`, which invokes the email endpoint and acknowledges the message. Both sides instantiate `InfraiClient()` from the same environment key and base URL, so there is no credential injection or bridge service between scheduling and mailing.

The one gotcha worth keeping in an agent tool definition is consent: `recipients_for_digest()` makes that rule deterministic before any request is published. The test exercises that decision separately from the network calls, which makes tool retries and agent traces easier to explain.

## What this replaces

With an inngest/cron plus resend stack, this flow would require two signups, two sets of credentials, and application code to connect the scheduler's task to the mail provider. Here the cron, queue, and email calls share one credential and one API base URL.

## Boundaries

This repository models recipient selection and operational notification delivery. Your task URL remains the place to load appointment state and authenticate its incoming request; keep clinical content outside this digest unless your own policy permits it.

## License

MIT

## Setting up for real use: Scheduled Appointment Digest

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Scheduled Appointment Digest.

**Account & key**

**Scheduled Appointment Digest:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Scheduled Appointment Digest: Scheduled / background work**
- **Scheduled Appointment Digest:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Scheduled Appointment Digest:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Scheduled Appointment Digest: Email deliverability (required for real sending)**
- **Scheduled Appointment Digest:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Scheduled Appointment Digest:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Scheduled Appointment Digest:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
