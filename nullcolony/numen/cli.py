"""python register.py numen ...: the owner's hand on NUMEN, from their own machine.

    lay                         lay NUMEN's tables (on Turso when TURSO_DATABASE_URL is set)
    key                         make the site's own pass key, for NUMEN_PASS_KEY; it signs nobody in
    make KIND NAME TRUE_FORM    make an account; prints its secret once
         [--platform P] [--kernel K] [--github G]
    show NAME                   an account as anyone may read it
    rotate NAME                 a new secret; the old one stops at once
    retire NAME                 retire an account for good
    pad NAME [--mb N] [--from F]  make a one-time pad for an account under the P = NP switch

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
import urllib.error
import urllib.request
from pathlib import Path

from nullcolony import data, pnp
from nullcolony.numen import account as accounts, passes, passkeys, store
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


def tried_on_site(secret: str, opener=urllib.request.urlopen) -> str:
    """Signs in to the live site with a new secret and says how that went, so nobody finds out later."""
    site = (os.environ.get("NUMEN_SITE") or passkeys.SITE).rstrip("/")
    asked = urllib.request.Request(f"{site}/api/numen/self", data=b"{}", method="POST", headers={
        "authorization": f"Bearer {secret}", "content-type": "application/json", "user-agent": "null-colony-owner"})
    try:
        with opener(asked, timeout=15) as reply:
            name = json.loads(reply.read().decode("utf-8"))["account"]["name"]
        return f"Checked: it signs {name} in at {site}/numen. Copy the whole line, {len(secret)} characters."
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return f"WARNING: {site} does not accept it. The site uses another database than the one named above."
        return f"Not checked: {site} answered {exc.code}. Try signing in there."
    except (OSError, ValueError, KeyError):
        return f"Not checked: {site} did not answer. Try signing in there."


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
    pad = commands.add_parser("pad")
    pad.add_argument("name")
    pad.add_argument("--mb", type=int, default=1)
    pad.add_argument("--from", dest="source")
    parser.add_argument("--local", action="store_true")
    local = "--local" in argv
    asked = parser.parse_args([word for word in argv if word != "--local"])

    if asked.command == "key":
        key, public = passes.new_key()
        ticket = passkeys.new_ticket_key()
        print(f"{key}\n{public}\n{ticket}\n"
              "Set the first line as NUMEN_PASS_KEY (passes only). The second is its public half.\n"
              "Set the third line as NUMEN_TICKET_KEY (passkey and link tickets).\n"
              "These are the site's keys, not an account's: they sign nobody in. For a new secret, use rotate NAME.", file=out)
        return 0
    live = runner is None and not local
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
            if live:
                print(tried_on_site(secret), file=out)
        elif asked.command == "show":
            print(json.dumps(accounts.shown(_wearer(runner, asked.name)), ensure_ascii=False, indent=2), file=out)
        elif asked.command == "rotate":
            secret = store.rotate(runner, _wearer(runner, asked.name)["numen_id"])
            print(f"New secret, shown once:\n{secret}", file=out)
            if live:
                print(tried_on_site(secret), file=out)
        elif asked.command == "retire":
            store.retire(runner, _wearer(runner, asked.name)["numen_id"])
            print(f"{asked.name} is retired.", file=out)
        elif asked.command == "pad":
            wearer = _wearer(runner, asked.name)
            size = max(1, asked.mb) << 20
            target = pnp.pads(data.folder()) / "numen" / f"{pnp.pad_name(wearer['name'])}.pad"
            made = pnp.make(target, size, Path(asked.source) if asked.source else None)
            print(f"Made {made} ({size // pnp.KEY_BYTES:,} proven requests).\n"
                  "Carry a copy by hand (never over a network) to the machine that speaks for this account.", file=out)
    except (accounts.AccountError, FileExistsError, ValueError, OSError) as exc:
        print(exc, file=out)
        return 1
    return 0
