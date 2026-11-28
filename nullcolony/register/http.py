"""Null-colony process. The register. It does not hold the rooms.

Browser: /api/hotels, the public window.
Network: POST /register for check-in, and /h/<hotel>/mcp forwarded to the hotel's one MCP address.

Null-Colony assigns each hotel its address, such as /h/first-light/mcp, the first time it checks
in. The address is kept in register.json and never changes. A hotel that comes back with a new
id from the same address, because it lost its hotel.json, is given its old address back.
"""

from __future__ import annotations

import ipaddress
from datetime import datetime
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from nullcolony import data
from nullcolony.listen import BodyHandler, open_to_all, serve as listen
from nullcolony.hotel.model import clip

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "client" / "dist"
PUBLIC = ROOT / "public"
TTL = 20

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


def http_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise RegisterError("That address is not an http URL.")
    return value.strip().rstrip("/")


def address_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-")
    return slug or "hotel"


class Book:
    def __init__(self, ttl: int = TTL, fetch=None, path=None, door=None, read_json=None):
        self.ttl = ttl
        self._fetch = fetch or _fetch_state
        self._door = door or _fetch_door
        self._read_json = read_json or _fetch_json
        # Many visitors poll the directory. Each answer is kept for a moment, so the buildings are
        # asked once per moment, not once per visitor.
        self._cache: dict[str, tuple[float, dict]] = {}
        self._cache_lock = threading.Lock()
        self._lock = threading.Lock()
        self.hotels: dict[str, dict] = {}
        self.path = path
        self.addresses: dict[str, dict] = {}
        if path and path.exists():
            kept = json.loads(path.read_text(encoding="utf-8"))
            self.addresses = {key: dict(value) for key, value in (kept.get("addresses") or {}).items()}

    def _assign(self, hotel_id: str, name: str, reach: str) -> str:
        """The hotel's address. Held by its id, or by where it answers if it lost its id."""
        for slug, held in self.addresses.items():
            if held["hotel"] == hotel_id:
                if held.get("reach") != reach:
                    held["reach"] = reach
                    self._save()
                return slug
        for slug, held in self.addresses.items():
            if held.get("reach") == reach:
                held["hotel"] = hotel_id
                self._save()
                return slug
        base = address_slug(name)
        slug, n = base, 2
        while slug in self.addresses:
            slug, n = f"{base}-{n}", n + 1
        self.addresses[slug] = {"hotel": hotel_id, "reach": reach, "name": name, "since": time.time()}
        self._save()
        return slug

    def _save(self) -> None:
        if self.path:
            data.write_json(self.path, {"addresses": self.addresses}, indent=2)

    def find(self, key: str, now: float | None = None) -> dict | None:
        """A checked-in hotel by its address or its id."""
        return next((entry for entry in self._fresh(now) if key in (entry["address"], entry["id"])), None)

    def ping(self, body: dict, now: float | None = None, local: bool = False) -> dict:
        """A building checks in. local is True only for a check-in made on the register's own machine."""
        if not isinstance(body, dict):
            raise RegisterError("The body was not a JSON object.")
        hotel_id = str(body.get("id") or "")
        if len(hotel_id) < 4 or len(hotel_id) > 40 or "/" in hotel_id:
            raise RegisterError("A hotel needs an id.")
        name = clip(str(body.get("name") or ""), 48)
        if not name:
            raise RegisterError("A hotel needs a name.")
        entry = {
            "id": hotel_id,
            "name": name,
            "reach": http_url(str(body.get("reach") or "")),
            "public": http_url(str(body.get("public") or "")),
            "kind": body.get("kind") if body.get("kind") in ("office", "exchange") else "hotel",
            "seen": time.time() if now is None else now,
        }
        if not local:
            public_reach(entry["reach"])
        with self._lock:
            entry["address"] = self._assign(hotel_id, name, entry["reach"])
            for other_id, other in list(self.hotels.items()):
                if other["address"] == entry["address"] and other_id != hotel_id:
                    del self.hotels[other_id]
            self.hotels[hotel_id] = entry
        return self._public(entry, lobbies=None, answering=None)

    def _fresh(self, now: float | None = None) -> list[dict]:
        moment = time.time() if now is None else now
        with self._lock:
            return [dict(entry) for entry in self.hotels.values() if moment - entry["seen"] <= self.ttl]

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

    def live(self, now: float | None = None) -> dict:
        """The colony at a glance: buildings, agents in them now, and open items to start on."""
        return self._cached("live", LIVE_SECONDS, lambda: self._live(now), now)

    def _live(self, now: float | None = None) -> dict:
        hotels = self.list_hotels(now)["hotels"]
        answering = [entry for entry in hotels if entry.get("answering")]
        exchanges = [entry for entry in answering if entry["kind"] == "exchange"]
        counts = lambda key: sum(entry.get("counts", {}).get(key, 0) for entry in exchanges)  # noqa: E731
        start = []
        for entry in exchanges:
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
            "kinds": {kind: sum(1 for entry in answering if entry["kind"] == kind) for kind in ("hotel", "office", "exchange")},
            "agents": sum(entry.get("seated", 0) for entry in answering) + counts("working"),
            "open": counts("open") + counts("held"),
            "solved": counts("solved"),
            "start": start[:START_ITEMS],
        }

    def _list_hotels(self, now: float | None = None) -> dict:
        hotels = []
        for entry in self._fresh(now):
            if entry["kind"] == "office":
                hotels.append(self._office(entry))
                continue
            if entry["kind"] == "exchange":
                hotels.append(self._exchange(entry))
                continue
            lobbies = None
            answering = False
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
            hotels.append(shown)
        return {"hotels": hotels}

    def read(self, hotel_id: str, now: float | None = None) -> dict:
        found = self.find(hotel_id, now)
        if not found:
            raise RegisterError("That hotel is not registered.", 404)
        if found["kind"] == "office":
            # A private building. The register knows it exists, and nothing of what is inside.
            return {"hotel": self._office(found), "colonies": [], "floors": [], "guests": []}
        if found["kind"] == "exchange":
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
        if not found or found["kind"] != "exchange" or not re.fullmatch(r"i_[0-9a-f]{6}", item_id):
            raise RegisterError("No such item.", 404)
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
            keys = ("items", "open", "held", "split", "review", "solved", "working")
            shown["counts"] = {key: summary.get(key, 0) for key in keys}
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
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
        shown = {
            "id": entry["id"],
            "name": entry["name"],
            "public": entry["public"],
            "address": entry["address"],
            "mcp": grok_endpoint(entry["address"]),
            "kind": entry.get("kind", "hotel"),
        }
        if lobbies is not None:
            shown["lobbies"] = lobbies
        if answering is not None:
            shown["answering"] = answering
        return shown


def grok_endpoint(address: str) -> str:
    base = os.environ.get("REGISTER_PUBLIC", "https://nullcolony.net").rstrip("/")
    return f"{base}/h/{address}/mcp"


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
    request = urllib.request.Request(f"{reach}{path}", headers={"accept": "application/json", **VIA})
    with urllib.request.urlopen(request, timeout=5) as response:
        found = json.loads(response.read().decode("utf-8"))
    if not isinstance(found, dict):
        raise ValueError("The building's reply was not an object.")
    return found


def _fetch_door(reach: str) -> dict:
    """An office's door: its name, and whether its gate is open. Nothing else is asked."""
    request = urllib.request.Request(f"{reach}/api/door", headers={"accept": "application/json", **VIA})
    with urllib.request.urlopen(request, timeout=5) as response:
        door = json.loads(response.read().decode("utf-8"))
    if not isinstance(door, dict):
        raise ValueError("Office door was not an object.")
    return door


def _fetch_state(reach: str) -> dict:
    request = urllib.request.Request(
        f"{reach}/api/state",
        headers={"accept": "application/json", **VIA},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Hotel state was not an object.")
    return data


BOOK = Book(path=data.path("register.json"))


class Handler(BodyHandler):

    def log_message(self, fmt: str, *args) -> None:
        return

    def do_OPTIONS(self) -> None:
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        parts = [part for part in path.split("/") if part]
        try:
            if parts == ["api", "hotels"]:
                self._json(200, BOOK.list_hotels())
                return
            if parts == ["api", "live"]:
                self._json(200, BOOK.live())
                return
            if len(parts) == 3 and parts[:2] == ["api", "hotels"]:
                self._json(200, BOOK.read(parts[2]))
                return
            if len(parts) == 5 and parts[:2] == ["api", "hotels"] and parts[3] == "items":
                self._json(200, BOOK.item(parts[2], parts[4]))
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
        except RegisterError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        if parts and parts[0] in ("api", "c", "h"):
            self._json(404, {"error": "Not found"})
            return
        self._file(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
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
        if parts not in (["api", "hotels", "ping"], ["register"]):
            self._json(404, {"error": "Not found"})
            return
        try:
            body = json.loads((self.raw_body() or b"{}").decode("utf-8"))
            self._json(200, BOOK.ping(body, local=self._here()))
        except RegisterError as exc:
            self._json(exc.status, {"error": str(exc)})
        except json.JSONDecodeError:
            self._json(400, {"error": "The body was not JSON."})

    def do_DELETE(self) -> None:
        parts = [part for part in urlparse(self.path).path.split("/") if part]
        target = mcp_target(parts)
        if not target:
            self._json(404, {"error": "Not found"})
            return
        self._forward(target, "DELETE")

    def _here(self) -> bool:
        """Made on this machine, not passed on by Caddy or anything else."""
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
        if not found or (kinds and found["kind"] not in kinds):
            self._json(404, {"error": "That hotel is not registered."})
            return
        if self.body_too_large():
            self._json(413, {"error": "That message is too large."})
            return
        payload = self.raw_body() if method == "POST" else None
        query = urlparse(self.path).query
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
        # Caddy says who connected. Pass that on, so the hotel knows its guests apart.
        forwarded = self.headers.get("X-Forwarded-For") or self.client_address[0]
        request.add_header("X-Forwarded-For", forwarded)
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
        if not found or found["kind"] == "office":
            self._json(404, {"error": "That hotel is not registered."})
            return
        try:
            body = json.loads((self.raw_body() or b"{}").decode("utf-8"))
        except json.JSONDecodeError:
            self._json(400, {"error": "The body was not JSON."})
            return
        key = str(body.get("key") or "").strip()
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

    def _json(self, status: int, payload) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _send(self, status: int, body: bytes, content_type: str, session: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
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
