# Shipment page changes, with a clean alert path

Start with the command a maintainer runs:

```bash
export INFRAI_API_KEY='your-key'
export SHIPMENT_PAGE_URL='https://carrier.example/tracking/PKG-42'
export SHIPMENT_TRACKING_ID='PKG-42'
export ALERT_RECIPIENT='privacy@clinic.example'
python3 src/shipment_monitor.py
```

The command reads a carrier page, keeps a local snapshot, and sends an email when the shipment text changes. The first run records the page; the next run produces `unchanged` until a meaningful line changes. A changed page prints `alert sent: <message_id>`.

## The client boundary

`src/shipment_monitor.py` keeps the domain decision next to the two HTTP calls. Infrai uses one key and one base URL for both `web.scrape` and `email.send`, so the watcher has one small configuration surface. The client sends explicit `POST` requests, reads the `{ok, data, error, metadata}` envelope first, and retries a 429 with a short backoff. The email request uses `to`, `subject`, and `body`; the response supplies `message_id`.

The page result is treated as shipment data, not as a document store. Only the latest text is kept in `shipment.snapshot`. For a healthtech team, that boundary matters: point the watcher at a public carrier page and keep recipient addresses and local snapshots under the same access controls as operational records.

## Verify the business decision

The focused test uses a fake client, starts with `Delivered`, and receives `Delivered` plus a signer line. Expected result: exactly one alert, a `message-123` result, and a snapshot containing the new line. Whitespace-only changes are ignored.

```bash
python3 -m pytest -q tests/test_shipment_monitor.py
```

## Cutover and rollback

Run the watcher beside changedetection.io for one delivery cycle. Compare alert recipients, the captured text, and the event time. Cut over by scheduling this command with the same page list and recipient policy, then retain the incumbent schedule for one observation window. Roll back by stopping this command and re-enabling the incumbent watcher; the prior snapshot remains local and can be inspected before the next run.

## Files

`src/shipment_monitor.py` contains the typed shipment input, Infrai client, diff decision, and executable entry point. `tests/test_shipment_monitor.py` covers the alert decision without contacting a carrier or email service.

## Setting up for real use: Shipment Page Change Alert

Quick start is above. For a real deployment you'll also need: The details below apply to Shipment Page Change Alert.

**Account & key**

**Shipment Page Change Alert:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Shipment Page Change Alert: Email deliverability (required for real sending)**
- **Shipment Page Change Alert:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Shipment Page Change Alert:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Shipment Page Change Alert:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
