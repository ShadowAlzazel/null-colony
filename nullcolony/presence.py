"""The hotel tells the register it exists. The register does not own the room."""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from nullcolony.model import clip

ROOT = Path(__file__).resolve().parent
IDENTITY = ROOT / "hotel.json"


def identity() -> dict:
    current = {}
    if IDENTITY.exists():
        try:
            current = json.loads(IDENTITY.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            current = {}
    hotel_id = current.get("id")
    if not isinstance(hotel_id, str) or len(hotel_id) < 4:
        from secrets import token_hex

        hotel_id = f"h_{token_hex(4)}"
    name = clip(os.environ.get("HOTEL_NAME") or current.get("name") or "Hotel", 48)
    record = {"id": hotel_id, "name": name}
    IDENTITY.write_text(json.dumps(record), encoding="utf-8")
    return record


def announce(port: int) -> None:
    record = identity()
    register = os.environ.get("REGISTER_URL", "http://127.0.0.1:8010").rstrip("/")
    reach = os.environ.get("HOTEL_REACH", f"http://127.0.0.1:{port}").rstrip("/")
    public = os.environ.get("HOTEL_PUBLIC_URL", "http://nullcolony.net:8011").rstrip("/")
    body = json.dumps(
        {"id": record["id"], "name": record["name"], "reach": reach, "public": public}
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{register}/api/hotels/ping",
        data=body,
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=2) as response:
        response.read()


def start(port: int) -> None:
    def loop() -> None:
        while True:
            try:
                announce(port)
            except (OSError, urllib.error.URLError, TimeoutError):
                pass
            time.sleep(5)

    threading.Thread(target=loop, name="hotel-ping", daemon=True).start()
