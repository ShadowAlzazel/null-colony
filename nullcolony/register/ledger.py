"""What the register keeps, and nothing more: each building's address, and who has checked in lately.

The same two tables live in one of two places. On a machine, a SQLite file beside the other kept files.
In the cloud, Postgres, when DATABASE_URL is set. The register keeps no rooms, tasks or items: those
stay in the buildings.

addresses  slug, the building that holds it, where it answers, its name, since when, and the hash of
           its claim: the secret a building shows to keep or move its address; and the building's relay
           secret, with which the register signs the visitors it passes on (see nullcolony/relay.py).
checkins   the latest check-in of each building, with when it was seen.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS addresses ("
    " slug TEXT PRIMARY KEY, building TEXT NOT NULL, reach TEXT NOT NULL, name TEXT NOT NULL,"
    " since DOUBLE PRECISION NOT NULL, claim TEXT, relay TEXT)",
    "CREATE TABLE IF NOT EXISTS checkins ("
    " id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, reach TEXT NOT NULL, public TEXT NOT NULL,"
    " address TEXT NOT NULL, seen DOUBLE PRECISION NOT NULL)",
    "CREATE INDEX IF NOT EXISTS addresses_building ON addresses (building)",
    "CREATE INDEX IF NOT EXISTS checkins_seen ON checkins (seen)",
)

# Columns added after a table was first made, so an older ledger is brought up to date.
ADDED = {"addresses": (("relay", "TEXT"),)}

ADDRESS = ("slug", "building", "reach", "name", "since", "claim", "relay")
CHECKIN = ("id", "name", "kind", "reach", "public", "address", "seen")

# Check-ins older than this are forgotten, so the table holds who is around, not everyone ever.
FORGET_SECONDS = 24 * 3600


def hashed(claim: str) -> str:
    return hashlib.sha256(claim.encode("utf-8")).hexdigest()


class Ledger:
    """The two tables, behind a handful of plain calls. Subclasses only say how to connect."""

    marker = "?"
    lost: tuple[type[BaseException], ...] = ()

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._conn = None
        self._last_forget = 0.0

    def _connect(self):
        raise NotImplementedError

    def _columns(self, cursor, table: str) -> set[str]:
        cursor.execute(f"SELECT * FROM {table} LIMIT 0")
        return {column[0] for column in cursor.description}

    def _ready(self):
        if self._conn is None:
            conn = self._connect()
            cursor = conn.cursor()
            for statement in SCHEMA:
                cursor.execute(statement)
            for table, columns in ADDED.items():
                have = self._columns(cursor, table)
                for column, kind in columns:
                    if column not in have:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
            conn.commit()
            self._conn = conn
        return self._conn

    def _run(self, sql: str, params: tuple = (), rows: bool = False):
        sql = sql.replace("?", self.marker)
        with self._lock:
            for attempt in (1, 2):
                try:
                    conn = self._ready()
                    cursor = conn.cursor()
                    cursor.execute(sql, params)
                    found = cursor.fetchall() if rows else cursor.rowcount
                    conn.commit()
                    return found
                except self.lost:
                    # A cloud connection can be dropped while the function sleeps. Connect again, once.
                    self._conn = None
                    if attempt == 2:
                        raise
        return None

    # Addresses.

    def _address(self, where: str, value: str) -> dict | None:
        found = self._run(f"SELECT {', '.join(ADDRESS)} FROM addresses WHERE {where} = ? ORDER BY since LIMIT 1", (value,), rows=True)
        return dict(zip(ADDRESS, found[0])) if found else None

    def address(self, slug: str) -> dict | None:
        return self._address("slug", slug)

    def held_by(self, building: str) -> dict | None:
        return self._address("building", building)

    def answering_at(self, reach: str) -> dict | None:
        return self._address("reach", reach)

    def take(self, slug: str, building: str, reach: str, name: str, claim: str | None) -> bool:
        """Hold a free address. False if someone holds it already: two registers, or two calls, can race."""
        count = self._run(
            "INSERT INTO addresses (slug, building, reach, name, since, claim) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (slug) DO NOTHING",
            (slug, building, reach, name, time.time(), hashed(claim) if claim else None),
        )
        return count == 1

    def move(self, slug: str, building: str | None = None, reach: str | None = None, claim: str | None = None,
             relay: str | None = None) -> None:
        if building is not None:
            self._run("UPDATE addresses SET building = ? WHERE slug = ?", (building, slug))
        if reach is not None:
            self._run("UPDATE addresses SET reach = ? WHERE slug = ?", (reach, slug))
        if claim is not None:
            self._run("UPDATE addresses SET claim = ? WHERE slug = ?", (hashed(claim), slug))
        if relay is not None:
            self._run("UPDATE addresses SET relay = ? WHERE slug = ?", (relay, slug))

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

    # Check-ins.

    def check_in(self, entry: dict) -> None:
        self._run(
            f"INSERT INTO checkins ({', '.join(CHECKIN)}) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (id) DO UPDATE SET name = excluded.name, kind = excluded.kind, reach = excluded.reach, "
            "public = excluded.public, address = excluded.address, seen = excluded.seen",
            tuple(entry[key] for key in CHECKIN),
        )
        # One building per address: a building that took an address over replaces the one before it.
        self._run("DELETE FROM checkins WHERE address = ? AND id <> ?", (entry["address"], entry["id"]))
        if entry["seen"] - self._last_forget > 600:
            self._last_forget = entry["seen"]
            self._run("DELETE FROM checkins WHERE seen < ?", (entry["seen"] - FORGET_SECONDS,))

    def last(self, building: str) -> dict | None:
        """A building's latest check-in, however old, while it is still kept."""
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE id = ?", (building,), rows=True)
        return dict(zip(CHECKIN, found[0])) if found else None

    def seen_since(self, moment: float) -> list[dict]:
        found = self._run(f"SELECT {', '.join(CHECKIN)} FROM checkins WHERE seen >= ? ORDER BY address", (moment,), rows=True)
        return [dict(zip(CHECKIN, row)) for row in found]


class FileLedger(Ledger):
    """SQLite: a file on this machine, or memory for a register that keeps nothing."""

    def __init__(self, where: str | Path = ":memory:") -> None:
        super().__init__()
        self.where = str(where)

    def _connect(self):
        if self.where != ":memory:":
            Path(self.where).parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.where, check_same_thread=False)


class CloudLedger(Ledger):
    """Postgres, in the cloud. Needs psycopg, which only the cloud register installs."""

    marker = "%s"

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url
        import psycopg

        self.lost = (psycopg.OperationalError, psycopg.InterfaceError)

    def _connect(self):
        import psycopg

        # No server-side prepared statements: Neon's pooled address hands each transaction to any
        # connection behind it, where a statement prepared on another would not be found.
        return psycopg.connect(self.url, connect_timeout=8, prepare_threshold=None)


def cloud_url() -> str:
    """The cloud database, if there is one. Vercel's Neon integration names it DATABASE_URL."""
    return (os.environ.get("NULLCOLONY_DATABASE_URL") or os.environ.get("DATABASE_URL")
            or os.environ.get("POSTGRES_URL") or "").strip()


def chosen(kept_json: Path | None = None) -> Ledger:
    """Postgres when a cloud database is set; otherwise SQLite beside register.json, taking its addresses in."""
    url = cloud_url()
    if url:
        return CloudLedger(url)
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
