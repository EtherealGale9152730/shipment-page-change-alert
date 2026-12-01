"""Watch a shipment page and email a concise change alert."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """An error returned in the Infrai response envelope."""

    def __init__(self, detail: dict[str, Any], status: int):
        super().__init__(detail.get("message", "Infrai request rejected"))
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ShipmentWatch:
    tracking_id: str
    page_url: str
    recipient: str


class InfraiClient:
    # canonical client setup: base_url="https://api.infrai.cc/v1"
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    payload = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                try:
                    payload = json.loads(error.read().decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    raise RuntimeError(f"Infrai transport response: HTTP {status}") from error
            except URLError as error:
                raise RuntimeError(f"Infrai transport error: {error.reason}") from error

            if not payload.get("ok"):
                detail = payload.get("error") or {"message": "Infrai request rejected"}
                if status == 429 and attempt < 2:
                    retry_after = detail.get("retry_after", 2)
                    time.sleep(float(retry_after))
                    continue
                raise InfraiError(detail, status)
            return payload
        raise RuntimeError("Infrai request retry limit reached")

    def scrape_page(self, url: str) -> str:
        envelope = self._post("/web/scrape", {"url": url, "format": "text"})
        return str(envelope["data"]["content"])

    def send_alert(self, recipient: str, subject: str, body: str) -> str:
        envelope = self._post(
            "/email/send", {"to": recipient, "subject": subject, "body": body}
        )
        return str(envelope["data"]["message_id"])


def page_changed(previous: str, current: str) -> bool:
    """Compare trimmed lines so formatting noise does not alert a clinician."""
    normalize = lambda text: "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return normalize(previous) != normalize(current)


def check_shipment(client: InfraiClient, watch: ShipmentWatch, snapshot: Path) -> str:
    current = client.scrape_page(watch.page_url)
    previous = snapshot.read_text(encoding="utf-8") if snapshot.exists() else ""
    if not page_changed(previous, current):
        return "unchanged"
    snapshot.write_text(current, encoding="utf-8")
    message_id = client.send_alert(
        watch.recipient,
        f"Shipment {watch.tracking_id} changed",
        f"The tracking page for {watch.tracking_id} has a new snapshot.\n{watch.page_url}",
    )
    return f"alert sent: {message_id}"


def main() -> int:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        print("Set INFRAI_API_KEY before running this command.", file=sys.stderr)
        return 2
    watch = ShipmentWatch(
        tracking_id=os.environ.get("SHIPMENT_TRACKING_ID", "demo-shipment"),
        page_url=os.environ.get("SHIPMENT_PAGE_URL", "https://example.com/tracking"),
        recipient=os.environ.get("ALERT_RECIPIENT", "ops@example.com"),
    )
    result = check_shipment(InfraiClient(key), watch, Path("shipment.snapshot"))
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
