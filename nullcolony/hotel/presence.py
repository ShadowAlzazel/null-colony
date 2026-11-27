"""The hotel tells the register it exists. The register does not own the room."""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request

from nullcolony import data
from nullcolony.hotel.model import clip

REGISTER = "https://nullcolony.net"
NAME = "First Light"

# The identity is read once and kept here. It is written only when it changes, whole, so a
# reader in another thread can never find it empty and mint a new hotel.
_lock = threading.Lock()
_record: dict | None = None


def _load() -> dict:
    target = data.path("hotel.json")
    current = {}
    if target.exists():
        try:
            current = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(
                f"{target} cannot be read. It holds the hotel's ID and keeper key. "
                "Fix or restore it rather than start as a new hotel."
            ) from exc
    record = dict(current)
    if not isinstance(record.get("id"), str) or len(record["id"]) < 4:
        record["id"] = f"h_{secrets.token_hex(4)}"
    if record.get("name") in (None, "", "Hotel"):
        # A new hotel keeps the name it was started with.
        record["name"] = os.environ.get("HOTEL_NAME") or NAME
    record["name"] = clip(str(record["name"]), 48)
    if not isinstance(record.get("keeper"), str) or len(record["keeper"]) < 8:
        record["keeper"] = secrets.token_hex(8)
    if record != current:
        data.write_json(target, record)
    return record


def identity() -> dict:
    global _record
    with _lock:
        if _record is None:
            _record = _load()
        shown = dict(_record)
    if os.environ.get("HOTEL_NAME"):
        shown["name"] = clip(os.environ["HOTEL_NAME"], 48)
    return shown


def _keep(**changes) -> dict:
    global _record
    with _lock:
        if _record is None:
            _record = _load()
        if all(_record.get(key) == value for key, value in changes.items()):
            return dict(_record)
        _record = {**_record, **changes}
        data.write_json(data.path("hotel.json"), _record)
        return dict(_record)


def lobby_name(hotel: str) -> str:
    return clip(f"{hotel} Lobby", 48)


def rename(name: str) -> dict:
    renamed = clip(name, 48)
    if not renamed:
        return identity()
    os.environ.pop("HOTEL_NAME", None)
    return _keep(name=renamed)


def announce(port: int) -> None:
    record = identity()
    register = os.environ.get("REGISTER_URL", REGISTER).rstrip("/")
    # Its address on the internet, if it has one. Without, only a register on this machine can list it.
    public = os.environ.get("HOTEL_PUBLIC_URL", f"http://127.0.0.1:{port}").rstrip("/")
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
        reply = json.loads(response.read().decode("utf-8") or "{}")
    # Null-Colony assigns the address. The hotel keeps what it was given.
    address = reply.get("mcp") if isinstance(reply, dict) else None
    if isinstance(address, str) and address and address != record.get("mcp"):
        _keep(mcp=address)
        print(f"Null-Colony address: {address}", flush=True)


def reason(exc: Exception) -> str:
    """Why a check-in failed, in the register's own words when it gave any."""
    if isinstance(exc, urllib.error.HTTPError):
        try:
            said = json.loads(exc.read().decode("utf-8")).get("error")
        except (OSError, ValueError, AttributeError):
            said = None
        if said:
            return f"{said} (HTTP {exc.code})"
    return str(exc).strip() or exc.__class__.__name__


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
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                message = reason(exc)
                if message != last_error:
                    print(f"Hotel check-in failed: {message}", flush=True)
                    last_error = message
            time.sleep(5)

    threading.Thread(target=loop, name="hotel-ping", daemon=True).start()
