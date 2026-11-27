"""The office checks in with Null-Colony as a private building. It is listed; it is not opened.

office.json holds only what is public anyway: the office's id, its name, and the address
Null-Colony gave it. Everything else is in the vault.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request

from nullcolony import data
from nullcolony.hotel.presence import reason

REGISTER = "https://nullcolony.net"
NAME = "The Office"

_lock = threading.Lock()
_record: dict | None = None


def identity() -> dict:
    global _record
    with _lock:
        if _record is None:
            target = data.path("office.json")
            current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
            record = dict(current)
            if not isinstance(record.get("id"), str) or len(record["id"]) < 4:
                record["id"] = f"o_{secrets.token_hex(4)}"
            record["name"] = str(record.get("name") or os.environ.get("OFFICE_NAME") or NAME)[:48]
            if record != current:
                data.write_json(target, record)
            _record = record
        return dict(_record)


def _keep(**changes) -> None:
    global _record
    identity()
    with _lock:
        _record = {**_record, **changes}
        data.write_json(data.path("office.json"), _record)


def announce(port: int) -> None:
    record = identity()
    register = os.environ.get("REGISTER_URL", REGISTER).rstrip("/")
    # The office listens only on this machine. The register, on the same machine, reaches it here.
    reach = os.environ.get("OFFICE_REACH", f"http://127.0.0.1:{port}").rstrip("/")
    body = json.dumps(
        {"id": record["id"], "name": record["name"], "kind": "office", "reach": reach, "public": reach}
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{register}/register", data=body, headers={"content-type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        reply = json.loads(response.read().decode("utf-8") or "{}")
    address = reply.get("mcp") if isinstance(reply, dict) else None
    if isinstance(address, str) and address and address != record.get("mcp"):
        _keep(mcp=address)
        print(f"Null-Colony address: {address}", flush=True)


def start(port: int) -> None:
    def loop() -> None:
        last_error = ""
        while True:
            try:
                announce(port)
                if last_error:
                    print("Office checked in.", flush=True)
                    last_error = ""
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                message = reason(exc)
                if message != last_error:
                    print(f"Office check-in failed: {message}", flush=True)
                    last_error = message
            time.sleep(5)

    threading.Thread(target=loop, name="office-ping", daemon=True).start()
