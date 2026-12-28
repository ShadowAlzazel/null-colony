"""What the register keeps, and nothing more: each building's address, and who has checked in lately.

The same two SQLite tables live in one of two places: on a machine, a file beside the other kept files;
in the cloud, a Turso database (SQLite, reached over HTTP), when TURSO_DATABASE_URL is set. The SQL is
the same in both. The register keeps no rooms, tasks or items: those stay in the buildings, and agents
go to the buildings directly.

addresses  slug, the building that holds it, where it answers, its name, since when, the hash of its
           claim (the secret a building shows to keep or move its address), and its relay secret.
checkins   the latest check-in of each building: its name, kind and addresses, whether it is listed,
           a small status it reports (seats taken, items open), and when it was seen.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ADDRESS = ("slug", "building", "reach", "name", "since", "claim", "relay")
CHECKIN = ("id", "name", "kind", "reach", "public", "address", "seen", "listed", "status")

# Check-ins older than this are forgotten, so the ledger holds who is around, not everyone ever.
FORGET_SECONDS = 24 * 3600


def hashed(claim: str) -> str:
    return hashlib.sha256(claim.encode("utf-8")).hexdigest()


class Ledger:
    """The calls the register makes. Kept by SqlLedger, on a SQLite file or on Turso."""

    def address(self, slug: str) -> dict | None: raise NotImplementedError
    def held_by(self, building: str) -> dict | None: raise NotImplementedError
    def answering_at(self, reach: str) -> dict | None: raise NotImplementedError
    def take(self, slug: str, building: str, reach: str, name: str, claim: str | None) -> bool: raise NotImplementedError
    def move(self, slug: str, building: str | None = None, reach: str | None = None, claim: str | None = None,
             relay: str | None = None) -> None: raise NotImplementedError
    def count(self) -> int: raise NotImplementedError
    def adopt(self, kept: dict) -> int: raise NotImplementedError
    def check_in(self, entry: dict) -> None: raise NotImplementedError
    def check_in_known(self, entry: dict, claim: str, relay: str) -> str | None: raise NotImplementedError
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


def _row(entry: dict) -> dict:
    """A check-in as the table keeps it: the other way round from _entry."""
    return {**entry, "listed": 1 if entry.get("listed", True) else 0, "status": json.dumps(entry.get("status") or {})}


# The tables, the same on a machine and on Turso.

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS addresses ("
    " slug TEXT PRIMARY KEY, building TEXT NOT NULL, reach TEXT NOT NULL, name TEXT NOT NULL,"
    " since DOUBLE PRECISION NOT NULL, claim TEXT, relay TEXT)",
    "CREATE TABLE IF NOT EXISTS checkins ("
    " id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, reach TEXT NOT NULL, public TEXT NOT NULL,"
    " address TEXT NOT NULL, seen DOUBLE PRECISION NOT NULL, listed INTEGER NOT NULL DEFAULT 1, status TEXT)",
    "CREATE INDEX IF NOT EXISTS addresses_building ON addresses (building)",
    "CREATE INDEX IF NOT EXISTS addresses_reach ON addresses (reach)",
    # Every check-in changes `seen`, so an index on it cost a second written row each time.
    "DROP INDEX IF EXISTS checkins_seen",
)

# Columns added after a table was first made, so an older ledger is brought up to date.
ADDED = {
    "addresses": (("relay", "TEXT"),),
    "checkins": (("listed", "INTEGER NOT NULL DEFAULT 1"), ("status", "TEXT")),
}

CHECKIN_AGAIN = "ON CONFLICT (id) DO UPDATE SET " + ", ".join(f"{key} = excluded.{key}" for key in CHECKIN if key != "id")

# The address a building holds, if it answers where it did, shows its claim, and sends the relay secret kept.
KNOWN = ("FROM (SELECT slug, reach, claim, relay FROM addresses WHERE building = ? ORDER BY since LIMIT 1)"
         " WHERE reach = ? AND claim = ? AND (? = '' OR relay = ?)")

Statement = tuple[str, tuple]


class SqlLedger(Ledger):
    """The ledger in SQL. A subclass says only how statements are run: _execute takes a list of
    statements and runs them in order, together, returning each one's (columns, rows, rows changed)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._made = False
        self._last_forget = 0.0

    def _execute(self, statements: list[Statement]) -> list[tuple[list[str], list[tuple], int]]:
        raise NotImplementedError

    def execute(self, statements: list[Statement]) -> list[tuple[list[str], list[tuple], int]]:
        """Run statements for another table's keeper (nullcolony/numen/store.py) on this same database,
        without laying the register's own tables."""
        return self._execute(statements)

    def _ready(self) -> None:
        if self._made:
            return
        with self._lock:
            if self._made:
                return
            found = self._execute([(sql, ()) for sql in SCHEMA] + [(f"SELECT * FROM {table} LIMIT 0", ()) for table in ADDED])
            have = {table: set(found[len(SCHEMA) + index][0]) for index, table in enumerate(ADDED)}
            missing = [(f"ALTER TABLE {table} ADD COLUMN {column} {kind}", ())
                       for table, columns in ADDED.items() for column, kind in columns if column not in have[table]]
            if missing:
                self._execute(missing)
            self._made = True

    def _run(self, sql: str, params: tuple = (), rows: bool = False):
        self._ready()
        columns, found, changed = self._execute([(sql, params)])[0]
        return found if rows else changed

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
        statements = [(f"UPDATE addresses SET {column} = ? WHERE slug = ?", (value, slug))
                      for column, value in changes.items() if value is not None]
        if statements:
            self._ready()
            self._execute(statements)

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
        """One building's check-in, sent as one batch: on Turso, one round trip."""
        row = _row(entry)
        self._ready()
        self._execute([
            (f"INSERT INTO checkins ({', '.join(CHECKIN)}) VALUES ({', '.join('?' for _ in CHECKIN)}) {CHECKIN_AGAIN}",
             tuple(row[key] for key in CHECKIN)),
            # One building per address: a building that took an address over replaces the one before it.
            ("DELETE FROM checkins WHERE address = ? AND id <> ?", (entry["address"], entry["id"])),
            *self._forgetting(entry["seen"]),
        ])

    def check_in_known(self, entry: dict, claim: str, relay: str) -> str | None:
        """The check-in of a building whose address needs no change, checked and written in one trip.
        Returns its address, or None when something differs: then nothing of it was written."""
        row = _row(entry)
        known = (entry["id"], entry["reach"], hashed(claim), relay, relay)
        chosen = ", ".join("slug" if key == "address" else "?" for key in CHECKIN)
        self._ready()
        written = self._execute([
            (f"INSERT INTO checkins ({', '.join(CHECKIN)}) SELECT {chosen} {KNOWN} {CHECKIN_AGAIN} RETURNING address",
             tuple(row[key] for key in CHECKIN if key != "address") + known),
            # As in check_in, but only once the row above was written: `seen` is this moment's.
            ("DELETE FROM checkins WHERE address = (SELECT address FROM checkins WHERE id = ? AND seen = ?) AND id <> ?",
             (entry["id"], entry["seen"], entry["id"])),
            *self._forgetting(entry["seen"]),
        ])[0][1]
        return written[0][0] if written else None

    def _forgetting(self, seen: float) -> list[Statement]:
        if seen - self._last_forget <= 600:
            return []
        self._last_forget = seen
        return [("DELETE FROM checkins WHERE seen < ?", (seen - FORGET_SECONDS,))]

    def last(self, building: str) -> dict | None:
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE id = ?", (building,), rows=True)
        return _entry(dict(zip(CHECKIN, found[0]))) if found else None

    def seen_since(self, moment: float) -> list[dict]:
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE seen >= ? ORDER BY address", (moment,), rows=True)
        return [_entry(dict(zip(CHECKIN, row))) for row in found]


class FileLedger(SqlLedger):
    """SQLite: a file on this machine, or memory for a register that keeps nothing."""

    def __init__(self, where: str | Path = ":memory:") -> None:
        super().__init__()
        self.where = str(where)
        self._conn = None

    def _execute(self, statements):
        with self._lock:
            if self._conn is None:
                if self.where != ":memory:":
                    Path(self.where).parent.mkdir(parents=True, exist_ok=True)
                self._conn = sqlite3.connect(self.where, check_same_thread=False)
            results = []
            cursor = self._conn.cursor()
            for sql, params in statements:
                cursor.execute(sql, params)
                columns = [column[0] for column in cursor.description or []]
                results.append((columns, cursor.fetchall() if cursor.description else [], cursor.rowcount))
            self._conn.commit()
            return results


# In the cloud: Turso, over its HTTP API (POST /v2/pipeline), with the standard library.

class TursoError(Exception):
    def __init__(self, message: str, code: str = ""):
        super().__init__(f"Turso said: {message}" + (f" ({code})" if code else ""))
        self.code = code


def _value(given) -> dict:
    if given is None:
        return {"type": "null"}
    if isinstance(given, bool):
        return {"type": "integer", "value": "1" if given else "0"}
    if isinstance(given, int):
        # Integers go as strings, so no JSON reader rounds them.
        return {"type": "integer", "value": str(given)}
    if isinstance(given, float):
        return {"type": "float", "value": given}
    return {"type": "text", "value": str(given)}


def _read(cell: dict):
    kind = cell.get("type")
    if kind == "integer":
        return int(cell["value"])
    if kind == "float":
        return float(cell["value"])
    if kind == "null":
        return None
    return cell.get("value")


class TursoLedger(SqlLedger):
    """The ledger on Turso. Each batch of statements is one HTTP request, closed when it is done."""

    def __init__(self, url: str, token: str, opener=None) -> None:
        super().__init__()
        # Turso gives libsql://<db>-<org>.turso.io; over HTTP it is the same host with https://.
        for scheme in ("libsql://", "turso://", "wss://"):
            if url.startswith(scheme):
                url = "https://" + url[len(scheme):]
        self.url = url.rstrip("/")
        self.token = token
        self._open = opener or urllib.request.urlopen

    def _execute(self, statements):
        requests = [{"type": "execute", "stmt": {"sql": sql, "args": [_value(value) for value in params]}}
                    for sql, params in statements]
        body = json.dumps({"requests": requests + [{"type": "close"}]}).encode("utf-8")
        request = urllib.request.Request(f"{self.url}/v2/pipeline", data=body, method="POST", headers={
            "Authorization": f"Bearer {self.token}", "content-type": "application/json", "accept": "application/json"})
        try:
            with self._open(request, timeout=8) as response:
                reply = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise TursoError(exc.read().decode("utf-8", "replace")[:300] or str(exc), str(exc.code)) from exc
        results = []
        for result in (reply.get("results") or [])[: len(statements)]:
            if result.get("type") != "ok":
                error = result.get("error") or {}
                raise TursoError(str(error.get("message") or "a statement failed"), str(error.get("code") or ""))
            done = result["response"]["result"]
            columns = [column.get("name") for column in done.get("cols") or []]
            rows = [tuple(_read(cell) for cell in row) for row in done.get("rows") or []]
            results.append((columns, rows, int(done.get("affected_row_count") or 0)))
        if len(results) != len(statements):
            raise TursoError("not every statement was answered")
        return results


def cloud_url() -> str:
    """The cloud ledger, if there is one: a Turso database."""
    return (os.environ.get("TURSO_DATABASE_URL") or "").strip()


def chosen(kept_json: Path | None = None) -> Ledger:
    """Turso when TURSO_DATABASE_URL is set; otherwise SQLite beside register.json, taking its addresses in."""
    url = cloud_url()
    if url:
        return TursoLedger(url, os.environ.get("TURSO_AUTH_TOKEN", ""))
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
