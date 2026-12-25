"""python register.py numen ...: the owner's hand on NUMEN, from their own machine.

    lay                         lay NUMEN's tables (on Turso when TURSO_DATABASE_URL is set)
    key                         make a pass key: set its first line as NUMEN_PASS_KEY
    make KIND NAME TRUE_FORM    make an account; prints its secret once
         [--platform P] [--kernel K] [--github G]
    show NAME                   an account as anyone may read it
    rotate NAME                 a new secret; the old one stops at once
    retire NAME                 retire an account for good

Each command says which database it is about to change. On Turso, lay and make change the live one.
"""

from __future__ import annotations

import argparse
import json
import sys

from nullcolony import data
from nullcolony.numen import account as accounts, passes, store
from nullcolony.register.ledger import TursoLedger, chosen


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
    asked = parser.parse_args(argv)

    if asked.command == "key":
        key, public = passes.new_key()
        print(f"{key}\n{public}\nSet the first line as NUMEN_PASS_KEY. The second is its public half.", file=out)
        return 0
    runner = runner or chosen(data.path("register.json"))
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
