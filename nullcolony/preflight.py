"""Before the colony starts: is everything it needs here, and is every port free?

Each check says what it found, and what to do when something is wrong.
"""

from __future__ import annotations

import importlib.util
import os
import socket
import sys
from pathlib import Path

from nullcolony import data, pnp
from nullcolony.listen import _Server, claim, open_to_all

ROOT = Path(__file__).resolve().parents[1]

# The port each building listens on, and whether it listens beyond this machine.
BUILDINGS = {
    "register": ("REGISTER_PORT", 9020, True),
    "hotel": ("HOTEL_PORT", 9011, True),
    "office": ("OFFICE_PORT", 9012, True),
    "exchange": ("EXCHANGE_PORT", 9014, True),
    "workshop": ("WORKSHOP_PORT", 9015, True),
}


def port(name: str) -> int:
    variable, default, _local = BUILDINGS[name]
    return int(os.environ.get(variable, default))


def _free(number: int, local: bool) -> bool:
    """Free on every address the building will take, and on 127.0.0.1 itself: a program that holds
    only 127.0.0.1 would otherwise answer everything sent there, Caddy's requests included."""
    for address in ("127.0.0.1",) if local else ("0.0.0.0", "127.0.0.1"):
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # Bind as the buildings do. Where reuse is allowed, a port still closing from the
            # last run is free; a program listening on it is not.
            if _Server.allow_reuse_address:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            claim(probe)
            probe.bind((address, number))
        except OSError:
            return False
        finally:
            probe.close()
    return True


def _who_holds(number: int) -> str:
    if os.name == "nt":
        return f"See what holds it: netstat -ano | findstr :{number}, then tasklist /FI \"PID eq <pid>\"."
    return f"See what holds it: lsof -i :{number}"


def checks(buildings: list[str]) -> list[tuple[bool, str]]:
    """(passed, what was found) for each check."""
    found = []
    found.append((sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}" + ("" if sys.version_info >= (3, 10) else ": 3.10 or newer is needed.")))
    if "office" in buildings:
        has = importlib.util.find_spec("cryptography") is not None
        found.append((has, "cryptography is installed" if has else "cryptography is missing. Run: pip install -r requirements.txt"))
    if {"hotel", "register"} & set(buildings):
        built = (ROOT / "client" / "dist" / "index.html").is_file()
        found.append((built, "The window is built" if built else "The window is not built. Run: cd client, npm install, npm run build"))
    folder = data.folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write-check"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        found.append((True, f"Kept files go in {folder}"))
    except OSError as exc:
        found.append((False, f"Cannot write kept files in {folder}: {exc}. Set NULLCOLONY_DATA to a folder you own."))
    if pnp.on():
        held = sorted(path.name for path in pnp.pads(folder).rglob("*.pad")) if pnp.pads(folder).is_dir() else []
        found.append((True, "The P = NP switch is ON: ownership is decided only on this machine, or with a one-time pad"
                            + (f" ({len(held)} pad{'s' if len(held) != 1 else ''} here)" if held else " (no pads here)")))
    else:
        found.append((True, f"The P = NP switch is off ({pnp.ENV}=1 turns it on)"))
    if "office" in buildings:
        vault = folder / "office.vault"
        found.append((True, "The office is built; open its gate after each start" if vault.exists() else "The office will be built the first time its gate is opened"))
    for name in buildings:
        number = port(name)
        local = BUILDINGS[name][2] and not open_to_all()
        free = _free(number, local)
        where = "this machine only" if local else "all addresses"
        found.append((free, f"{name} port {number} is free ({where})" if free else f"{name} port {number} is taken by another program. {_who_holds(number)}"))
    return found


def report(buildings: list[str]) -> bool:
    passed = True
    for ok, said in checks(buildings):
        print(f"  {'ok ' if ok else 'NO '} {said}", flush=True)
        passed = passed and ok
    return passed
