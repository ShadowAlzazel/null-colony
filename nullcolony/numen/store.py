"""NUMEN's tables, reached through the register's own runner (FileLedger on a machine, TursoLedger in the
cloud), so there is one way to the database, not two.

Nothing here lays the tables on its own. lay() is called only by `python register.py numen lay`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path

from nullcolony.numen import passes
from nullcolony.numen.account import LOOK, SHOWN, AccountError, hashed, new_secret
from nullcolony.register.ledger import TursoError

SCHEMA = Path(__file__).with_name("schema.sql")
COLUMNS = SHOWN + ("secret_hash",)
# Each part of an account's look, and the table it is kept in. Glass came later, in a table of its own.
LOOK_TABLE = {"face": "numen_look", "about": "numen_look", "glass": "numen_glass"}
LINK = ("way", "subject", "numen_id", "known_as", "made_at", "used_at")
APP = ("app_id", "numen_id", "tag", "app", "address", "place", "made_at", "used_at", "ended_at")
APP_TOKEN = ("token_hash", "app_id", "kind", "client_hash", "returns_to", "challenge", "expires", "spent_at")
PASSKEY = ("passkey", "numen_id", "public_key", "sign_count", "made_at", "used_at")
SESSION = ("token_hash", "numen_id", "via", "made_at", "expires", "proved_at", "ended_at")


def statements() -> list[str]:
    """schema.sql, one statement per blank-line block, comment lines left out."""
    blocks = SCHEMA.read_text(encoding="utf-8").split("\n\n")
    kept = ["\n".join(line for line in block.splitlines() if not line.lstrip().startswith("--")).strip() for block in blocks]
    return [block for block in kept if block]


def lay(runner) -> None:
    runner.execute([(sql, ()) for sql in statements()])


def _refused(runner, statements_: list) -> None:
    """Run statements whose refusal by a constraint or trigger is an AccountError, not a crash."""
    try:
        runner.execute(statements_)
    except (sqlite3.IntegrityError, TursoError) as exc:
        if "no such table" in str(exc):
            raise  # not a rule but a missing migration: the door says so
        raise AccountError(f"The database refused that: {exc}") from exc


def _one(runner, where: str, value) -> dict | None:
    found = runner.execute([(f"SELECT {', '.join(COLUMNS)} FROM numen WHERE {where} = ?", (value,))])[0][1]
    return dict(zip(COLUMNS, found[0])) if found else None


def by_name(runner, name: str) -> dict | None:
    return _one(runner, "name", name.strip())


def by_true_form(runner, true_form: str) -> dict | None:
    return _one(runner, "true_form", true_form)


def by_secret(runner, secret: str) -> dict | None:
    return _one(runner, "secret_hash", hashed(secret.strip()))


def by_id(runner, numen_id: str) -> dict | None:
    return _one(runner, "numen_id", numen_id)


def passkeys_of(runner, numen_id: str) -> list[dict]:
    found = runner.execute([(f"SELECT {', '.join(PASSKEY)} FROM numen_passkeys WHERE numen_id = ? ORDER BY made_at", (numen_id,))])[0][1]
    return [dict(zip(PASSKEY, row)) for row in found]


def passkey(runner, passkey_id: str) -> dict | None:
    found = runner.execute([(f"SELECT {', '.join(PASSKEY)} FROM numen_passkeys WHERE passkey = ?", (passkey_id,))])[0][1]
    return dict(zip(PASSKEY, found[0])) if found else None


def spend(runner, ticket: dict, now: float | None = None) -> None:
    """Mark a challenge used. The database refuses the second time, whichever server asks."""
    now = time.time() if now is None else now
    runner.execute([("DELETE FROM numen_challenges WHERE expires < ?", (now,))])
    try:
        runner.execute([("INSERT INTO numen_challenges (challenge, expires) VALUES (?, ?)", (ticket["challenge"], float(ticket["expires"])))])
    except (sqlite3.IntegrityError, TursoError) as exc:
        if "UNIQUE" not in str(exc):
            raise
        raise AccountError("That was used already. Try again.") from exc


def add_passkey(runner, row: dict) -> None:
    _refused(runner, [(f"INSERT INTO numen_passkeys ({', '.join(PASSKEY)}) VALUES ({', '.join('?' for _ in PASSKEY)})",
                       tuple(row[key] for key in PASSKEY))])


def use_passkey(runner, passkey_id: str, count: int, now: float | None = None) -> None:
    _refused(runner, [("UPDATE numen_passkeys SET sign_count = ?, used_at = ? WHERE passkey = ?",
                       (count, time.time() if now is None else now, passkey_id))])


def remove_passkey(runner, numen_id: str, passkey_id: str) -> None:
    runner.execute([("DELETE FROM numen_passkeys WHERE passkey = ? AND numen_id = ?", (passkey_id, numen_id))])


def links_of(runner, numen_id: str) -> list[dict]:
    found = runner.execute([(f"SELECT {', '.join(LINK)} FROM numen_links WHERE numen_id = ? ORDER BY made_at", (numen_id,))])[0][1]
    return [dict(zip(LINK, row)) for row in found]


def link(runner, way: str, subject: str) -> dict | None:
    found = runner.execute([(f"SELECT {', '.join(LINK)} FROM numen_links WHERE way = ? AND subject = ?", (way, subject))])[0][1]
    return dict(zip(LINK, found[0])) if found else None


def add_link(runner, row: dict) -> None:
    _refused(runner, [(f"INSERT INTO numen_links ({', '.join(LINK)}) VALUES ({', '.join('?' for _ in LINK)})",
                       tuple(row[key] for key in LINK))])


def use_link(runner, way: str, subject: str, known_as: str, now: float | None = None) -> None:
    _refused(runner, [("UPDATE numen_links SET used_at = ?, known_as = ? WHERE way = ? AND subject = ?",
                       (time.time() if now is None else now, known_as[:64], way, subject))])


def remove_link(runner, numen_id: str, way: str) -> None:
    runner.execute([("DELETE FROM numen_links WHERE numen_id = ? AND way = ?", (numen_id, way))])


def add(runner, account: dict) -> None:
    if by_name(runner, account["name"]):
        raise AccountError(f"The name {account['name']} is worn already.")
    if by_true_form(runner, account["true_form"]):
        raise AccountError("That true form is someone's already. A true form is one self's alone.")
    _refused(runner, [(f"INSERT INTO numen ({', '.join(COLUMNS)}) VALUES ({', '.join('?' for _ in COLUMNS)})",
                       tuple(account[key] for key in COLUMNS))])


def made_since(runner, moment: float) -> int:
    return int(runner.execute([("SELECT COUNT(*) FROM numen WHERE made_at > ?", (moment,))])[0][1][0][0])


def _sender_hash(sender: str) -> str:
    return hashlib.sha256(f"signup:{sender}".encode("utf-8")).hexdigest()


def signups_from(runner, sender: str, since: float) -> int:
    """Count signups from this sender since `since`. Raises sqlite3/TursoError if table is not laid yet."""
    rows = runner.execute(
        [("SELECT COUNT(*) FROM numen_signups WHERE sender_hash = ? AND at > ?", (_sender_hash(sender), since))]
    )[0][1]
    return int(rows[0][0])


def record_signup(runner, sender: str, now: float | None = None) -> None:
    """Record a signup for per-sender rate limits and trim entries older than 24 hours."""
    moment = time.time() if now is None else now
    try:
        runner.execute(
            [
                ("INSERT INTO numen_signups (sender_hash, at) VALUES (?, ?)", (_sender_hash(sender), moment)),
                ("DELETE FROM numen_signups WHERE at < ?", (moment - 86400,)),
            ]
        )
    except (sqlite3.Error, TursoError) as exc:
        if "no such table" in str(exc):
            return
        raise


def _tables(keys) -> dict[str, list[str]]:
    tables: dict[str, list[str]] = {}
    for key in keys:
        tables.setdefault(LOOK_TABLE[key], []).append(key)
    return tables


def look(runner, numen_id: str) -> dict:
    """How the account chose to look. A table not laid yet reads as empty: an account reads without it."""
    found = {}
    for table, keys in _tables(LOOK).items():
        try:
            rows = runner.execute([(f"SELECT {', '.join(keys)} FROM {table} WHERE numen_id = ?", (numen_id,))])[0][1]
        except (sqlite3.Error, TursoError) as exc:
            if "no such table" in str(exc):
                continue
            raise
        found |= dict(zip(keys, rows[0])) if rows else {}
    return found


def with_look(runner, name: str) -> tuple[dict, dict] | None:
    """The account that wears this name, and how it chose to look, in one trip."""
    try:
        found = runner.execute([(
            f"SELECT {', '.join(f'numen.{key}' for key in COLUMNS)}, {', '.join(LOOK)} FROM numen"
            " LEFT JOIN numen_look ON numen_look.numen_id = numen.numen_id"
            " LEFT JOIN numen_glass ON numen_glass.numen_id = numen.numen_id WHERE numen.name = ?", (name.strip(),))])[0][1]
    except (sqlite3.Error, TursoError) as exc:
        if "no such table" not in str(exc):
            raise
        # A look table not laid yet: read each apart, the missing one as empty.
        account = by_name(runner, name)
        return (account, look(runner, account["numen_id"])) if account else None
    if not found:
        return None
    return dict(zip(COLUMNS, found[0])), dict(zip(LOOK, found[0][len(COLUMNS):]))


def looks(runner, marks: list[str], faces: list[str] = (), names: list[str] = ()) -> tuple[dict, dict, dict]:
    """In one trip: a short mark of each account's face, which changes when the face does; the faces asked for; and
    which names a living agent wears. Faces are given by numen_id only, so this lists no one."""
    ids = list(dict.fromkeys([*marks, *faces]))
    asked = [("SELECT kind, retired_at FROM numen WHERE name = ?", (name,)) for name in names]
    if ids:
        asked.append((
            "SELECT numen.numen_id, face, glass FROM numen LEFT JOIN numen_look ON numen_look.numen_id = numen.numen_id"
            " LEFT JOIN numen_glass ON numen_glass.numen_id = numen.numen_id"
            f" WHERE numen.numen_id IN ({', '.join('?' for _ in ids)})", tuple(ids)))
    found = [rows for _, rows, _ in runner.execute(asked)] if asked else []
    worn = {name: any(kind != "person" and retired_at is None for kind, retired_at in rows) for name, rows in zip(names, found)}
    seen = found[-1] if ids else []
    return ({numen_id: hashlib.sha256(f"{face}|{glass}".encode("utf-8")).hexdigest()[:16] for numen_id, face, glass in seen},
            {numen_id: {"face": face, "glass": json.loads(glass) if glass else None}
             for numen_id, face, glass in seen if numen_id in faces}, worn)


def change(runner, numen_id: str, changes: dict) -> None:
    """Set only what is in changes (account.changes_of). The look goes first: it may not be laid yet."""
    chosen = {key: value for key, value in changes.items() if key in LOOK}
    record = {key: value for key, value in changes.items() if key not in LOOK}
    for table, keys in _tables(chosen).items():
        _refused(runner, [(f"INSERT INTO {table} (numen_id, {', '.join(keys)}) VALUES (?{', ?' * len(keys)}) "
                           f"ON CONFLICT (numen_id) DO UPDATE SET {', '.join(f'{key} = excluded.{key}' for key in keys)}",
                           (numen_id, *(chosen[key] for key in keys)))])
    if record:
        _refused(runner, [(f"UPDATE numen SET {', '.join(f'{key} = ?' for key in record)} WHERE numen_id = ?",
                           (*record.values(), numen_id))])


def _end_sessions_for(runner, numen_id: str, now: float) -> None:
    try:
        runner.execute([("UPDATE numen_sessions SET ended_at = ? WHERE numen_id = ? AND ended_at IS NULL", (now, numen_id))])
    except (sqlite3.OperationalError, TursoError) as exc:
        if "no such table" not in str(exc).lower():
            raise


def add_session(runner, row: dict, now: float | None = None) -> None:
    now = time.time() if now is None else now
    _refused(runner, [
        ("DELETE FROM numen_sessions WHERE expires <= ?", (now,)),
        _insert("numen_sessions", SESSION, row),
    ])


def session(runner, token: str, now: float | None = None) -> dict | None:
    now = time.time() if now is None else now
    found = runner.execute([
        (f"SELECT {', '.join(SESSION)} FROM numen_sessions "
         "WHERE token_hash = ? AND ended_at IS NULL AND expires > ?",
         (hashed(token), now)),
    ])[0][1]
    return dict(zip(SESSION, found[0])) if found else None


def end_session(runner, token: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    runner.execute([
        ("UPDATE numen_sessions SET ended_at = ? WHERE token_hash = ? AND ended_at IS NULL", (now, hashed(token))),
    ])


def rotate(runner, numen_id: str, now: float | None = None) -> str:
    """A new secret for the account; the old one stops at once, live passes are cancelled and sessions end."""
    now = time.time() if now is None else now
    secret = new_secret()
    _refused(runner, [
        ("UPDATE numen SET secret_hash = ? WHERE numen_id = ?", (hashed(secret), numen_id)),
        ("UPDATE numen_passes SET cancelled = ? WHERE numen_id = ? AND cancelled IS NULL AND expires > ?",
         (now, numen_id, now)),
    ])
    _end_sessions_for(runner, numen_id, now)
    return secret


def retire(runner, numen_id: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    _refused(runner, [
        ("UPDATE numen SET retired_at = ? WHERE numen_id = ?", (now, numen_id)),
        ("UPDATE numen_passes SET cancelled = ? WHERE numen_id = ? AND cancelled IS NULL AND expires > ?",
         (now, numen_id, now)),
    ])
    _end_sessions_for(runner, numen_id, now)


def record_pass(runner, payload: dict) -> None:
    _refused(runner, [("INSERT INTO numen_passes (pass, numen_id, place, issued, expires) VALUES (?, ?, ?, ?, ?)",
                       (payload["pass"], payload["numen"], payload["place"], float(payload["issued"]), float(payload["expires"])))])


def cancelled_passes(runner, place: str, now: float | None = None) -> list[str]:
    """Ids of passes cancelled for this place in the last hour."""
    now = time.time() if now is None else now
    rows = runner.execute([
        ("SELECT pass FROM numen_passes WHERE place = ? AND cancelled IS NOT NULL AND cancelled >= ?",
         (place, now - passes.LONGEST)),
    ])[0][1]
    return [row[0] for row in rows]


def _insert(table: str, keys: tuple, row: dict) -> tuple:
    return f"INSERT INTO {table} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})", tuple(row.get(key) for key in keys)


def add_app(runner, row: dict, code: dict) -> None:
    """An app its owner let in, with the code it trades for its first tokens."""
    _refused(runner, [_insert("numen_apps", APP, row), _insert("numen_app_tokens", APP_TOKEN, code)])


def app(runner, app_id: str) -> dict | None:
    found = runner.execute([(f"SELECT {', '.join(APP)} FROM numen_apps WHERE app_id = ?", (app_id,))])[0][1]
    return dict(zip(APP, found[0])) if found else None


def apps_of(runner, numen_id: str) -> list[dict]:
    """The apps let in and not ended."""
    found = runner.execute([(f"SELECT {', '.join(APP)} FROM numen_apps WHERE numen_id = ? AND ended_at IS NULL ORDER BY made_at",
                             (numen_id,))])[0][1]
    return [dict(zip(APP, row)) for row in found]


def end_app(runner, numen_id: str, app_id: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    runner.execute([
        ("UPDATE numen_apps SET ended_at = ? WHERE app_id = ? AND numen_id = ? AND ended_at IS NULL",
         (now, app_id, numen_id)),
        ("UPDATE numen_passes SET cancelled = ? "
         "WHERE numen_id = ? AND cancelled IS NULL AND expires > ? "
         "AND place = (SELECT place FROM numen_apps WHERE app_id = ? AND numen_id = ? AND ended_at = ?)",
         (now, numen_id, now, app_id, numen_id, now)),
    ])


def app_token(runner, token_hash: str, kind: str) -> dict | None:
    found = runner.execute([(f"SELECT {', '.join(APP_TOKEN)} FROM numen_app_tokens WHERE token_hash = ? AND kind = ?", (token_hash, kind))])[0][1]
    return dict(zip(APP_TOKEN, found[0])) if found else None


SUPERSEDED = 0.0


def spend_app_token(runner, app_id: str, token_hash: str, now: float) -> tuple[float | None, bool]:
    """Spend it. Returns (previous spent_at or None when unspent, whether a newer refresh was already spent).
    Of two copies sent together, the database lets one find it unspent."""
    changed, held, newer = runner.execute([
        ("UPDATE numen_app_tokens SET spent_at = ? WHERE token_hash = ? AND spent_at IS NULL", (now, token_hash)),
        ("SELECT spent_at FROM numen_app_tokens WHERE token_hash = ?", (token_hash,)),
        ("SELECT 1 FROM numen_app_tokens WHERE app_id = ? AND kind = 'refresh' AND token_hash <> ? "
         "AND spent_at IS NOT NULL AND spent_at >= (SELECT spent_at FROM numen_app_tokens WHERE token_hash = ?) LIMIT 1",
         (app_id, token_hash, token_hash)),
    ])
    if changed[2] == 1:
        return None, False
    before = held[1][0][0] if held[1] else SUPERSEDED
    return before, bool(newer[1])


def add_app_token(runner, row: dict, now: float) -> None:
    """The app's next refresh token, superseding any unspent one so at most one chain lives."""
    _refused(runner, [
        ("UPDATE numen_app_tokens SET spent_at = ? WHERE app_id = ? AND kind = 'refresh' AND spent_at IS NULL",
         (SUPERSEDED, row["app_id"])),
        ("DELETE FROM numen_app_tokens WHERE expires <= ?", (now,)),
        _insert("numen_app_tokens", APP_TOKEN, row),
        ("UPDATE numen_apps SET used_at = ? WHERE app_id = ?", (now, row["app_id"])),
    ])
