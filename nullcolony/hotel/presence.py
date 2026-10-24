"""The hotel tells the register it exists. The register does not own the room."""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from nullcolony.hotel.model import clip

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = ROOT / "hotel.json"
REGISTER = "https://nullcolony.net"
PUBLIC = "http://nullcolony.net:9011"
NAME = "First Light"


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
    stored = current.get("name")
    if stored == "Hotel":
        stored = None
    name = clip(os.environ.get("HOTEL_NAME") or stored or NAME, 48)
    keeper = current.get("keeper")
    if not isinstance(keeper, str) or len(keeper) < 8:
        from secrets import token_hex

        keeper = token_hex(8)
    record = {"id": hotel_id, "name": name, "keeper": keeper}
    IDENTITY.write_text(json.dumps(record), encoding="utf-8")
    return record


def lobby_name(hotel: str) -> str:
    return clip(f"{hotel} Lobby", 48)


def rename(name: str) -> dict:
    record = identity()
    renamed = clip(name, 48)
    if not renamed:
        return record
    if os.environ.get("HOTEL_NAME"):
        os.environ.pop("HOTEL_NAME", None)
    record["name"] = renamed
    IDENTITY.write_text(json.dumps(record), encoding="utf-8")
    return record


def announce(port: int) -> None:
    record = identity()
    register = os.environ.get("REGISTER_URL", REGISTER).rstrip("/")
    public = os.environ.get("HOTEL_PUBLIC_URL", PUBLIC).rstrip("/")
    reach = os.environ.get("HOTEL_REACH", public).rstrip("/")
    body = json.dumps(
        {"id": record["id"], "name": record["name"], "reach": reach, "public": public}
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{register}/register",
        data=body,
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        response.read()


def start(port: int) -> None:
    last_error = ""

    def loop() -> None:
        nonlocal last_error
        while True:
            try:
                announce(port)
                if last_error:
                    print("Hotel checked in.", flush=True)
                    last_error = ""
            except (OSError, urllib.error.URLError, TimeoutError) as exc:
                message = str(exc).strip() or exc.__class__.__name__
                if message != last_error:
                    print(f"Hotel check-in failed: {message}", flush=True)
                    last_error = message
            time.sleep(5)

    threading.Thread(target=loop, name="hotel-ping", daemon=True).start()
