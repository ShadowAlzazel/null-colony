"""NUMEN's doors on the register. The register's handler passes /api/numen/... here.

    GET  /api/numen/key       the pass key's public half, for a place to check passes with
    GET  /api/numen/cancelled?place=<place>  pass ids cancelled for that place in the last hour
    GET  /api/numen/<name>    one account as anyone may read it
    POST /api/numen/account   make an account: open to anyone for now, a few an hour from one place
    POST /api/numen/self      read your own account, or change it; Authorization: Bearer nms_...
    POST /api/numen/secret    a new secret for your own account; the old one stops at once
    POST /api/numen/pass      a pass for one place; Authorization: Bearer nms_...
    POST /api/numen/sign-out  end an opaque ncs_ session in the database
    POST /api/numen/passkeys  your passkeys; .../ask-add, .../add and .../remove change them
    POST /api/numen/passkeys/ask-sign-in, .../sign-in    a session for a passkey's proof
    GET  /api/numen/links     which outside services may be used here
    POST /api/numen/links     yours; .../ask then .../back go through one, and .../remove unlinks it
    POST /api/numen/apps      the apps let in as you; .../remove ends one, .../ask and .../allow let one in

    /h/<address>/oauth        a building's sign-in for apps, and /register and /token under it (apps.py)

Where a secret is asked for, an opaque session (ncs_...) from a passkey or a linked service works as well,
except /secret, passkeys/add, passkeys/remove and links/remove, which require the secret or a passkey proof
made in the last five minutes.

NUMEN is open only where NUMEN_PASS_KEY is set. Until then every door says so, and nothing touches
the database: setting the key is the owner's switch, after the tables are laid.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import unquote

from nullcolony import data, pnp
from nullcolony.numen import account as accounts, apps, links, passes, passkeys, store
from nullcolony.register.ledger import TursoError

NEW_PER_HOUR = 3  # from one place
NEW_PER_HOUR_ALL = 30  # from everywhere, counted in the database
MOST_LOOKS = 100  # in one question
MOST_FACES = 20  # with their glass, up to 16,000 characters each; and as few names, so guessing them stays slow


def _proof(body: dict) -> dict:
    return body["credential"] if isinstance(body.get("credential"), dict) else {}


def _wearable(name: str) -> str:
    """The name as an account wears it, or "" when none could."""
    try:
        return accounts.name_of(name)
    except accounts.AccountError:
        return ""


class NumenError(Exception):
    def __init__(self, message: str, status: int = 400, extra: dict | None = None):
        super().__init__(message)
        self.status = status
        self.extra = extra or {}


class Numen:
    def __init__(self, runner, key: str | None, known_place, site: str = passkeys.SITE,
                 ways: dict | None = None, fetch=links._asked, building=lambda _address: None,
                 ticket_key: str | None = None, pause=time.sleep, pads: Path | None = None,
                 cloud: bool | None = None):
        self.runner = runner
        self.key = (key or "").strip() or None
        self.public = passes.public_of(self.key) if self.key else None
        self.ticket_key = (passkeys.new_ticket_key() if ticket_key is None else ticket_key.strip()) or None
        self.known_place = known_place
        self.site = site.rstrip("/")
        self.ways = ways or {}
        self.fetch = fetch
        # building(address) -> {address, place, name, door}, for a building whose door takes sign-ins
        self.building = building
        self.pause = pause
        self.pads = Path(pads) if pads is not None else pnp.pads(data.folder()) / "numen"
        self.cloud = bool(os.environ.get("VERCEL")) if cloud is None else cloud
        self._new: dict[str, deque] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, runner, known_place, building=lambda _address: None) -> "Numen":
        return cls(runner, os.environ.get("NUMEN_PASS_KEY"), known_place,
                   os.environ.get("NUMEN_SITE") or passkeys.SITE, links.open_ways(os.environ),
                   building=building, ticket_key=(os.environ.get("NUMEN_TICKET_KEY") or "").strip())

    def _ticket_key(self) -> str:
        if not self.ticket_key:
            raise NumenError("Passkeys and linked sign-in are not open here yet (NUMEN_TICKET_KEY not set).", 503)
        return self.ticket_key

    def answer(self, method: str, parts: list[str], body: dict, bearer: str = "", source: str = "",
               query: dict | None = None, local: bool = False) -> tuple[int, dict]:
        try:
            if not self.key:
                raise NumenError("NUMEN is not open here yet.", 503)
            if pnp.on() and method == "POST" and self.cloud:
                raise NumenError("This cloud copy of NUMEN is frozen under the P = NP switch. Use the register on your own machine.", 403)
            if method == "GET" and parts == ["key"]:
                return 200, {"key": self.public}
            if method == "GET" and parts == ["cancelled"]:
                return 200, self.cancelled(query or {})
            if method == "GET" and parts == ["looks"]:
                return 200, self.looks(query or {})
            if method == "GET" and parts == ["links"]:
                return 200, {"ways": [{"way": way, "called": links.called(way)} for way in self.ways]}
            if method == "GET" and len(parts) == 1:
                found = store.with_look(self.runner, accounts.name_of(unquote(parts[0])))
                if not found:
                    raise NumenError("No account wears that name.", 404)
                return 200, {"account": accounts.shown(*found)}
            if method == "POST" and parts == ["account"]:
                return 201, self.make_account(body, source, local=local)
            if method == "POST" and parts == ["self"]:
                return 200, self.own(body, bearer, local=local)
            if method == "POST" and parts == ["secret"]:
                return 200, {"secret": store.rotate(self.runner, self._fresh_wearer(bearer, body=body, local=local)["numen_id"]),
                             "note": "Keep the secret. It is shown once, and the old one no longer works."}
            if method == "POST" and parts == ["sign-out"]:
                if bearer.startswith(passkeys.SESSION):
                    store.end_session(self.runner, bearer)
                return 200, {"signed_out": True}
            if method == "POST" and parts[:1] == ["passkeys"] and len(parts) <= 2:
                return 200, self.passkeys(parts[1] if len(parts) == 2 else "", body, bearer, local=local)
            if method == "POST" and parts[:1] == ["links"] and len(parts) <= 2:
                return 200, self.links(parts[1] if len(parts) == 2 else "", body, bearer, local=local)
            if method == "POST" and parts[:1] == ["apps"] and len(parts) <= 2:
                return 200, self.apps(parts[1] if len(parts) == 2 else "", body, bearer, local=local)
            if method == "POST" and parts == ["pass"]:
                return 200, self.give_pass(body, bearer, local=local)
            raise NumenError("Not found", 404)
        except (accounts.AccountError, passkeys.PasskeyError, links.LinkError, apps.Refused) as exc:
            return 400, {"error": str(exc)}
        except NumenError as exc:
            return exc.status, {"error": str(exc), **exc.extra}
        except (sqlite3.Error, TursoError):
            return 503, {"error": "NUMEN's database did not answer. Are its tables laid?"}

    def make_account(self, body: dict, source: str, local: bool = False) -> dict:
        if pnp.on() and not local:
            raise NumenError(f"{pnp.SAID} Make new accounts on the register's own machine.", 403)
        held = self._gently(source)
        person = links.made_with(self._ticket_key(), str(body["link"])) if body.get("link") else None
        if person and str(body.get("kind") or "") != "person":
            raise NumenError(f"{links.called(person['way'])} is for people. An agent's account is made without it.")
        if person and store.link(self.runner, person["way"], person["subject"]):
            raise NumenError(f"That {links.called(person['way'])} account opens a NUMEN already. Sign in with it.")
        made, secret = accounts.make(
            str(body.get("kind") or ""), str(body.get("name") or ""), str(body.get("true_form") or ""),
            body.get("platform"), body.get("kernel"), body.get("github"))
        store.add(self.runner, made)
        if source:
            store.record_signup(self.runner, source)
        held.append(time.monotonic())
        if person:
            store.add_link(self.runner, links.row(made["numen_id"], person["way"], person["subject"], person["known_as"]))
        return {"account": accounts.shown(made), "secret": secret,
                "note": "Keep the secret. It is shown once and never again."}

    def _shown(self, account: dict) -> dict:
        return accounts.shown(account, store.look(self.runner, account["numen_id"]))

    def _open_session(self, wearer: dict, via: str) -> str:
        token, row = passkeys.new_session(wearer, via)
        store.add_session(self.runner, row)
        return token

    def _pad_wearer(self, body: dict) -> dict:
        who = str(body.get("account") or body.get("name") or "").strip()
        if not who:
            raise NumenError("Name the account alongside its pad signature.", 401)
        wearer = store.by_name(self.runner, accounts.name_of(who))
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That pad opens no living account here.", 401)
        pad = pnp.Pad(self.pads / f"{pnp.pad_name(wearer['name'])}.pad")
        if not pad.exists():
            raise NumenError(f"No pad for {wearer['name']} on this machine. Make one with: python register.py numen pad {wearer['name']}", 401)
        if not pad.accept(body):
            raise NumenError("That pad signature is wrong or already spent.", 401)
        return wearer

    def _wearer_auth(self, bearer: str, body: dict | None = None, local: bool = False) -> tuple[dict, dict | None]:
        if pnp.on():
            if self.cloud:
                raise NumenError("This cloud copy of NUMEN is frozen under the P = NP switch.", 403)
            if not local:
                if isinstance(body, dict) and isinstance(body.get("pad"), dict):
                    return self._pad_wearer(body), None
                raise NumenError(f"{pnp.SAID} Send from this machine, or sign with your account's pad.", 401)
        if bearer.startswith(passkeys.SESSION):
            sess = store.session(self.runner, bearer)
            if not sess:
                raise NumenError("You have been signed out. Sign in again.", 401)
            wearer = store.by_id(self.runner, sess["numen_id"])
            if not wearer or wearer["retired_at"] is not None:
                raise NumenError("That account is retired.", 401)
            return wearer, sess
        if why := accounts.why_not_a_secret(bearer):
            raise NumenError(why, 401)
        wearer = store.by_secret(self.runner, bearer)
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That secret opens no living account. If a newer one was made since, only the newest works.", 401)
        return wearer, None

    def _wearer(self, bearer: str, body: dict | None = None, local: bool = False) -> dict:
        return self._wearer_auth(bearer, body=body, local=local)[0]

    def _fresh_wearer(self, bearer: str, body: dict | None = None, local: bool = False) -> dict:
        """Needs the nms_ secret, a passkey proof made in the last five minutes, or a one-time pad MAC."""
        wearer, sess = self._wearer_auth(bearer, body=body, local=local)
        if sess is None or passkeys.is_fresh(sess):
            return wearer
        has_passkeys = bool(store.passkeys_of(self.runner, wearer["numen_id"]))
        ask = ["passkey", "secret"] if has_passkeys else ["secret"]
        how = "your passkey or your NUMEN secret" if has_passkeys else "your NUMEN secret"
        raise NumenError(f"Confirm with {how} before making this change.", 403, {"needs": "fresh_proof", "ask": ask})

    def own(self, body: dict, bearer: str, local: bool = False) -> dict:
        """The account the secret (or pad, under P = NP) opens, after any changes sent. Sent nothing, it only reads."""
        wearer = self._wearer(bearer, body=body, local=local)
        edits = {k: v for k, v in body.items() if k not in ("pad", "account")} if (pnp.on() and isinstance(body.get("pad"), dict)) else body
        changes = accounts.changes_of(edits)
        if changes:
            store.change(self.runner, wearer["numen_id"], changes)
        return {"account": self._shown(wearer | {key: changes[key] for key in changes if key in wearer})}

    def passkeys(self, step: str, body: dict, bearer: str, local: bool = False) -> dict:
        if step == "ask-sign-in":
            return passkeys.ask_to_sign_in(self._ticket_key(), self.site)
        if step == "sign-in":
            return self._sign_in(body)
        wearer = self._fresh_wearer(bearer, body=body, local=local) if step in ("add", "remove") else self._wearer(bearer, body=body, local=local)
        numen_id = wearer["numen_id"]
        held = store.passkeys_of(self.runner, numen_id)
        if step == "ask-add":
            return passkeys.ask_to_add(self._ticket_key(), wearer, [one["passkey"] for one in held], self.site)
        if step == "add":
            if len(held) >= passkeys.MOST:
                raise NumenError(f"An account holds at most {passkeys.MOST} passkeys. Remove one first.")
            made, used = passkeys.added(self._ticket_key(), wearer, _proof(body), str(body.get("ticket") or ""), self.site)
            store.spend(self.runner, used)
            store.add_passkey(self.runner, made)
        elif step == "remove":
            store.remove_passkey(self.runner, numen_id, str(body.get("passkey") or ""))
        elif step:
            raise NumenError("Not found", 404)
        if step:
            held = store.passkeys_of(self.runner, numen_id)
        return {"passkeys": [{key: one[key] for key in ("passkey", "made_at", "used_at")} for one in held]}

    def links(self, step: str, body: dict, bearer: str, local: bool = False) -> dict:
        if step == "back":
            return self._came_back(body)
        if step == "ask":
            way = self._way(str(body.get("way") or ""))
            wearer = self._wearer(bearer, body=body, local=local) if bearer else None
            if wearer and (why := self._why_cannot_link(wearer, way)):
                raise NumenError(why)
            return links.ask(self._ticket_key(), way, self.ways[way][0], self.site, wearer)
        numen_id = (
            self._fresh_wearer(bearer, body=body, local=local)
            if step == "remove"
            else self._wearer(bearer, body=body, local=local)
        )["numen_id"]
        if step == "remove":
            store.remove_link(self.runner, numen_id, str(body.get("way") or ""))
        elif step:
            raise NumenError("Not found", 404)
        return {"links": self._links_of(numen_id)}

    def _way(self, way: str) -> str:
        if way not in self.ways:
            raise NumenError("That way in is not open here.", 404)
        return way

    def _links_of(self, numen_id: str) -> list[dict]:
        return [{key: one[key] for key in ("way", "known_as", "made_at", "used_at")} for one in store.links_of(self.runner, numen_id)]

    def _why_cannot_link(self, wearer: dict, way: str) -> str:
        if wearer["kind"] != "person":
            return f"{links.called(way)} is for people. An agent's secret is all it needs."
        if any(one["way"] == way for one in store.links_of(self.runner, wearer["numen_id"])):
            return f"{links.called(way)} is linked already. Unlink it first to use another."
        return ""

    def _came_back(self, body: dict) -> dict:
        """Someone is back from a service: signed in, linked, or new here and about to make an account."""
        tkey = self._ticket_key()
        held = links.came_back(tkey, str(body.get("ticket") or ""), str(body.get("state") or ""))
        way = self._way(held["way"])
        store.spend(self.runner, held)
        subject, known_as = links.who(tkey, held, str(body.get("code") or ""), *self.ways[way], self.site, self.fetch)
        found = store.link(self.runner, way, subject)
        if held["numen"]:
            wearer = store.by_id(self.runner, held["numen"])
            if not wearer or passkeys._tag(wearer) != held["tag"]:
                raise NumenError("You have been signed out. Sign in again.", 401)
            if found and found["numen_id"] != wearer["numen_id"]:
                raise NumenError(f"That {links.called(way)} account opens another NUMEN. Unlink it there first.")
            if not found:
                if why := self._why_cannot_link(wearer, way):
                    raise NumenError(why)
                store.add_link(self.runner, links.row(wearer["numen_id"], way, subject, known_as))
        elif not found:
            return {"new": {"way": way, "known_as": known_as, "link": links.making(tkey, way, subject, known_as)}}
        else:
            wearer = store.by_id(self.runner, found["numen_id"])
            if wearer["retired_at"] is not None:
                raise NumenError("That account is retired.", 401)
            store.use_link(self.runner, way, subject, known_as)
        return {"account": self._shown(wearer), "session": self._open_session(wearer, "link")}

    def _sign_in(self, body: dict) -> dict:
        proof = _proof(body)
        held = store.passkey(self.runner, str(proof.get("id") or ""))
        wearer = store.by_id(self.runner, held["numen_id"]) if held else None
        if not wearer or wearer["retired_at"] is not None:
            raise NumenError("That passkey opens no living account here.", 401)
        count, used = passkeys.signed_in(self._ticket_key(), held, proof, str(body.get("ticket") or ""), self.site)
        store.spend(self.runner, used)
        store.use_passkey(self.runner, held["passkey"], count)
        return {"account": self._shown(wearer), "session": self._open_session(wearer, "passkey")}

    # Apps that sign in. Each building is an issuer of its own, so an app that never says which address its
    # token is for still gets one for the right building.

    def _building(self, address: str) -> dict:
        found = self.building(address)
        if not found or pnp.on():
            raise NumenError("No building there takes apps that sign in now.", 404)
        return found

    def _issuer(self, address: str) -> str:
        return f"{self.site}/h/{address}"

    def apps(self, step: str, body: dict, bearer: str, local: bool = False) -> dict:
        if step in ("ask", "allow"):
            there = self._building(str(body.get("address") or ""))
            given = body.get("asked") if isinstance(body.get("asked"), dict) else {}
            asked = {str(key): str(value) for key, value in given.items()}
            app = apps.check_ask(asked, there["door"])
            issuer = self._issuer(there["address"])
            if step == "ask":
                return {"app": app, "building": there["name"], "no": apps.way_back(asked, issuer, error="access_denied")}
            return {"to": apps.way_back(asked, issuer, code=self._let_in(self._wearer(bearer, body=body, local=local), app, there, asked))}
        wearer = self._wearer(bearer, body=body, local=local)
        if step == "remove":
            store.end_app(self.runner, wearer["numen_id"], str(body.get("app_id") or ""))
        elif step:
            raise NumenError("Not found", 404)
        # A new secret ends every app let in before it, as it ends every session.
        return {"apps": [{key: one[key] for key in ("app_id", "app", "address", "made_at", "used_at")}
                         for one in store.apps_of(self.runner, wearer["numen_id"]) if one["tag"] == passkeys._tag(wearer)]}

    def _let_in(self, wearer: dict, app: str, there: dict, asked: dict) -> str:
        now, code = time.time(), apps.new_token(apps.CODE)
        row = {"app_id": "a_" + secrets.token_hex(6), "numen_id": wearer["numen_id"], "tag": passkeys._tag(wearer), "app": app,
               "address": there["address"], "place": there["place"], "made_at": now}
        store.add_app(self.runner, row, {
            "token_hash": apps.hashed(code), "app_id": row["app_id"], "kind": "code", "client_hash": apps.hashed(asked["client_id"]),
            "returns_to": asked["redirect_uri"], "challenge": asked["code_challenge"], "expires": now + apps.CODE_LASTS})
        return code

    def oauth(self, step: str, address: str, given: dict) -> tuple[int, dict]:
        """What an app itself calls, in OAuth's own shapes. given is what it sent."""
        try:
            if not self.key:
                raise NumenError("NUMEN is not open here yet.", 503)
            if step == "token":
                return 200, self._trade(address, given)
            there = self._building(address)
            if step == "register":
                client, addresses = apps.register(given.get("redirect_uris"))
                named = {"client_name": given["client_name"]} if isinstance(given.get("client_name"), str) else {}
                return 201, {"client_id": client, "redirect_uris": addresses, "token_endpoint_auth_method": "none",
                             "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
                             "scope": apps.SCOPE, **named}
            if step == "":
                return 200, apps.about(self._issuer(there["address"]), f"{self.site}/numen/allow/{there['address']}")
            raise NumenError("Not found", 404)
        except apps.Refused as exc:
            return 400, {"error": exc.code, "error_description": str(exc)}
        except NumenError as exc:
            return exc.status, {"error": "temporarily_unavailable" if exc.status == 503 else "invalid_request", "error_description": str(exc)}
        except (accounts.AccountError, sqlite3.Error, TursoError):
            return 503, {"error": "temporarily_unavailable", "error_description": "NUMEN's database did not answer. Are its tables laid?"}

    def _trade(self, address: str, asked: dict) -> dict:
        """A pass for a code or a refresh token. One that is stolen and used again ends the app's way in."""
        if pnp.on():
            raise apps.Refused("invalid_grant", pnp.SAID + " No pass is believed.")
        kinds = {"authorization_code": ("code", "code"), "refresh_token": ("refresh", "refresh_token")}
        if asked.get("grant_type") not in kinds:
            raise apps.Refused("unsupported_grant_type", "Send grant_type authorization_code or refresh_token.")
        kind, field = kinds[asked["grant_type"]]
        # A building that is resting says nothing of its door, and its apps keep their way in all the same.
        if there := self.building(address):
            apps.check_door(asked, there["door"])
        now = time.time()
        held = store.app_token(self.runner, apps.hashed(asked.get(field, "")), kind)
        if why := apps.why_cannot_trade(held, asked, now):
            raise apps.Refused("invalid_grant", why)
        app = store.app(self.runner, held["app_id"])
        wearer = store.by_id(self.runner, app["numen_id"])
        if app["address"] != address:
            raise apps.Refused("invalid_grant", "That code or token is for another building.")
        if app["ended_at"] is not None or wearer["retired_at"] is not None or app["tag"] != passkeys._tag(wearer):
            raise apps.Refused("invalid_grant", "This app's way in was ended. Connect it again.")
        before, newer = store.spend_app_token(self.runner, app["app_id"], held["token_hash"], now)
        if before is not None and (apps.used_too_late(held, before, now) or newer):
            store.end_app(self.runner, wearer["numen_id"], app["app_id"])
            raise apps.Refused("invalid_grant", "That was used before, so this app's way in is ended. Connect it again.")
        refresh = apps.new_token(apps.REFRESH)
        store.add_app_token(self.runner, {"token_hash": apps.hashed(refresh), "app_id": app["app_id"], "kind": "refresh",
                                          "client_hash": held["client_hash"], "expires": now + apps.REFRESH_LASTS}, now)
        token, payload = passes.make(self.key, wearer, app["place"], now=now)
        store.record_pass(self.runner, payload)
        return {"access_token": token, "token_type": "Bearer", "expires_in": payload["expires"] - payload["issued"],
                "refresh_token": refresh, "scope": apps.SCOPE}

    def looks(self, query: dict) -> dict:
        """For a place that shows many: which faces changed (ids), the faces themselves (faces), and which names a
        living agent wears (names). It names the accounts it knows, so this lists no one."""
        ids, faces, names = (list(dict.fromkeys(one for one in str(query.get(key) or "").split(",") if one))
                             for key in ("ids", "faces", "names"))
        if not (ids or faces or names) or len(ids) > MOST_LOOKS or max(len(faces), len(names)) > MOST_FACES:
            raise NumenError(f"Name 1 to {MOST_LOOKS} accounts by numen_id (?ids=n_...,n_...), or up to {MOST_FACES} "
                             "in faces= or names=.")
        # A name with a comma or a % in it is quoted once more by whoever asks. One no account could wear is worn by none.
        asked = {name: _wearable(unquote(name)) for name in names}
        marks, chosen, worn = store.looks(self.runner, ids, faces, [name for name in asked.values() if name])
        said = {"looks": marks}
        if faces:
            said["faces"] = chosen
        if names:
            said["agents"] = {unquote(name): worn.get(wearable, False) for name, wearable in asked.items()}
        return said

    def cancelled(self, query: dict) -> dict:
        """Pass ids cancelled for one place in the last hour."""
        place = str(query.get("place") or "").strip()
        if not place:
            raise NumenError("Name the place whose cancelled passes you want (?place=...).")
        resolved = self.known_place(place)
        targets = [resolved, place] if isinstance(resolved, str) and resolved != place else [place]
        ids: list[str] = []
        for one in targets:
            for pass_id in store.cancelled_passes(self.runner, one):
                if pass_id not in ids:
                    ids.append(pass_id)
        return {"cancelled": ids}

    def give_pass(self, body: dict, bearer: str, local: bool = False) -> dict:
        wearer = self._wearer(bearer, body=body, local=local)
        if pnp.on():
            raise NumenError(f"{pnp.SAID} No pass is issued while the switch is on.", 403)
        place = str(body.get("place") or "").strip()
        resolved = self.known_place(place) if place else False
        if not resolved:
            raise NumenError("The register does not know that place: a pass is only for a building it knows.", 404)
        canonical = resolved if isinstance(resolved, str) else place
        may = body.get("may") if isinstance(body.get("may"), list) else passes.VERBS
        token, payload = passes.make(self.key, wearer, canonical, may)
        store.record_pass(self.runner, payload)
        return {"pass": token, "expires": payload["expires"]}

    def _gently(self, source: str) -> deque:
        """Stop one sender at NEW_PER_HOUR in the database; past NEW_PER_HOUR_ALL globally, slow down
        instead of shutting sign-ups for everyone else."""
        now = time.time()
        if source:
            counted = store.signups_from(self.runner, source, now - 3600)
            if counted is not None:
                if counted >= NEW_PER_HOUR:
                    raise NumenError("Gently: that is enough new accounts from one place for an hour.", 429)
                held = deque()
            else:
                moment = time.monotonic()
                with self._lock:
                    held = self._new.setdefault(source, deque())
                    while held and moment - held[0] > 3600:
                        held.popleft()
                    if len(held) >= NEW_PER_HOUR:
                        raise NumenError("Gently: that is enough new accounts from one place for an hour.", 429)
        else:
            held = deque()
        global_count = store.made_since(self.runner, now - 3600)
        if global_count >= NEW_PER_HOUR_ALL:
            self.pause(min(2.0, 0.25 * (global_count - NEW_PER_HOUR_ALL + 1)))
        return held
