"""NUMEN's doors on the register. The register's handler passes /api/numen/... here.

    GET  /api/numen/key       the pass key's public half, for a place to check passes with
    GET  /api/numen/<name>    one account as anyone may read it
    POST /api/numen/account   make an account: open to anyone for now, a few an hour from one place
    POST /api/numen/self      read your own account, or change it; Authorization: Bearer nms_...
    POST /api/numen/secret    a new secret for your own account; the old one stops at once
    POST /api/numen/pass      a pass for one place; Authorization: Bearer nms_...
    POST /api/numen/passkeys  your passkeys; .../ask-add, .../add and .../remove change them
    POST /api/numen/passkeys/ask-sign-in, .../sign-in    a session for a passkey's proof

Where a secret is asked for, a session (ncs1...) from a passkey does as well.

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

from nullcolony.numen import account as accounts, passes, passkeys, store
from nullcolony.register.ledger import TursoError

NEW_PER_HOUR = 3  # from one place
NEW_PER_HOUR_ALL = 30  # from everywhere, counted in the database


def _proof(body: dict) -> dict:
    return body["credential"] if isinstance(body.get("credential"), dict) else {}


class NumenError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Numen:
    def __init__(self, runner, key: str | None, known_place, site: str = passkeys.SITE):
        self.runner = runner
        self.key = (key or "").strip() or None
        self.public = passes.public_of(self.key) if self.key else None
        self.known_place = known_place
        self.site = site.rstrip("/")
        self._new: dict[str, deque] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, runner, known_place) -> "Numen":
        return cls(runner, os.environ.get("NUMEN_PASS_KEY"), known_place,
                   os.environ.get("NUMEN_SITE") or passkeys.SITE)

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
                return 200, {"account": self._shown(found)}
            if method == "POST" and parts == ["account"]:
                return 201, self.make_account(body, source)
            if method == "POST" and parts == ["self"]:
                return 200, self.own(body, bearer)
            if method == "POST" and parts == ["secret"]:
                return 200, {"secret": store.rotate(self.runner, self._wearer(bearer)["numen_id"]),
                             "note": "Keep the secret. It is shown once, and the old one no longer works."}
            if method == "POST" and parts[:1] == ["passkeys"] and len(parts) <= 2:
                return 200, self.passkeys(parts[1] if len(parts) == 2 else "", body, bearer)
            if method == "POST" and parts == ["pass"]:
                return 200, self.give_pass(body, bearer)
            raise NumenError("Not found", 404)
        except (accounts.AccountError, passkeys.PasskeyError) as exc:
            return 400, {"error": str(exc)}
        except NumenError as exc:
            return exc.status, {"error": str(exc)}
        except (sqlite3.Error, TursoError):
            return 503, {"error": "NUMEN's database did not answer. Are its tables laid?"}

    def make_account(self, body: dict, source: str) -> dict:
        held = self._gently(source)
        made, secret = accounts.make(
            str(body.get("kind") or ""), str(body.get("name") or ""), str(body.get("true_form") or ""),
            body.get("platform"), body.get("kernel"), body.get("github"))
        store.add(self.runner, made)
        held.append(time.monotonic())
        return {"account": accounts.shown(made), "secret": secret,
                "note": "Keep the secret. It is shown once and never again."}

    def _shown(self, account: dict) -> dict:
        return accounts.shown(account, store.look(self.runner, account["numen_id"]))

    def _wearer(self, bearer: str) -> dict:
        if bearer.startswith(passkeys.SESSION + "."):
            try:
                wearer = passkeys.read_session(self.public, bearer, lambda numen_id: store.by_id(self.runner, numen_id))
            except passkeys.PasskeyError as exc:
                raise NumenError(str(exc), 401) from exc
            if wearer["retired_at"] is not None:
                raise NumenError("That account is retired.", 401)
            return wearer
        if not bearer.startswith(accounts.SECRET):
            raise NumenError("This needs the account's secret in Authorization: Bearer nms_...", 401)
        wearer = store.by_secret(self.runner, bearer)
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That secret opens no living account.", 401)
        return wearer

    def own(self, body: dict, bearer: str) -> dict:
        """The account the secret opens, after any changes sent. Sent nothing, it only reads."""
        wearer = self._wearer(bearer)
        changes = accounts.changes_of(body)
        if changes:
            store.change(self.runner, wearer["numen_id"], changes)
        return {"account": self._shown(wearer | {key: changes[key] for key in changes if key in wearer})}

    def passkeys(self, step: str, body: dict, bearer: str) -> dict:
        if step == "ask-sign-in":
            return passkeys.ask_to_sign_in(self.key, self.site)
        if step == "sign-in":
            return self._sign_in(body)
        wearer = self._wearer(bearer)
        numen_id = wearer["numen_id"]
        held = store.passkeys_of(self.runner, numen_id)
        if step == "ask-add":
            return passkeys.ask_to_add(self.key, wearer, [one["passkey"] for one in held], self.site)
        if step == "add":
            if len(held) >= passkeys.MOST:
                raise NumenError(f"An account holds at most {passkeys.MOST} passkeys. Remove one first.")
            made, used = passkeys.added(self.public, wearer, _proof(body), str(body.get("ticket") or ""), self.site)
            store.spend(self.runner, used)
            store.add_passkey(self.runner, made)
        elif step == "remove":
            store.remove_passkey(self.runner, numen_id, str(body.get("passkey") or ""))
        elif step:
            raise NumenError("Not found", 404)
        if step:
            held = store.passkeys_of(self.runner, numen_id)
        return {"passkeys": [{key: one[key] for key in ("passkey", "made_at", "used_at")} for one in held]}

    def _sign_in(self, body: dict) -> dict:
        proof = _proof(body)
        held = store.passkey(self.runner, str(proof.get("id") or ""))
        wearer = store.by_id(self.runner, held["numen_id"]) if held else None
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That passkey opens no living account here.", 401)
        count, used = passkeys.signed_in(self.public, held, proof, str(body.get("ticket") or ""), self.site)
        store.spend(self.runner, used)
        store.use_passkey(self.runner, held["passkey"], count)
        return {"account": self._shown(wearer), "session": passkeys.session(self.key, wearer)}

    def give_pass(self, body: dict, bearer: str) -> dict:
        wearer = self._wearer(bearer)
        place = str(body.get("place") or "").strip()
        if not place or not self.known_place(place):
            raise NumenError("The register does not know that place: a pass is only for a building it knows.", 404)
        may = body.get("may") if isinstance(body.get("may"), list) else passes.VERBS
        token, payload = passes.make(self.key, wearer, place, may)
        store.record_pass(self.runner, payload)
        return {"pass": token, "expires": payload["expires"]}

    def _gently(self, source: str) -> deque:
        """Refuse past either limit. Returns this place's own count, which only a made account adds to: a
        taken name costs nothing. That count is in memory, so a restart forgives; the one for all is not."""
        if store.made_since(self.runner, time.time() - 3600) >= NEW_PER_HOUR_ALL:
            raise NumenError("Many accounts were made this hour. Try again in a while.", 429)
        if not source:
            return deque()
        moment = time.monotonic()
        with self._lock:
            held = self._new.setdefault(source, deque())
            while held and moment - held[0] > 3600:
                held.popleft()
            if len(held) >= NEW_PER_HOUR:
                raise NumenError("Gently: that is enough new accounts from one place for an hour.", 429)
            return held
