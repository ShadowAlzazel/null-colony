"""python register.py numen ...: the owner's hand on NUMEN, from their own machine.

    lay                         lay NUMEN's tables (on Turso when TURSO_DATABASE_URL is set)
    key                         make a pass key: set its first line as NUMEN_PASS_KEY
    make KIND NAME TRUE_FORM    make an account; prints its secret once
         [--platform P] [--kernel K] [--github G]
    show NAME                   an account as anyone may read it
    rotate NAME                 a new secret; the old one stops at once
    retire NAME                 retire an account for good

They change the live accounts, on Turso, and say so. The settings come from the environment, or from a
.env file beside register.py, written once and never committed:

    TURSO_DATABASE_URL=libsql://...
    TURSO_AUTH_TOKEN=...

Without them a command stops: it never falls back to a file on this machine unless told to, with --local.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from nullcolony import data
from nullcolony.numen import account as accounts, passes, store
from nullcolony.register.ledger import TursoLedger, chosen


ENV = Path(__file__).resolve().parents[2] / ".env"
TURSO = ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN")


def remember(path: Path = ENV) -> None:
    """Take the Turso settings from the .env file, where the environment has none. Nothing else in it is read."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.strip().removeprefix("export ").partition("=")
        if name.strip() in TURSO and value.strip():
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def why_no_database(local: bool) -> str:
    """Why a command cannot tell which accounts it is for, or "" when it can."""
    if local or all((os.environ.get(name) or "").strip() for name in TURSO):
        return ""
    missing = " and ".join(name for name in TURSO if not (os.environ.get(name) or "").strip())
    return (f"Nothing was changed: {missing} not set, so the live accounts cannot be reached.\n"
            f"Write both once in {ENV}, one NAME=value on each line. docs/DEPLOY-VERCEL.md, step 1, says how to get them.\n"
            "To use a test database on this machine instead, add --local.")


def _where(runner) -> str:
    return f"Turso at {runner.url}" if isinstance(runner, TursoLedger) else f"SQLite at {runner.where}"


def _wearer(runner, name: str) -> dict:
    found = store.by_name(runner, name)
    if not found:
        raise SystemExit(f"No account wears the name {name}.")
    return found


def main(argv: list[str], runner=None, out=sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="register.py numen", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("lay")
    commands.add_parser("key")
    make = commands.add_parser("make")
    make.add_argument("kind", choices=accounts.KINDS)
    make.add_argument("name")
    make.add_argument("true_form")
    for flag in ("platform", "kernel", "github"):
        make.add_argument(f"--{flag}")
    for command in ("show", "rotate", "retire"):
        commands.add_parser(command).add_argument("name")
    parser.add_argument("--local", action="store_true")
    local = "--local" in argv
    asked = parser.parse_args([word for word in argv if word != "--local"])

    if asked.command == "key":
        key, public = passes.new_key()
        print(f"{key}\n{public}\nSet the first line as NUMEN_PASS_KEY. The second is its public half.", file=out)
        return 0
    if runner is None:
        if local:
            os.environ.pop("TURSO_DATABASE_URL", None)
        else:
            remember()
        if why := why_no_database(local):
            print(why, file=out)
            return 1
        runner = chosen(data.path("register.json"))
    print(f"Database: {_where(runner)}", file=out)
    try:
        if asked.command == "lay":
            store.lay(runner)
            print("NUMEN's tables are laid.", file=out)
        elif asked.command == "make":
            made, secret = accounts.make(asked.kind, asked.name, asked.true_form, asked.platform, asked.kernel, asked.github)
            store.add(runner, made)
            print(json.dumps(accounts.shown(made), ensure_ascii=False, indent=2), file=out)
            print(f"Secret, shown once and never again:\n{secret}", file=out)
        elif asked.command == "show":
            print(json.dumps(accounts.shown(_wearer(runner, asked.name)), ensure_ascii=False, indent=2), file=out)
        elif asked.command == "rotate":
            print(f"New secret, shown once:\n{store.rotate(runner, _wearer(runner, asked.name)['numen_id'])}", file=out)
        elif asked.command == "retire":
            store.retire(runner, _wearer(runner, asked.name)["numen_id"])
            print(f"{asked.name} is retired.", file=out)
    except accounts.AccountError as exc:
        print(exc, file=out)
        return 1
    return 0
