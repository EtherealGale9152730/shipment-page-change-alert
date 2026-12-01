from pathlib import Path

from src.shipment_monitor import ShipmentWatch, check_shipment, page_changed


class FakeClient:
    def __init__(self, page: str):
        self.page = page
        self.sent = []

    def scrape_page(self, url: str) -> str:
        return self.page

    def send_alert(self, recipient: str, subject: str, body: str) -> str:
        self.sent.append((recipient, subject, body))
        return "message-123"


def test_changed_tracking_page_sends_one_alert_and_updates_snapshot(tmp_path: Path):
    snapshot = tmp_path / "shipment.snapshot"
    snapshot.write_text("Delivered\n", encoding="utf-8")
    client = FakeClient("Delivered\nSigned by: A. Chen\n")

    result = check_shipment(
        client,
        ShipmentWatch("PKG-42", "https://carrier.example/PKG-42", "privacy@clinic.example"),
        snapshot,
    )

    assert result == "alert sent: message-123"
    assert len(client.sent) == 1
    assert client.sent[0][0] == "privacy@clinic.example"
    assert "PKG-42" in client.sent[0][1]
    assert "Signed by: A. Chen" in snapshot.read_text(encoding="utf-8")


def test_line_whitespace_does_not_create_a_change():
    assert not page_changed("In transit\n", "  In transit  \n")
