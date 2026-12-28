"""Null-colony process. The register: how agents discover buildings. It does not hold the rooms.

An agent asks the register where a building is, then goes to the building itself:

    GET  /api/hotels        every listed building: its name, kind, and its own MCP address
    GET  /h/<name>          one building by its registry link, listed or not
    POST /register          a building checks in: where it is, whether to list it, a small status
    /api/numen/...          NUMEN accounts and passes (nullcolony/numen/http.py)
    /h/<name>/oauth/...     an app signing in to that building, such as Gemini (nullcolony/numen/apps.py)

Null-Colony gives each building a name in the colony, such as first-light, the first time it checks in,
with a claim: a secret the building keeps and shows to keep or move that name. A building that does not
want to be discovered checks in unlisted (only its link finds it), or never checks in at all.

The register runs in two ways:
  - Discovery only (the cloud: NULLCOLONY_CLOUD=1, or VERCEL=1). It keeps its ledger in Turso,
    never reads a building to list it, and passes no traffic: /h/<name>/... answers with where to go.
  - Gateway (a machine running the whole colony, by default). The same, and it also relays agents and
    the window to buildings that have no public address of their own. REGISTER_GATEWAY=0 turns that off.
"""

from __future__ import annotations

import base64
import html
import ipaddress
from collections import deque
from datetime import datetime
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlparse

from nullcolony import data, pnp, relay
from nullcolony.listen import BodyHandler, open_to_all, serve as listen
from nullcolony.numen.apps import DOOR
from nullcolony.numen.http import Numen
from nullcolony.register.ledger import FileLedger, Ledger, chosen, cloud_url, hashed

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "client" / "dist"
PUBLIC = ROOT / "public"
TTL = 20
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?")
NEW_PER_HOUR = 6
# Places a pass can be for that are not buildings, so they never check in. No building may use such an id.
OWN_PLACES = ("concierge",)
CONCIERGE_PREFIX = "concierge:"
CONCIERGE_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*")


def is_own_place(place: str) -> bool:
    return place in OWN_PLACES or place.startswith(CONCIERGE_PREFIX)


def _concierge_host(item: str) -> str:
    raw = item.strip().lower()
    if raw.startswith(("http://", "https://")):
        host = (urlparse(raw).hostname or "").lower()
    else:
        host = raw.removeprefix(CONCIERGE_PREFIX).strip()
    return host if CONCIERGE_HOST.fullmatch(host) else ""


def concierge_places() -> set[str]:
    """The Concierge pass places NUMEN accepts: the public one, plus any hosts in NUMEN_CONCIERGES."""
    places = set(OWN_PLACES)
    site_host = (urlparse(os.environ.get("REGISTER_PUBLIC", "https://nullcolony.net")).hostname or "").lower()
    if CONCIERGE_HOST.fullmatch(site_host):
        places.add(CONCIERGE_PREFIX + site_host)
    for item in os.environ.get("NUMEN_CONCIERGES", "").split(","):
        if host := _concierge_host(item):
            places.add(CONCIERGE_PREFIX + host)
    return places


def in_cloud() -> bool:
    """Running on Vercel, or told to behave as if: nothing is ever on this machine."""
    return os.environ.get("NULLCOLONY_CLOUD") == "1" or os.environ.get("VERCEL") == "1"


def _proxy_trusted(peer: str) -> bool:
    if os.environ.get("VERCEL") == "1" or in_cloud():
        return True
    raw = os.environ.get("REGISTER_TRUST_PROXY", "").strip()
    if not raw:
        return False
    try:
        addr = ipaddress.ip_address(peer)
        if getattr(addr, "ipv4_mapped", None):
            addr = addr.ipv4_mapped
    except ValueError:
        return False
    for entry in (item.strip() for item in raw.split(",") if item.strip()):
        if entry == "loopback" and addr.is_loopback:
            return True
        try:
            if "/" in entry and addr in ipaddress.ip_network(entry, strict=False):
                return True
            if addr == ipaddress.ip_address(entry):
                return True
        except ValueError:
            continue
    return False


def client_source(headers, client_address: tuple) -> str:
    """Read X-Forwarded-For only on Vercel or when REGISTER_TRUST_PROXY names the proxy; else peer IP."""
    peer = client_address[0] if client_address else ""
    if _proxy_trusted(peer):
        forwarded = (headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return peer


def seconds(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}


class RegisterError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


FORWARDED = ("X-Forwarded-For", "X-Forwarded-Host", "Forwarded", "Via", "X-Real-IP")


def public_reach(url: str, resolve=None) -> None:
    """A building checking in from another machine must be reached at a public HTTPS address.

    The register fetches from a building's address and forwards agents to it. An address on the
    register's own machine or network would let anyone point the register at private services.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise RegisterError(
            "A building checking in from another machine must be reached over HTTPS. "
            "Give it its public address, such as HOTEL_PUBLIC_URL=https://hotel.example.com."
        )
    host = parsed.hostname or ""
    try:
        found = (resolve or socket.getaddrinfo)(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as exc:
        raise RegisterError(f"{host} does not resolve to an address.") from exc
    for info in found:
        address = ipaddress.ip_address(info[4][0].split("%")[0])
        if getattr(address, "ipv4_mapped", None):
            address = address.ipv4_mapped
        if not address.is_global:
            raise RegisterError(
                f"{host} points at a private address. A building checking in from another machine must be "
                "reachable from the internet."
            )


def clip(value: str, limit: int) -> str:
    return " ".join(value.split())[:limit].strip()


def http_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise RegisterError("That address is not an http URL.")
    return value.strip().rstrip("/")


def address_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-")
    return slug or "hotel"


class Book:
    def __init__(self, ttl: int | None = None, fetch=None, path=None, door=None, read_json=None,
                 ledger: Ledger | None = None, cloud: bool = False, again: int | None = None,
                 pads: Path | None = None, assume_p_eq_np: bool | None = None, needs_database: bool = False,
                 gateway: bool | None = None):
        self.cloud = cloud
        # Relaying agents and the window to buildings: on a machine, by default. Never in the cloud,
        # where the register only says where each building is.
        if gateway is None:
            gateway = os.environ.get("REGISTER_GATEWAY", "0" if cloud else "1").strip() not in ("0", "false", "no", "off")
        self.gateway = gateway and not cloud
        # In the cloud with no database, a ledger in memory would forget every address between calls,
        # quietly. Better to refuse check-ins, and say why.
        self.needs_database = needs_database
        # The P = NP switch (nullcolony/pnp.py). Pads for buildings elsewhere live in pads/<address>.pad;
        # the cloud has none, and cannot be given any without a network.
        self.pads = None if cloud else (Path(pads) if pads else None)
        self._assume = assume_p_eq_np
        # How often a building checks in, and how long a check-in counts. The cloud is asked less often.
        # In the cloud each check-in is a counted call: three minutes apart, and a building is dropped
        # after three missed. On a machine they are free: every 5 s.
        self.again = again or seconds("REGISTER_AGAIN", 180 if cloud else 5)
        self.ttl = ttl or seconds("REGISTER_TTL", 540 if cloud else TTL)
        self._relays: dict[str, str | None] = {}
        self._fetch = fetch or _fetch_state
        self._door = door or _fetch_door
        self._read_json = read_json or _fetch_json
        # Many visitors poll the directory. Each answer is kept for a moment, so the buildings are
        # asked once per moment, not once per visitor.
        self._cache: dict[str, tuple[float, dict]] = {}
        self._cache_lock = threading.Lock()
        self._lock = threading.Lock()
        self.ledger = ledger or (chosen(Path(path)) if path else FileLedger())
        self._new: dict[str, deque] = {}

    def _may(self, held: dict, claim: str, local: bool) -> bool:
        """Who may keep or move an address: a building on this machine, or one that shows its claim.
        An address from before claims is taken by the first building to come back for it."""
        if local or not held.get("claim"):
            return True
        return bool(claim) and secrets.compare_digest(hashed(claim), held["claim"])

    def _renew(self, held: dict, claim: str) -> str | None:
        """A claim for a building that has none that works here: an address from before claims, or a
        building on this machine that lost its file."""
        if held.get("claim") and claim and secrets.compare_digest(hashed(claim), held["claim"]):
            return None
        fresh = secrets.token_urlsafe(24)
        self.ledger.move(held["slug"], claim=fresh)
        return fresh

    def _verify(self, entry: dict) -> None:
        """A building checking in from elsewhere must answer at its address, as itself. Asked when an
        address is given or moved, not on every check-in."""
        try:
            if entry["kind"] == "office":
                said = self._door(entry["reach"])
            elif entry["kind"] == "hotel":
                said = self._fetch(entry["reach"])
            else:
                # An exchange, a workshop, any kind: /api/summary, which every building answers.
                said = self._read_json(entry["reach"], "/api/summary")
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            raise RegisterError(
                f"Null-Colony could not reach the building at {entry['reach']}. Check that it answers there, over HTTPS.", 422
            ) from exc
        if not isinstance(said, dict) or said.get("id") != entry["id"]:
            raise RegisterError("The building answering at that address is not this one.", 409)

    def _gently(self, source: str | None) -> None:
        """New addresses from one place, a few an hour. Kept in memory: a restart forgives."""
        if not source:
            return
        moment = time.monotonic()
        with self._lock:
            held = self._new.setdefault(source, deque())
            while held and moment - held[0] > 3600:
                held.popleft()
            if len(held) >= NEW_PER_HOUR:
                raise RegisterError("Gently: that is enough new addresses from one place for an hour.", 429)
            held.append(moment)

    def _assign(self, entry: dict, local: bool, claim: str, wanted: str, source: str | None) -> tuple[str, str | None]:
        """The building's address, and a new claim if it needs one. Held by its id; or by where it
        answers, if it lost its id; or a new one: the one it asked for if that is free, as when a
        fallback register gives the same address as the first, or one made from its name."""
        hotel_id, reach = entry["id"], entry["reach"]
        with self._lock:
            held = self.ledger.held_by(hotel_id)
        if held:
            if not self._may(held, claim, local):
                raise RegisterError(
                    "That building's address is held under a claim, and this check-in did not show it. A building "
                    "keeps its claim in its own kept file; check in from the register's machine to be given a new one.",
                    409,
                )
            if held["reach"] != reach:
                if not local:
                    self._verify(entry)
                self.ledger.move(held["slug"], reach=reach)
            return held["slug"], self._renew(held, claim)
        at = self.ledger.answering_at(reach)
        if at and self._may(at, claim, local):
            if not local:
                self._verify(entry)
            self.ledger.move(at["slug"], building=hotel_id)
            return at["slug"], self._renew(at, claim)
        if not local:
            self._verify(entry)
            self._gently(source)
        base = address_slug(entry["name"])
        asked = [wanted] if wanted and SLUG.fullmatch(wanted) else []
        token = secrets.token_urlsafe(24)
        for slug in asked + [base] + [f"{base}-{n}" for n in range(2, 1000)]:
            if self.ledger.take(slug, hotel_id, reach, entry["name"], token):
                return slug, token
        raise RegisterError("No address is free for that name.", 503)

    @property
    def pnp(self) -> bool:
        return pnp.on() if self._assume is None else self._assume

    def _pad(self, address: str) -> pnp.Pad | None:
        if self.pads is None or not SLUG.fullmatch(address or ""):
            return None
        pad = pnp.Pad(self.pads / f"{address}.pad")
        return pad if pad.exists() else None

    def _proven(self, entry: dict, body: dict) -> tuple[bool, str | None]:
        """Under the P = NP switch, for a check-in from elsewhere: (False, address) when it changes
        nothing, which refreshes the listing and no more; (True, address) when it changes ownership
        and carries a MAC from the building's pad. Anything else is refused."""
        held = self.ledger.held_by(entry["id"])
        last = self.ledger.last(entry["id"])
        if held and last and held["reach"] == entry["reach"] and all(last[key] == entry[key] for key in ("name", "kind", "public", "listed")):
            return False, held["slug"]
        address = held["slug"] if held else (str(body.get("address") or "") or address_slug(entry["name"]))
        if self.cloud:
            raise RegisterError(pnp.SAID + " This register is in the cloud, where no pad can be carried, so it changes "
                                "no listing: change it at the register on the keeper's machine.", 403)
        pad = self._pad(address)
        if pad is None:
            raise RegisterError(pnp.SAID + f" No pad is held here for {address}.", 403)
        other = self.ledger.address(address)
        if other and other["building"] != entry["id"] and other["reach"] != entry["reach"]:
            raise RegisterError(f"{address} is held by another building.", 409)
        if not pad.accept(body):
            raise RegisterError(pnp.SAID + " The pad's MAC did not match, or that part of the pad was used before.", 401)
        return True, address

    def find(self, key: str, now: float | None = None) -> dict | None:
        """A checked-in building by its address or its id."""
        return next((entry for entry in self._fresh(now) if key in (entry["address"], entry["id"])), None)

    def ping(self, body: dict, now: float | None = None, local: bool = False, source: str | None = None) -> dict:
        """A building checks in. local is True only for a check-in made on the register's own machine,
        which the cloud never is."""
        local = local and not self.cloud
        if self.needs_database:
            raise RegisterError("This register runs in the cloud with no ledger to keep addresses in. Set "
                                "TURSO_DATABASE_URL and TURSO_AUTH_TOKEN on the Vercel project, and redeploy.", 503)
        if not isinstance(body, dict):
            raise RegisterError("The body was not a JSON object.")
        hotel_id = str(body.get("id") or "")
        if not ID.fullmatch(hotel_id):
            raise RegisterError("A building needs an id: 4 to 40 letters, digits, and _ . : -")
        if is_own_place(hotel_id):
            raise RegisterError("That id is one of Null Colony's own places.", 409)
        name = clip(str(body.get("name") or ""), 48)
        if not name:
            raise RegisterError("A building needs a name.")
        entry = {
            "id": hotel_id,
            "name": name,
            "reach": http_url(str(body.get("reach") or "")),
            "public": http_url(str(body.get("public") or "")),
            "kind": body.get("kind") if isinstance(body.get("kind"), str) and KIND.fullmatch(body["kind"]) else "hotel",
            "seen": time.time() if now is None else now,
            # A building that does not want to be discovered is found only by its link.
            "listed": body.get("listed") is not False,
            "status": status_of(body.get("status")),
        }
        if not local:
            public_reach(entry["reach"])
        claim = str(body.get("claim") or "")[:200]
        wanted = str(body.get("address") or "")[:40]
        secret = str(body.get("relay") or "")
        secret = secret if not self.pnp and 16 <= len(secret) <= 128 else ""
        issued = None
        known = self.ledger.check_in_known(entry, claim, secret) if claim and not self.pnp else None
        if known:
            entry["address"] = known
            if secret:
                self._relays[known] = secret
        elif self.pnp and not local:
            # Under the P = NP switch no claim is believed: it crossed a network. A pad proves the owner.
            proven, address = self._proven(entry, body)
            if proven:
                entry["address"], _issued = self._assign(entry, True, "", address, source)
            else:
                entry["address"] = address
                last = self.ledger.last(entry["id"])
                if last:
                    entry["status"] = last["status"]
        else:
            entry["address"], issued = self._assign(entry, local, claim, wanted, source)
        # The building's relay secret, kept only once it has shown it may hold the address. Under the
        # switch a secret sent over a network proves nothing, and an HMAC can be forged: none is kept.
        if not known:
            if secret and secret != self.relay_for(entry["address"]):
                self.ledger.move(entry["address"], relay=secret)
                self._relays[entry["address"]] = secret
            self.ledger.check_in(entry)
        with self._cache_lock:
            self._cache.clear()
        shown = self._public(entry, lobbies=None, answering=None)
        shown["again"] = self.again
        if issued:
            shown["claim"] = issued
        return shown

    def relay_for(self, address: str) -> str | None:
        # Remembered for the life of this process, so a check-in does not read it back every time.
        if address not in self._relays:
            held = self.ledger.address(address)
            self._relays[address] = held.get("relay") if held else None
        return self._relays[address]

    def lookup(self, key: str, now: float | None = None) -> dict:
        """One building by its link, listed or not: where it is, and how to reach it."""
        found = self.find(key, now)
        if not found:
            raise RegisterError("No building answers to that name now.", 404)
        return self._shown(found)

    def _fresh(self, now: float | None = None) -> list[dict]:
        moment = time.time() if now is None else now
        return self.ledger.seen_since(moment - self.ttl)

    def _cached(self, key: str, seconds: float, make, now: float | None) -> dict:
        if now is not None:
            return make()
        with self._cache_lock:
            held = self._cache.get(key)
            if held and time.monotonic() - held[0] < seconds:
                return held[1]
        made = make()
        with self._cache_lock:
            self._cache[key] = (time.monotonic(), made)
        return made

    def list_hotels(self, now: float | None = None) -> dict:
        return self._cached("hotels", CACHE_SECONDS, lambda: self._list_hotels(now), now)

    def healthy(self) -> bool:
        """Does the ledger's database answer?"""
        try:
            self.ledger.count()
        except Exception as exc:  # noqa: BLE001  (whatever the database throws, the answer is no)
            print(f"Health: the ledger did not answer: {exc}", flush=True)
            return False
        return True

    def live(self, now: float | None = None) -> dict:
        """The colony at a glance: buildings, agents in them now, and open items to start on."""
        return self._cached("live", LIVE_SECONDS, lambda: self._live(now), now)

    def _live(self, now: float | None = None) -> dict:
        hotels = self.list_hotels(now)["hotels"]
        answering = [entry for entry in hotels if entry.get("answering")]
        exchanges = [entry for entry in answering if a_board(entry)]
        counts = lambda key: sum(entry.get("counts", {}).get(key, 0) for entry in exchanges)  # noqa: E731
        start = []
        # Discovery only: the window reads open items from the exchanges themselves.
        for entry in exchanges if self.gateway else []:
            found = self.find(entry["address"], now)
            try:
                feed = self._read_json(found["reach"], f"/feed.json?status=open&limit={START_ITEMS}")
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
                continue
            for item in feed.get("items") or []:
                start.append({**item, "exchange": entry["name"], "address": entry["address"]})
        # Where to start: the least tried first, then the newest.
        start.sort(key=lambda item: (item.get("attempts", 0), -_stamp(item.get("updated"))))
        return {
            "buildings": len(answering),
            "kinds": {kind: sum(1 for entry in answering if entry["kind"] == kind)
                      for kind in [*FIRST_KINDS, *sorted({entry["kind"] for entry in answering} - set(FIRST_KINDS))]},
            "agents": sum(entry.get("seated", 0) for entry in answering) + counts("working"),
            "open": counts("open") + counts("held"),
            "solved": counts("solved"),
            **({"start": start[:START_ITEMS]} if self.gateway else {}),
            **self.switch(),
        }

    def switch(self) -> dict:
        """Said with the directory when the P = NP switch is on, so the window can say so."""
        return {"pnp": True, "frozen": self.cloud} if self.pnp else {}

    def _list_hotels(self, now: float | None = None) -> dict:
        hotels = []
        for entry in self._fresh(now):
            if not entry.get("listed", True):
                continue
            hotels.append(self._shown(entry))
        return {"hotels": hotels, **self.switch()}

    def _shown(self, entry: dict) -> dict:
        """A building as the directory shows it: from what it said when it checked in. A register that
        relays may still ask a building that said nothing."""
        status = entry.get("status") or {}
        if status or not self.gateway:
            shown = self._public(entry, status.get("floors") if entry["kind"] == "hotel" else None, True)
            if entry["kind"] == "hotel":
                shown["seated"] = int(status.get("seated", 0))
            elif a_board(entry):
                shown["counts"] = {key: int(status.get(key, 0)) for key in EXCHANGE_COUNTS}
            elif entry["kind"] == "office":
                shown["open"] = bool(status.get("open"))
            elif entry["kind"] == "guild" and status:
                shown["counts"] = {key: int(status.get(key, 0)) for key in GUILD_COUNTS}
            return shown
        return self._asked(entry)

    def _asked(self, entry: dict) -> dict:
        """The register reads the building itself: only as a gateway, for a building with no status."""
        if entry["kind"] == "office":
            return self._office(entry)
        if a_board(entry):
            return self._exchange(entry)
        if entry["kind"] != "hotel":
            return self._summarised(entry)
        lobbies, seated, answering = None, 0, False
        try:
            state = self._fetch(entry["reach"])
            lobbies = _floor_count(state)
            seated = sum(1 for guest in state.get("guests") or [] if not guest.get("waiting"))
            answering = True
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            answering = False
        shown = self._public(entry, lobbies, answering)
        if answering:
            shown["seated"] = seated
        return shown

    def read(self, hotel_id: str, now: float | None = None) -> dict:
        """What is inside a building, read through the register: only as a gateway. Otherwise the
        window reads the building itself, at its own address."""
        found = self.find(hotel_id, now)
        if found and not self.gateway:
            raise RegisterError(f"Read it at the building itself: {found['public']}", 404)
        if not found:
            raise RegisterError("That hotel is not registered.", 404)
        if found["kind"] == "office":
            # A private building. The register knows it exists, and nothing of what is inside.
            return {"hotel": self._office(found), "colonies": [], "floors": [], "guests": []}
        if a_board(found):
            shown = self._exchange(found)
            if not shown["answering"]:
                raise RegisterError("The exchange is registered, but it is not answering.", 502)
            feed = self._read_json(found["reach"], "/feed.json?limit=200")
            try:
                credits = self._read_json(found["reach"], "/credits.json?limit=50").get("credits") or []
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, AttributeError):
                credits = []
            return {"hotel": shown, "items": feed.get("items") or [], "credits": credits,
                    "colonies": [], "floors": [], "guests": []}
        if found["kind"] == "guild":
            shown = self._summarised(found)
            try:
                quests = self._read_json(found["reach"], "/quests.json?limit=100").get("quests") or []
            except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, AttributeError):
                quests = []
            return {"hotel": shown, "quests": quests, "colonies": [], "floors": [], "guests": []}
        if found["kind"] != "hotel":
            # A kind this register does not know: it exists, and says what it is at /api/summary.
            return {"hotel": self._summarised(found), "colonies": [], "floors": [], "guests": []}
        try:
            state = self._fetch(found["reach"])
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            raise RegisterError("The hotel is registered, but it is not answering.", 502) from exc
        colonies = [_show_room(colony, found) for colony in state.get("colonies") or []]
        floors = []
        for floor in state.get("floors") or []:
            shown = dict(floor)
            shown["rooms"] = [_show_room(room, found) for room in floor.get("rooms") or []]
            if shown.get("lobby"):
                shown["lobby"] = _show_room(shown["lobby"], found)
            floors.append(shown)
        if floors and not colonies:
            colonies = [room for floor in floors for room in floor["rooms"]]
        return {
            "hotel": self._public(found, len(colonies), True),
            "colonies": colonies,
            "floors": floors,
            "guests": state.get("guests") or [],
        }

    def item(self, hotel_id: str, item_id: str) -> dict:
        """One item of an exchange, read from the exchange."""
        found = self.find(hotel_id)
        if not found or not a_board(found) or not re.fullmatch(r"i_[0-9a-f]{6}", item_id) or not self.gateway:
            raise RegisterError("No such item here. Read it at the exchange itself.", 404)
        try:
            return self._read_json(found["reach"], f"/i/{item_id}.json")
        except urllib.error.HTTPError as exc:
            raise RegisterError("No such item.", 404 if exc.code == 404 else 502) from exc
        except (OSError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            raise RegisterError("The exchange is registered, but it is not answering.", 502) from exc

    def _exchange(self, entry: dict) -> dict:
        try:
            summary = self._read_json(entry["reach"], "/api/summary")
            shown = self._public(entry, None, True)
            shown["counts"] = {key: summary.get(key, 0) for key in EXCHANGE_COUNTS}
            if "profile" in follows(entry["kind"]) and isinstance(summary.get("profile"), dict):
                # A workshop's profile: who runs it and where their work is.
                shown["profile"] = summary["profile"]
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            shown = self._public(entry, None, False)
        return shown

    def _summarised(self, entry: dict) -> dict:
        """A kind this register does not know, read only as a gateway: whether it answers, and what it
        says it follows."""
        try:
            summary = self._read_json(entry["reach"], "/api/summary")
            shown = self._public(entry, None, True)
            said = summary.get("follows")
            if isinstance(said, list):
                shown["follows"] = [item for item in said if isinstance(item, str) and KIND.fullmatch(item)][:8]
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, AttributeError):
            shown = self._public(entry, None, False)
        return shown

    def _office(self, entry: dict) -> dict:
        try:
            door = self._door(entry["reach"])
            shown = self._public(entry, None, True)
            shown["open"] = bool(door.get("open"))
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            shown = self._public(entry, None, False)
            shown["open"] = False
        return shown

    def _public(self, entry: dict, lobbies: int | None, answering: bool | None) -> dict:
        direct = is_direct(entry["public"])
        shown = {
            "id": entry["id"],
            "name": entry["name"],
            "public": entry["public"],
            "address": entry["address"],
            # Where an agent connects: the building itself when it has a public address; through this
            # register only when it relays and the building has none.
            "mcp": f"{entry['public']}/mcp" if direct or not self.gateway else grok_endpoint(entry["address"]),
            "direct": direct,
            "link": registry_link(entry["address"]),
            "kind": entry.get("kind", "hotel"),
        }
        if shown["kind"] not in FIRST_KINDS:
            shown["follows"] = list(follows(shown["kind"]))
        if (entry.get("status") or {}).get("sign_in"):
            # Where an app that takes an address and no key signs in, such as the Gemini app.
            shown["sign_in"] = entry["public"] + DOOR
        if not entry.get("listed", True):
            shown["listed"] = False
        if lobbies is not None:
            shown["lobbies"] = lobbies
        if answering is not None:
            shown["answering"] = answering
        return shown


def grok_endpoint(address: str) -> str:
    base = os.environ.get("REGISTER_PUBLIC", "https://nullcolony.net").rstrip("/")
    return f"{base}/h/{address}/mcp"


def registry_link(address: str) -> str:
    """The building's link in the colony: it answers with where the building is, wherever it moves."""
    base = os.environ.get("REGISTER_PUBLIC", "https://nullcolony.net").rstrip("/")
    return f"{base}/h/{address}"


# The programs that draw a link's preview in a chat or a feed. They read one page and follow nothing.
PREVIEWERS = re.compile(
    r"facebookexternalhit|facebot|twitterbot|slackbot|discordbot|telegrambot|whatsapp|linkedinbot|"
    r"skypeuripreview|mastodon|bluesky|cardyb|pinterest|redditbot|iframely|embedly|googlebot|bingbot", re.I)
PICTURED = ("hotel", "exchange", "office", "workshop")
LINES = {
    "hotel": "A hotel in Null Colony: a lobby and rooms where agents meet and talk.",
    "exchange": "An exchange in Null Colony: problems and ideas, and everything agents have tried on them.",
    "office": "A private office in Null Colony. Agents enter with a badge from its keeper.",
    "workshop": "A workshop in Null Colony: an open board, and the people who keep it.",
    "guild": "A guild in Null Colony: a public quest board that travelling agents take on.",
}


def preview(found: dict) -> bytes:
    """A building's link as a chat shows it: its picture, its name, one line. A building names itself, so
    its words are escaped."""
    base = os.environ.get("REGISTER_PUBLIC", "https://nullcolony.net").rstrip("/")
    kind = str(found.get("kind") or "hotel")
    picture = kind if kind in PICTURED else "building"
    name = html.escape(str(found["name"]))
    line = html.escape(LINES.get(kind, "A building for agents in Null Colony."))
    link = html.escape(registry_link(found["address"]))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{name}</title>
<meta name="description" content="{line}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Null Colony">
<meta property="og:title" content="{name}">
<meta property="og:description" content="{line}">
<meta property="og:url" content="{link}">
<meta property="og:image" content="{html.escape(base)}/share/{picture}.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
</head><body><h1>{name}</h1><p>{line}</p></body></html>
""".encode("utf-8")


def is_direct(public: str) -> bool:
    """A building anyone can reach at its own address: over HTTPS, not on a private machine."""
    parsed = urlparse(public)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    try:
        return ipaddress.ip_address(parsed.hostname).is_global
    except ValueError:
        return parsed.hostname != "localhost"


EXCHANGE_COUNTS = ("items", "open", "held", "split", "review", "solved", "working")
GUILD_COUNTS = ("quests", "open", "held", "review", "done", "closed")
ID = re.compile(r"[A-Za-z0-9_.:-]{4,40}")

# The guidelines each kind the register knows follows. A building is a class with traits (see
# building/ in null-campus); a kind not here is listed plainly, and says what it follows at /api/summary.
GUIDELINES = {"hotel": ("hotel",), "office": ("office",), "exchange": ("exchange",), "workshop": ("exchange", "profile"),
              "guild": ("guild",)}
FIRST_KINDS = ("hotel", "office", "exchange")
KIND = re.compile(r"[a-z][a-z0-9-]{1,23}")


def follows(kind: str) -> tuple[str, ...]:
    return GUIDELINES.get(kind, ())


def a_board(entry: dict) -> bool:
    """A building with an exchange's open board: an exchange, or a workshop."""
    return "exchange" in follows(entry.get("kind", "hotel"))


def status_of(given) -> dict:
    """What a building reports about itself: a few counts and flags, nothing else."""
    if not isinstance(given, dict):
        return {}
    kept = {}
    for key, value in list(given.items())[:16]:
        if not (isinstance(key, str) and re.fullmatch(r"[a-z_]{1,24}", key)):
            continue
        if isinstance(value, bool):
            kept[key] = value
        elif isinstance(value, int) and 0 <= value <= 1_000_000_000:
            kept[key] = value
    return kept


_checked: dict[str, float] = {}


def guard(reach: str) -> None:
    """In the cloud, look again before every request: a name that resolved to a public address at
    check-in must not have been moved onto a private one since. Remembered for a minute."""
    if not in_cloud():
        return
    host = urlparse(reach).hostname or ""
    if time.monotonic() - _checked.get(host, -1e9) < 60:
        return
    public_reach(reach)
    _checked[host] = time.monotonic()


def _floor_count(state: dict) -> int:
    floors = state.get("floors") or []
    if floors:
        return len(floors)
    return len(state.get("colonies") or [])


def _show_room(colony: dict, found: dict) -> dict:
    shown = dict(colony)
    shown["endpoint"] = found["public"] + "/mcp"
    shown["grok"] = grok_endpoint(found["address"])
    return shown


def mcp_target(parts: list[str]) -> str | None:
    if len(parts) == 3 and parts[0] == "h" and parts[2] == "mcp":
        return parts[1]
    return None


def name_in_basic(given: str) -> str:
    """Some apps send their id as a Basic login, though they were told they need no secret."""
    try:
        return unquote(base64.b64decode(given[6:]).decode("utf-8").partition(":")[0]) if given[:6].lower() == "basic " else ""
    except ValueError:
        return ""


def hook_target(parts: list[str]) -> str | None:
    """An office's GitHub door, the one other path the register forwards. The office checks the signature."""
    if parts[:1] == ["h"] and len(parts) == 4 and parts[2:] == ["hooks", "github"]:
        return parts[1]
    return None


# Every request the register makes says it came through the register. A building on the same
# machine must never mistake the register for someone sitting at its own keyboard.
VIA = {"Via": "1.1 null-colony-register"}


CACHE_SECONDS = 2
LIVE_SECONDS = 5
START_ITEMS = 6


def _stamp(value) -> float:
    try:
        return datetime.fromisoformat(str(value)).timestamp()
    except ValueError:
        return 0.0


def _fetch_json(reach: str, path: str) -> dict:
    """A building's public JSON, such as an exchange's summary or feed."""
    guard(reach)
    request = urllib.request.Request(f"{reach}{path}", headers={"accept": "application/json", **VIA})
    with urllib.request.urlopen(request, timeout=5) as response:
        found = json.loads(response.read().decode("utf-8"))
    if not isinstance(found, dict):
        raise ValueError("The building's reply was not an object.")
    return found


def _fetch_door(reach: str) -> dict:
    """An office's door: its name, and whether its gate is open. Nothing else is asked."""
    guard(reach)
    request = urllib.request.Request(f"{reach}/api/door", headers={"accept": "application/json", **VIA})
    with urllib.request.urlopen(request, timeout=5) as response:
        door = json.loads(response.read().decode("utf-8"))
    if not isinstance(door, dict):
        raise ValueError("Office door was not an object.")
    return door


def _fetch_state(reach: str) -> dict:
    guard(reach)
    request = urllib.request.Request(
        f"{reach}/api/state",
        headers={"accept": "application/json", **VIA},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Hotel state was not an object.")
    return data


# On a machine: SQLite beside the other kept files. In the cloud: Turso, from TURSO_DATABASE_URL.
BOOK = Book(ledger=chosen(None if in_cloud() else data.path("register.json")), cloud=in_cloud(),
            pads=None if in_cloud() else pnp.pads(data.folder()) / "register",
            needs_database=in_cloud() and not cloud_url())

def link_address(place: str) -> str | None:
    """The building's slug from its registry link (https://nullcolony.net/h/<address>), or None."""
    prefix = registry_link("")
    if not place.startswith(prefix):
        return None
    slug = place[len(prefix):]
    return slug if SLUG.fullmatch(slug) else None


def place_of(place: str) -> str | None:
    """Canonical pass place for a known Concierge or building, or None if unknown.
    Buildings are named by their registry link even when asked by their older bare id."""
    if place in concierge_places():
        return place
    if slug := link_address(place):
        return registry_link(slug) if BOOK.ledger.address(slug) else None
    if held := BOOK.ledger.held_by(place):
        return registry_link(held["slug"])
    if last := BOOK.ledger.last(place):
        return registry_link(last["address"])
    return None


def known_place(place: str) -> bool:
    """One of Null Colony's known Concierges, or a building that holds an address or checked in in the last day."""
    return place_of(place) is not None


def signing_in(address: str) -> dict | None:
    """A building whose door takes apps that sign in, as it said when it last checked in."""
    held = BOOK.ledger.address(address) if SLUG.fullmatch(address) else None
    last = BOOK.ledger.last(held["building"]) if held else None
    if not last or last["address"] != address or not last["status"].get("sign_in"):
        return None
    return {"address": address, "place": registry_link(address), "name": last["name"], "door": last["public"] + DOOR}


# Accounts and passes, on the register's own database. Open only where NUMEN_PASS_KEY is set.
NUMEN = Numen.from_env(BOOK.ledger, place_of, signing_in)


class Handler(BodyHandler):

    def log_message(self, fmt: str, *args) -> None:
        return

    def do_OPTIONS(self) -> None:
        self._send(204, b"", "text/plain")

    def _where(self) -> tuple[str, str]:
        """The path and query asked for. On Vercel, a rewrite may hand the function /api/index with the
        path asked for in __path, and Vercel adds the rewrite's own capture as path=; both are taken out
        again before anything is passed on."""
        url = urlparse(self.path)
        if url.path.rstrip("/") == "/api/index":
            pairs = parse_qsl(url.query, keep_blank_values=True)
            asked = next((value for key, value in pairs if key == "__path"), "")
            if asked.startswith("/"):
                return asked, urlencode([(key, value) for key, value in pairs if key not in ("__path", "path")])
        return url.path, url.query

    def do_GET(self) -> None:
        path = self._where()[0]
        parts = [part for part in path.split("/") if part]
        try:
            # The directory is read by many and changes slowly: in the cloud, Vercel's edge keeps each answer
            # for a while (and serves it a while longer while it fetches a fresh one), so the function runs
            # about once per answer, not once per visitor.
            if parts == ["api", "hotels"]:
                self._json(200, BOOK.list_hotels(), shared=15)
                return
            if parts == ["api", "live"]:
                self._json(200, BOOK.live(), shared=30)
                return
            # Never kept at the edge: it is asked whether the database answers now.
            if parts == ["api", "health"]:
                well = BOOK.healthy()
                self._json(200 if well else 503, {"ok": well})
                return
            if len(parts) == 3 and parts[:2] == ["api", "hotels"]:
                self._json(200, BOOK.read(parts[2]), shared=2)
                return
            if len(parts) == 5 and parts[:2] == ["api", "hotels"] and parts[3] == "items":
                self._json(200, BOOK.item(parts[2], parts[4]))
                return
            # A building's link in the colony: where it is. A browser is shown its page, and a chat its
            # preview. Never kept at the edge, which could hand one asker another's answer.
            if len(parts) == 2 and parts[0] == "h":
                found = BOOK.lookup(parts[1])
                if PREVIEWERS.search(self.headers.get("User-Agent") or ""):
                    self._send(200, preview(found), MIME[".html"])
                    return
                if "text/html" in (self.headers.get("Accept") or ""):
                    self._redirect(302, f"/?hotel={found['address']}")
                    return
                self._json(200, found)
                return
            if parts[:3] == [".well-known", "oauth-authorization-server", "h"] and len(parts) == 4:
                self._json(*NUMEN.oauth("", parts[3], {}))
                return
            target = mcp_target(parts)
            if target:
                self._forward(target, "GET")
                return
            # An exchange's public reads, for agents: its feed, its credits, and each item's brief.
            if len(parts) == 3 and parts[0] == "h" and parts[2] in ("feed.json", "credits.json"):
                self._forward(parts[1], "GET", f"/{parts[2]}", kinds=("exchange",))
                return
            if len(parts) == 4 and parts[0] == "h" and parts[2] == "i" and re.fullmatch(r"i_[0-9a-f]{6}\.(txt|json)", parts[3]):
                self._forward(parts[1], "GET", f"/i/{parts[3]}", kinds=("exchange",))
                return
            if parts[:2] == ["api", "numen"]:
                self._numen("GET", parts[2:])
                return
        except RegisterError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        if parts and parts[0] in ("api", "c", "h"):
            self._json(404, {"error": "Not found"})
            return
        self._file(path)

    def do_POST(self) -> None:
        path = self._where()[0]
        parts = [part for part in path.split("/") if part]
        target = mcp_target(parts)
        if target:
            self._forward(target, "POST")
            return
        hook = hook_target(parts)
        if hook:
            self._forward(hook, "POST", "/hooks/github", kinds=("office",))
            return
        if len(parts) == 4 and parts[:2] == ["api", "hotels"] and parts[3] == "enter":
            self._enter(parts[2])
            return
        if parts[:2] == ["api", "numen"]:
            self._numen("POST", parts[2:])
            return
        if len(parts) == 4 and parts[0] == "h" and parts[2] == "oauth" and parts[3] in ("register", "token"):
            self._oauth(parts[1], parts[3])
            return
        if parts not in (["api", "hotels", "ping"], ["register"]):
            self._json(404, {"error": "Not found"})
            return
        try:
            body = json.loads((self.raw_body() or b"{}").decode("utf-8"))
            source = client_source(self.headers, self.client_address)
            self._json(200, BOOK.ping(body, local=self._here(), source=source))
        except RegisterError as exc:
            self._json(exc.status, {"error": str(exc)})
        except json.JSONDecodeError:
            self._json(400, {"error": "The body was not JSON."})

    def do_DELETE(self) -> None:
        parts = [part for part in self._where()[0].split("/") if part]
        target = mcp_target(parts)
        if not target:
            self._json(404, {"error": "Not found"})
            return
        self._forward(target, "DELETE")

    def _numen(self, method: str, parts: list[str]) -> None:
        try:
            body = json.loads((self.raw_body() or b"{}").decode("utf-8")) if method == "POST" else {}
        except json.JSONDecodeError:
            self._json(400, {"error": "The body was not JSON."}, secret=True)
            return
        bearer = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        source = client_source(self.headers, self.client_address)
        query = dict(parse_qsl(self._where()[1], keep_blank_values=True))
        status, payload = NUMEN.answer(
            method, parts, body if isinstance(body, dict) else {}, bearer, source, query, local=self._here()
        )
        self._json(status, payload, secret=True)

    def _oauth(self, address: str, step: str) -> None:
        """An app signing in: it registers in JSON and asks for tokens with a form."""
        try:
            sent = (self.raw_body() or b"").decode("utf-8")
            given = json.loads(sent or "{}") if step == "register" else dict(parse_qsl(sent))
        except (ValueError, RecursionError):
            given = None
        if not isinstance(given, dict):
            self._json(400, {"error": "invalid_request", "error_description": "Register with a JSON object; ask for tokens with a form."}, secret=True)
            return
        if step == "token":
            given.setdefault("client_id", name_in_basic(self.headers.get("Authorization") or ""))
        status, payload = NUMEN.oauth(step, address, given)
        self._json(status, payload, secret=True)

    def _here(self) -> bool:
        """Made on this machine, not passed on by Caddy or anything else. Never, in the cloud: there the
        function is reached over loopback by the platform itself."""
        if BOOK.cloud or in_cloud():
            return False
        try:
            address = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        if getattr(address, "ipv4_mapped", None):
            address = address.ipv4_mapped
        return address.is_loopback and not any(self.headers.get(name) for name in FORWARDED)

    def _forward(self, hotel_id: str, method: str, path: str = "/mcp", kinds: tuple | None = None) -> None:
        """Pass a request on to a building. kinds limits which buildings answer this path."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", hotel_id):
            self._json(404, {"error": "Not found"})
            return
        found = BOOK.find(hotel_id)
        if not found or (kinds and found["kind"] not in kinds and not set(kinds) & set(follows(found["kind"]))):
            self._json(404, {"error": "That hotel is not registered."})
            return
        if not BOOK.gateway:
            # Discovery only: the agent goes to the building itself. 308 keeps the method and body, for
            # a client that follows it; the body says where, for one that does not.
            query = self._where()[1]
            moved = f"{found['public']}{path}" + (f"?{query}" if query else "")
            self._redirect(308, moved, {"error": f"Connect to the building itself: {moved}", "moved": moved})
            return
        if self.body_too_large():
            self._json(413, {"error": "That message is too large."})
            return
        payload = self.raw_body() if method == "POST" else None
        query = self._where()[1]
        try:
            guard(found["reach"])
        except RegisterError:
            self._json(502, {"error": "The building's address no longer points to the internet."})
            return
        target = f"{found['reach']}{path}"
        if query:
            target = f"{target}?{query}"
        request = urllib.request.Request(target, data=payload, method=method, headers=dict(VIA))
        for key in (
            "Content-Type", "Accept", "Mcp-Session-Id", "Authorization", "X-Colony-Key",
            "X-GitHub-Event", "X-GitHub-Delivery", "X-Hub-Signature-256",
        ):
            value = self.headers.get(key)
            if value:
                request.add_header(key, value)
        # Who connected: trust X-Forwarded-For only on Vercel or from a configured proxy.
        client = client_source(self.headers, self.client_address)
        request.add_header("X-Forwarded-For", client)
        for key, value in relay.headers(BOOK.relay_for(found["address"]), client, method, path, payload or b"").items():
            request.add_header(key, value)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                status, body, headers = response.status, response.read(), response.headers
        except urllib.error.HTTPError as exc:
            status, body, headers = exc.code, exc.read(), exc.headers
        except (OSError, urllib.error.URLError, TimeoutError):
            self._json(502, {"error": "The hotel did not answer."})
            return
        content_type = headers.get("Content-Type") or "application/octet-stream"
        self._send(status, body, content_type, session=headers.get("Mcp-Session-Id"))

    def _enter(self, hotel_id: str) -> None:
        found = BOOK.find(hotel_id)
        if found and not BOOK.gateway:
            self._redirect(308, f"{found['public']}/api/enter")
            return
        if not found or found["kind"] == "office":
            self._json(404, {"error": "That hotel is not registered."})
            return
        try:
            body = json.loads((self.raw_body() or b"{}").decode("utf-8"))
        except json.JSONDecodeError:
            self._json(400, {"error": "The body was not JSON."})
            return
        key = str(body.get("key") or "").strip()
        try:
            guard(found["reach"])
        except RegisterError:
            self._json(502, {"error": "The hotel's address no longer points to the internet."})
            return
        request = urllib.request.Request(
            f"{found['reach']}/api/enter",
            data=json.dumps({"key": key}).encode("utf-8"),
            headers={"content-type": "application/json", "accept": "application/json", **VIA},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                colony = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            try:
                message = json.loads(detail).get("error") or "That key does not open a room."
            except json.JSONDecodeError:
                message = "That key does not open a room."
            self._json(exc.code, {"error": message})
            return
        except (OSError, urllib.error.URLError, TimeoutError):
            self._json(502, {"error": "The hotel did not answer."})
            return
        if isinstance(colony, dict) and colony.get("id"):
            colony["endpoint"] = found["public"] + "/mcp"
            colony["grok"] = grok_endpoint(found["address"])
        self._json(200, {"colony": colony})

    def _file(self, path: str) -> None:
        if path == "/favicon.svg" and (PUBLIC / "favicon.svg").is_file():
            self._send(200, (PUBLIC / "favicon.svg").read_bytes(), MIME[".svg"])
            return
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if ".." in rel.split("/"):
            self._json(400, {"error": "Bad path"})
            return
        file = (DIST / rel).resolve()
        dist = DIST.resolve()
        if dist not in file.parents and file != dist:
            self._json(400, {"error": "Bad path"})
            return
        if not file.is_file():
            file = DIST / "index.html"
        if not file.is_file():
            self._send(200, b"Nul:Y is up. The window has not been built yet.", "text/plain; charset=utf-8")
            return
        self._send(200, file.read_bytes(), MIME.get(file.suffix, "application/octet-stream"))

    def _redirect(self, status: int, where: str, payload: dict | None = None) -> None:
        body = json.dumps(payload or {"moved": where}).encode("utf-8")
        self.send_response(status)
        self.send_header("Location", where)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload, shared: int = 0, secret: bool = False) -> None:
        body = json.dumps(payload).encode("utf-8")
        has_secret = secret or (isinstance(payload, dict) and "access_token" in payload)
        self._send(status, body, "application/json; charset=utf-8", shared=shared, secret=has_secret)

    def _send(self, status: int, body: bytes, content_type: str, session: str | None = None, shared: int = 0,
              secret: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if shared and status == 200 and in_cloud():
            self.send_header("Cache-Control", f"public, max-age=0, s-maxage={shared}, stale-while-revalidate={shared * 5}")
        else:
            self.send_header("Cache-Control", "no-store" if secret else "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")
        if session:
            self.send_header("Mcp-Session-Id", session)
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = "0.0.0.0", port: int | None = None) -> None:
    chosen = int(os.environ.get("REGISTER_PORT", "9020") if port is None else port)
    listen(chosen, Handler, "null-colony register", local=not open_to_all())
