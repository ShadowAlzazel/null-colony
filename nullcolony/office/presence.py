"""The office checks in with Null-Colony as a private building. It is listed; it is not opened.

office.json holds the office's id, its name, the address Null-Colony gave it, and its claims on that
address at each register: secrets that guard the listing, never what is inside. Everything else is
in the vault.
"""

from __future__ import annotations

import json
import os
import secrets
import threading

from nullcolony import data, pnp
from nullcolony.checkin import CheckIn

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


def start(port: int, status=None) -> None:
    """Check in with every register, the cloud first. A register on this machine reaches the office on
    loopback; any other needs OFFICE_PUBLIC_URL, its public HTTPS address through Caddy."""
    CheckIn(
        "Office", "office", identity, _keep,
        local_reach=os.environ.get("OFFICE_REACH") or f"http://127.0.0.1:{port}",
        public_url=os.environ.get("OFFICE_PUBLIC_URL"),
        pads=pnp.pads(data.folder()),
        status=status,
    ).start()
