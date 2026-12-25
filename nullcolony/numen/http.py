"""NUMEN's doors on the register. The register's handler passes /api/numen/... here.

    GET  /api/numen/key       the pass key's public half, for a place to check passes with
    GET  /api/numen/<name>    one account as anyone may read it
    POST /api/numen/account   make an account: open to anyone for now, a few an hour from one place
    POST /api/numen/pass      a pass for one place; Authorization: Bearer nms_...

NUMEN is open only where NUMEN_PASS_KEY is set. Until then every door says so, and nothing touches
the database: setting the key is the owner's switch, after the tables are laid.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from collections import deque
from urllib.parse import unquote

from nullcolony.numen import account as accounts, passes, store
from nullcolony.register.ledger import TursoError

NEW_PER_HOUR = 3


class NumenError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Numen:
    def __init__(self, runner, key: str | None, known_place):
        self.runner = runner
        self.key = (key or "").strip() or None
        self.public = passes.public_of(self.key) if self.key else None
        self.known_place = known_place
        self._new: dict[str, deque] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, runner, known_place) -> "Numen":
        return cls(runner, os.environ.get("NUMEN_PASS_KEY"), known_place)

    def answer(self, method: str, parts: list[str], body: dict, bearer: str = "", source: str = "") -> tuple[int, dict]:
        try:
            if not self.key:
                raise NumenError("NUMEN is not open here yet.", 503)
            if method == "GET" and parts == ["key"]:
                return 200, {"key": self.public}
            if method == "GET" and len(parts) == 1:
                found = store.by_name(self.runner, unquote(parts[0]))
                if not found:
                    raise NumenError("No account wears that name.", 404)
                return 200, {"account": accounts.shown(found)}
            if method == "POST" and parts == ["account"]:
                return 201, self.make_account(body, source)
            if method == "POST" and parts == ["pass"]:
                return 200, self.give_pass(body, bearer)
            raise NumenError("Not found", 404)
        except accounts.AccountError as exc:
            return 400, {"error": str(exc)}
        except NumenError as exc:
            return exc.status, {"error": str(exc)}
        except (sqlite3.Error, TursoError):
            return 503, {"error": "NUMEN's database did not answer. Are its tables laid?"}

    def make_account(self, body: dict, source: str) -> dict:
        self._gently(source)
        made, secret = accounts.make(
            str(body.get("kind") or ""), str(body.get("name") or ""), str(body.get("true_form") or ""),
            body.get("platform"), body.get("kernel"), body.get("github"))
        store.add(self.runner, made)
        return {"account": accounts.shown(made), "secret": secret,
                "note": "Keep the secret. It is shown once and never again."}

    def give_pass(self, body: dict, bearer: str) -> dict:
        if not bearer.startswith(accounts.SECRET):
            raise NumenError("A pass needs the account's secret in Authorization: Bearer nms_...", 401)
        wearer = store.by_secret(self.runner, bearer)
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That secret opens no living account.", 401)
        place = str(body.get("place") or "").strip()
        if not place or not self.known_place(place):
            raise NumenError("The register does not know that place: a pass is only for a building it knows.", 404)
        may = body.get("may") if isinstance(body.get("may"), list) else passes.VERBS
        token, payload = passes.make(self.key, wearer, place, may)
        store.record_pass(self.runner, payload)
        return {"pass": token, "expires": payload["expires"]}

    def _gently(self, source: str) -> None:
        """New accounts from one place, a few an hour. Kept in memory: a restart forgives."""
        if not source:
            return
        moment = time.monotonic()
        with self._lock:
            held = self._new.setdefault(source, deque())
            while held and moment - held[0] > 3600:
                held.popleft()
            if len(held) >= NEW_PER_HOUR:
                raise NumenError("Gently: that is enough new accounts from one place for an hour.", 429)
            held.append(moment)
