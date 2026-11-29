"""What the register keeps, and nothing more: each building's address, and who has checked in lately.

The same two collections live in one of two places. On a machine, a SQLite file beside the other kept
files. In the cloud, PocketBase, when POCKETBASE_URL is set. The register keeps no rooms, tasks or
items: those stay in the buildings, and agents go to the buildings directly.

addresses  slug, the building that holds it, where it answers, its name, since when, the hash of its
           claim (the secret a building shows to keep or move its address), and its relay secret.
checkins   the latest check-in of each building: its name, kind and addresses, whether it is listed,
           a small status it reports (seats taken, items open), and when it was seen.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ADDRESS = ("slug", "building", "reach", "name", "since", "claim", "relay")
CHECKIN = ("id", "name", "kind", "reach", "public", "address", "seen", "listed", "status")

# Check-ins older than this are forgotten, so the ledger holds who is around, not everyone ever.
FORGET_SECONDS = 24 * 3600


def hashed(claim: str) -> str:
    return hashlib.sha256(claim.encode("utf-8")).hexdigest()


class Ledger:
    """The calls the register makes. Two kinds keep them: FileLedger (SQLite) and PocketLedger."""

    def address(self, slug: str) -> dict | None: raise NotImplementedError
    def held_by(self, building: str) -> dict | None: raise NotImplementedError
    def answering_at(self, reach: str) -> dict | None: raise NotImplementedError
    def take(self, slug: str, building: str, reach: str, name: str, claim: str | None) -> bool: raise NotImplementedError
    def move(self, slug: str, building: str | None = None, reach: str | None = None, claim: str | None = None,
             relay: str | None = None) -> None: raise NotImplementedError
    def count(self) -> int: raise NotImplementedError
    def adopt(self, kept: dict) -> int: raise NotImplementedError
    def check_in(self, entry: dict) -> None: raise NotImplementedError
    def last(self, building: str) -> dict | None: raise NotImplementedError
    def seen_since(self, moment: float) -> list[dict]: raise NotImplementedError


def _entry(row: dict) -> dict:
    """A check-in as the register uses it: listed as a bool, status as a dict."""
    entry = dict(row)
    entry["listed"] = bool(entry.get("listed", True))
    status = entry.get("status")
    if isinstance(status, str):
        try:
            status = json.loads(status or "{}")
        except ValueError:
            status = {}
    entry["status"] = status if isinstance(status, dict) else {}
    return entry


# On a machine: SQLite.

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS addresses ("
    " slug TEXT PRIMARY KEY, building TEXT NOT NULL, reach TEXT NOT NULL, name TEXT NOT NULL,"
    " since DOUBLE PRECISION NOT NULL, claim TEXT, relay TEXT)",
    "CREATE TABLE IF NOT EXISTS checkins ("
    " id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, reach TEXT NOT NULL, public TEXT NOT NULL,"
    " address TEXT NOT NULL, seen DOUBLE PRECISION NOT NULL, listed INTEGER NOT NULL DEFAULT 1, status TEXT)",
    "CREATE INDEX IF NOT EXISTS addresses_building ON addresses (building)",
    "CREATE INDEX IF NOT EXISTS checkins_seen ON checkins (seen)",
)

# Columns added after a table was first made, so an older ledger is brought up to date.
ADDED = {
    "addresses": (("relay", "TEXT"),),
    "checkins": (("listed", "INTEGER NOT NULL DEFAULT 1"), ("status", "TEXT")),
}


class FileLedger(Ledger):
    """SQLite: a file on this machine, or memory for a register that keeps nothing."""

    def __init__(self, where: str | Path = ":memory:") -> None:
        self.where = str(where)
        self._lock = threading.RLock()
        self._conn = None
        self._last_forget = 0.0

    def _ready(self):
        if self._conn is None:
            if self.where != ":memory:":
                Path(self.where).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.where, check_same_thread=False)
            cursor = conn.cursor()
            for statement in SCHEMA:
                cursor.execute(statement)
            for table, columns in ADDED.items():
                cursor.execute(f"SELECT * FROM {table} LIMIT 0")
                have = {column[0] for column in cursor.description}
                for column, kind in columns:
                    if column not in have:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
            conn.commit()
            self._conn = conn
        return self._conn

    def _run(self, sql: str, params: tuple = (), rows: bool = False):
        with self._lock:
            conn = self._ready()
            cursor = conn.cursor()
            cursor.execute(sql, params)
            found = cursor.fetchall() if rows else cursor.rowcount
            conn.commit()
            return found

    def _address(self, where: str, value: str) -> dict | None:
        found = self._run(f"SELECT {', '.join(ADDRESS)} FROM addresses WHERE {where} = ? ORDER BY since LIMIT 1", (value,), rows=True)
        return dict(zip(ADDRESS, found[0])) if found else None

    def address(self, slug: str) -> dict | None:
        return self._address("slug", slug)

    def held_by(self, building: str) -> dict | None:
        return self._address("building", building)

    def answering_at(self, reach: str) -> dict | None:
        return self._address("reach", reach)

    def take(self, slug, building, reach, name, claim) -> bool:
        count = self._run(
            "INSERT INTO addresses (slug, building, reach, name, since, claim) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (slug) DO NOTHING",
            (slug, building, reach, name, time.time(), hashed(claim) if claim else None),
        )
        return count == 1

    def move(self, slug, building=None, reach=None, claim=None, relay=None) -> None:
        changes = {"building": building, "reach": reach, "claim": hashed(claim) if claim else None, "relay": relay}
        for column, value in changes.items():
            if value is not None:
                self._run(f"UPDATE addresses SET {column} = ? WHERE slug = ?", (value, slug))

    def count(self) -> int:
        return int(self._run("SELECT COUNT(*) FROM addresses", rows=True)[0][0])

    def adopt(self, kept: dict) -> int:
        """Take in addresses kept before, in register.json. Only into an empty ledger."""
        if self.count():
            return 0
        taken = 0
        for slug, held in kept.items():
            taken += self._run(
                "INSERT INTO addresses (slug, building, reach, name, since, claim) VALUES (?, ?, ?, ?, ?, NULL) "
                "ON CONFLICT (slug) DO NOTHING",
                (slug, str(held.get("hotel") or ""), str(held.get("reach") or ""), str(held.get("name") or slug),
                 float(held.get("since") or time.time())),
            )
        return taken

    def check_in(self, entry: dict) -> None:
        row = {**entry, "listed": 1 if entry.get("listed", True) else 0, "status": json.dumps(entry.get("status") or {})}
        self._run(
            f"INSERT INTO checkins ({', '.join(CHECKIN)}) VALUES ({', '.join('?' for _ in CHECKIN)}) "
            "ON CONFLICT (id) DO UPDATE SET " + ", ".join(f"{key} = excluded.{key}" for key in CHECKIN if key != "id"),
            tuple(row[key] for key in CHECKIN),
        )
        # One building per address: a building that took an address over replaces the one before it.
        self._run("DELETE FROM checkins WHERE address = ? AND id <> ?", (entry["address"], entry["id"]))
        if entry["seen"] - self._last_forget > 600:
            self._last_forget = entry["seen"]
            self._run("DELETE FROM checkins WHERE seen < ?", (entry["seen"] - FORGET_SECONDS,))

    def last(self, building: str) -> dict | None:
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE id = ?", (building,), rows=True)
        return _entry(dict(zip(CHECKIN, found[0]))) if found else None

    def seen_since(self, moment: float) -> list[dict]:
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE seen >= ? ORDER BY address", (moment,), rows=True)
        return [_entry(dict(zip(CHECKIN, row))) for row in found]


# In the cloud: PocketBase.

ADDRESSES, CHECKINS, REGISTERS = "nc_addresses", "nc_checkins", "nc_registers"
SAFE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
# Only the register's own account may read or write the ledger; nothing in it is public.
RULE = f'@request.auth.collectionName = "{REGISTERS}"'


class PocketError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"PocketBase answered {status}: {message}")
        self.status = status


def record_id(text: str) -> str:
    """A PocketBase record id (15 characters, a-z and 0-9) made from a slug or a building id, so a
    record is found by its id, with no filter to write."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:15]


def _safe(value: str) -> str:
    if not SAFE.fullmatch(value):
        raise ValueError("Only plain names go into a PocketBase filter.")
    return value


class Pocket:
    """A small PocketBase client: the REST API over the standard library, nothing to install."""

    def __init__(self, url: str, email: str = "", password: str = "", token: str = "",
                 collection: str = REGISTERS, opener=None):
        self.url = url.rstrip("/")
        self.email, self.password, self.collection = email, password, collection
        self.token = token
        self._open = opener or urllib.request.urlopen
        self._lock = threading.Lock()

    def _login(self) -> None:
        reply = self.call("POST", f"/api/collections/{self.collection}/auth-with-password",
                          {"identity": self.email, "password": self.password}, auth=False)
        self.token = reply["token"]

    def call(self, method: str, path: str, body: dict | None = None, query: dict | None = None, auth: bool = True):
        if auth and not self.token:
            with self._lock:
                if not self.token:
                    self._login()
        for attempt in (1, 2):
            target = self.url + path + (("?" + urllib.parse.urlencode(query)) if query else "")
            headers = {"accept": "application/json", "content-type": "application/json"}
            if auth and self.token:
                headers["Authorization"] = self.token
            request = urllib.request.Request(target, method=method, headers=headers,
                                             data=json.dumps(body).encode("utf-8") if body is not None else None)
            try:
                with self._open(request, timeout=8) as response:
                    raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else {}
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")
                # A token that expired: log in again, once, if a password is set.
                if exc.code == 401 and auth and attempt == 1 and self.password:
                    with self._lock:
                        self._login()
                    continue
                try:
                    message = json.loads(detail).get("message") or detail
                except ValueError:
                    message = detail
                raise PocketError(exc.code, str(message)[:300]) from exc
        raise PocketError(401, "Not signed in.")


class PocketLedger(Ledger):
    """The ledger in PocketBase, reached as the register's own account (see `setup`)."""

    def __init__(self, pocket: Pocket) -> None:
        self.pb = pocket
        self._last_forget = 0.0
        self._wrote: dict[str, str] = {}

    def _get(self, collection: str, key: str) -> dict | None:
        try:
            return self.pb.call("GET", f"/api/collections/{collection}/records/{record_id(key)}")
        except PocketError as exc:
            if exc.status == 404:
                return None
            raise

    def _first(self, collection: str, where: str, sort: str = "since") -> dict | None:
        found = self.pb.call("GET", f"/api/collections/{collection}/records",
                             query={"filter": where, "perPage": 1, "sort": sort, "skipTotal": "true"})
        items = found.get("items") or []
        return items[0] if items else None

    @staticmethod
    def _address_of(record: dict | None) -> dict | None:
        if not record:
            return None
        return {key: (record.get(key) or None) if key in ("claim", "relay") else record.get(key) for key in ADDRESS}

    def address(self, slug):
        return self._address_of(self._get(ADDRESSES, slug))

    def held_by(self, building):
        return self._address_of(self._first(ADDRESSES, f"building = '{_safe(building)}'"))

    def answering_at(self, reach):
        return self._address_of(self._first(ADDRESSES, f"reach_key = '{record_id(reach)}'"))

    def take(self, slug, building, reach, name, claim) -> bool:
        record = {"id": record_id(slug), "slug": slug, "building": building, "reach": reach, "reach_key": record_id(reach),
                  "name": name, "since": time.time(), "claim": hashed(claim) if claim else "", "relay": ""}
        try:
            self.pb.call("POST", f"/api/collections/{ADDRESSES}/records", record)
            return True
        except PocketError as exc:
            # The id is taken: someone holds that address. Anything else is a real failure.
            if exc.status == 400 and self._get(ADDRESSES, slug) is not None:
                return False
            raise

    def move(self, slug, building=None, reach=None, claim=None, relay=None) -> None:
        changes = {}
        if building is not None:
            changes["building"] = building
        if reach is not None:
            changes.update(reach=reach, reach_key=record_id(reach))
        if claim is not None:
            changes["claim"] = hashed(claim)
        if relay is not None:
            changes["relay"] = relay
        if changes:
            self.pb.call("PATCH", f"/api/collections/{ADDRESSES}/records/{record_id(slug)}", changes)

    def count(self) -> int:
        found = self.pb.call("GET", f"/api/collections/{ADDRESSES}/records", query={"perPage": 1})
        return int(found.get("totalItems") or 0)

    def adopt(self, kept: dict) -> int:
        return 0

    def check_in(self, entry: dict) -> None:
        record = {key: entry[key] for key in CHECKIN if key != "id"}
        record.update(building=entry["id"], listed=bool(entry.get("listed", True)), status=entry.get("status") or {})
        try:
            self.pb.call("PATCH", f"/api/collections/{CHECKINS}/records/{record_id(entry['id'])}", record)
        except PocketError as exc:
            if exc.status != 404:
                raise
            self.pb.call("POST", f"/api/collections/{CHECKINS}/records", {"id": record_id(entry["id"]), **record})
        # One building per address: a building that took an address over replaces the one before it. Looked
        # for only when this building's address is new to this process, not on every check-in.
        if self._wrote.get(entry["id"]) != entry["address"]:
            others = self.pb.call("GET", f"/api/collections/{CHECKINS}/records", query={
                "filter": f"address = '{_safe(entry['address'])}' && building != '{_safe(entry['id'])}'", "perPage": 50})
            for other in others.get("items") or []:
                self.pb.call("DELETE", f"/api/collections/{CHECKINS}/records/{other['id']}")
            self._wrote[entry["id"]] = entry["address"]
        if entry["seen"] - self._last_forget > 600:
            self._last_forget = entry["seen"]
            old = self.pb.call("GET", f"/api/collections/{CHECKINS}/records", query={
                "filter": f"seen < {entry['seen'] - FORGET_SECONDS:.3f}", "perPage": 200})
            for record in old.get("items") or []:
                self.pb.call("DELETE", f"/api/collections/{CHECKINS}/records/{record['id']}")

    @staticmethod
    def _checkin_of(record: dict) -> dict:
        return _entry({**{key: record.get(key) for key in CHECKIN if key != "id"}, "id": record.get("building")})

    def last(self, building):
        record = self._get(CHECKINS, building)
        return self._checkin_of(record) if record else None

    def seen_since(self, moment: float) -> list[dict]:
        found, page = [], 1
        while True:
            reply = self.pb.call("GET", f"/api/collections/{CHECKINS}/records", query={
                "filter": f"seen >= {moment:.3f}", "sort": "address", "perPage": 200, "page": page, "skipTotal": "true"})
            items = reply.get("items") or []
            found += [self._checkin_of(record) for record in items]
            if len(items) < 200:
                return found
            page += 1


def _text(name: str, required: bool = False) -> dict:
    return {"name": name, "type": "text", "required": required, "max": 2000}


def _number(name: str) -> dict:
    return {"name": name, "type": "number", "required": False}


COLLECTIONS = [
    {
        "name": REGISTERS, "type": "auth", "fields": [],
        "listRule": None, "viewRule": None, "createRule": None, "updateRule": None, "deleteRule": None,
        "authRule": "", "passwordAuth": {"enabled": True, "identityFields": ["email"]},
    },
    {
        "name": ADDRESSES, "type": "base",
        "fields": [_text("slug", True), _text("building", True), _text("reach", True), _text("reach_key", True),
                   _text("name", True), _number("since"), _text("claim"), _text("relay")],
        "indexes": [f"CREATE UNIQUE INDEX idx_{ADDRESSES}_slug ON {ADDRESSES} (slug)",
                    f"CREATE INDEX idx_{ADDRESSES}_building ON {ADDRESSES} (building)",
                    f"CREATE INDEX idx_{ADDRESSES}_reach ON {ADDRESSES} (reach_key)"],
        "listRule": RULE, "viewRule": RULE, "createRule": RULE, "updateRule": RULE, "deleteRule": RULE,
    },
    {
        "name": CHECKINS, "type": "base",
        "fields": [_text("building", True), _text("name", True), _text("kind", True), _text("reach", True),
                   _text("public", True), _text("address", True), _number("seen"),
                   {"name": "listed", "type": "bool", "required": False},
                   {"name": "status", "type": "json", "required": False, "maxSize": 4000}],
        "indexes": [f"CREATE UNIQUE INDEX idx_{CHECKINS}_building ON {CHECKINS} (building)",
                    f"CREATE INDEX idx_{CHECKINS}_seen ON {CHECKINS} (seen)"],
        "listRule": RULE, "viewRule": RULE, "createRule": RULE, "updateRule": RULE, "deleteRule": RULE,
    },
]


def setup(superuser: Pocket, email: str, password: str) -> list[str]:
    """Once, as a PocketBase superuser: make the collections, and the register's own account. The
    superuser's login is used here only, never kept: the cloud register holds only its own account."""
    made = []
    for collection in COLLECTIONS:
        try:
            superuser.call("GET", f"/api/collections/{collection['name']}")
            continue
        except PocketError as exc:
            if exc.status != 404:
                raise
        superuser.call("POST", "/api/collections", collection)
        made.append(collection["name"])
    superuser.call("POST", f"/api/collections/{REGISTERS}/records",
                   {"email": email, "password": password, "passwordConfirm": password, "verified": True})
    return made


def cloud_url() -> str:
    """The cloud ledger, if there is one: a PocketBase address."""
    return (os.environ.get("POCKETBASE_URL") or "").strip()


def chosen(kept_json: Path | None = None) -> Ledger:
    """PocketBase when POCKETBASE_URL is set; otherwise SQLite beside register.json, taking its addresses in."""
    url = cloud_url()
    if url:
        return PocketLedger(Pocket(url, os.environ.get("POCKETBASE_EMAIL", ""), os.environ.get("POCKETBASE_PASSWORD", ""),
                                   token=os.environ.get("POCKETBASE_TOKEN", "")))
    if kept_json is None:
        return FileLedger()
    ledger = FileLedger(kept_json.with_name("register.db"))
    if kept_json.exists():
        try:
            kept = json.loads(kept_json.read_text(encoding="utf-8")).get("addresses") or {}
        except (OSError, ValueError):
            kept = {}
        if kept:
            ledger.adopt(kept)
    return ledger
