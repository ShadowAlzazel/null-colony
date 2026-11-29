"""The exchange checks in with Null-Colony. exchange.json holds its id, its name, its keeper key, the
address Null-Colony gave it, and its claims on that address. Its items are kept apart, in
exchange_state.json."""

from __future__ import annotations

import json
import os
import secrets
import threading

from nullcolony import data, pnp
from nullcolony.checkin import CheckIn

NAME = "The Exchange"

_lock = threading.Lock()
_record: dict | None = None


def identity() -> dict:
    global _record
    with _lock:
        if _record is None:
            target = data.path("exchange.json")
            current = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
            record = dict(current)
            if not isinstance(record.get("id"), str) or len(record["id"]) < 4:
                record["id"] = f"x_{secrets.token_hex(4)}"
            record["name"] = str(record.get("name") or os.environ.get("EXCHANGE_NAME") or NAME)[:48]
            if not isinstance(record.get("keeper"), str) or len(record["keeper"]) < 16:
                record["keeper"] = secrets.token_hex(12)
            if record != current:
                data.write_json(target, record)
            _record = record
        return dict(_record)


def _keep(**changes) -> None:
    global _record
    identity()
    with _lock:
        _record = {**_record, **changes}
        data.write_json(data.path("exchange.json"), _record)


def start(port: int, status=None) -> None:
    """Check in with every register, the cloud first. A register on this machine reaches the exchange on
    loopback; any other needs EXCHANGE_PUBLIC_URL, its public HTTPS address through Caddy."""
    CheckIn(
        "Exchange", "exchange", identity, _keep,
        local_reach=os.environ.get("EXCHANGE_REACH") or f"http://127.0.0.1:{port}",
        public_url=os.environ.get("EXCHANGE_PUBLIC_URL"),
        pads=pnp.pads(data.folder()),
        status=status,
    ).start()
