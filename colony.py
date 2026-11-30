"""Run the whole colony: the register, the hotel, the office and the exchange, in one terminal.

From the repo root:

    python colony.py                  check, then run all three
    python colony.py --check          only check
    python colony.py --only hotel,exchange
    python colony.py --move-data      copy the kept files from nullcolony/ into NULLCOLONY_DATA, once

Each building's lines are marked with its name. A building that stops is started again, waiting
longer each time it stops quickly. Ctrl+C stops them all. The office always starts sealed: after
any start or restart, open its gate on this machine.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from nullcolony import config, data, pnp, preflight

ROOT = Path(__file__).resolve().parent
SCRIPTS = {"register": "register.py", "hotel": "serve.py", "office": "office.py", "exchange": "exchange.py",
           "workshop": "workshop.py"}
# What starts when nothing says otherwise. A workshop starts only when named: --only, or [colony] only.
ORDER = ["register", "hotel", "office", "exchange"]


def environment(buildings: list[str]) -> dict:
    """When the colony runs together, the buildings find the register and each other on this machine."""
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    if "register" in buildings:
        # The register on this machine is added to any set already: the cloud first, this copy as its fallback.
        here = f"http://127.0.0.1:{preflight.port('register')}"
        listed = [part.strip() for part in env.get("REGISTER_URL", "").split(",") if part.strip()]
        env["REGISTER_URL"] = ",".join(listed + ([here] if here not in listed else []))
    env.setdefault("HOTEL_REACH", f"http://127.0.0.1:{preflight.port('hotel')}")
    return env


def relay(name: str, stream) -> None:
    for line in iter(stream.readline, ""):
        print(f"[{name}] {line.rstrip()}", flush=True)


class Building:
    def __init__(self, name: str, env: dict):
        self.name = name
        self.env = env
        self.process: subprocess.Popen | None = None
        self.started = 0.0
        self.wait = 2

    def start(self) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-u", str(ROOT / SCRIPTS[self.name])],
            cwd=ROOT, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace",
        )
        self.started = time.monotonic()
        threading.Thread(target=relay, args=(self.name, self.process.stdout), daemon=True).start()

    def watch(self) -> None:
        """Start a stopped building again. One that keeps falling over waits longer each time."""
        if self.process is None or self.process.poll() is None:
            return
        code = self.process.returncode
        if time.monotonic() - self.started > 60:
            self.wait = 2
        print(f"[colony] {self.name} stopped (exit {code}). Starting it again in {self.wait}s.", flush=True)
        time.sleep(self.wait)
        self.wait = min(self.wait * 2, 60)
        self.start()

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()


def stop_on_signals() -> None:
    """Stop the colony on any request to stop, not only Ctrl+C: kill, a service manager, or Windows
    closing the console. Otherwise the buildings would be left running without their launcher."""
    def stop(_signum, _frame):
        raise KeyboardInterrupt

    for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stop)


def make_pad(address: str, megabytes: int, source: str | None = None) -> int:
    """The keeper makes a pad, on the register's machine, for a building that checks in from elsewhere."""
    name = pnp.pad_name(address)
    target = pnp.pads(data.folder()) / "register" / f"{name}.pad"
    try:
        pnp.make(target, max(1, megabytes) << 20, Path(source) if source else None)
    except (FileExistsError, OSError, ValueError) as exc:
        print(exc, flush=True)
        return 1
    print(f"Made {target}: {max(1, megabytes)} MB, enough for {(max(1, megabytes) << 20) // pnp.KEY_BYTES:,} proven changes.", flush=True)
    print("Copy it by hand, never over a network: on a USB stick, to the building's machine, as", flush=True)
    print("    <its data folder>/pads/<this register's host name>.pad   (for example pads/home.nullcolony.net.pad)", flush=True)
    print("Copy only the .pad file. Each side keeps its own mark of what it has used.", flush=True)
    print(f"The building must check in as {name}: its name, or the address it was given before.", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the null-colony register, hotel, office and exchange together.")
    parser.add_argument("--check", action="store_true", help="only check that everything is ready")
    parser.add_argument("--only", default="", help="comma-separated: register, hotel, office, exchange, workshop")
    parser.add_argument("--move-data", action="store_true", help="copy kept files from nullcolony/ into NULLCOLONY_DATA")
    parser.add_argument("--pad", metavar="ADDRESS",
                        help="make a one-time pad for a building elsewhere, for the P = NP switch, then carry it there by hand")
    parser.add_argument("--pad-mb", type=int, default=1, help="the pad's size in megabytes (32 bytes per proven change)")
    parser.add_argument("--pad-from", metavar="SOURCE", help="take the pad's bytes from a hardware random device or file")
    args = parser.parse_args()
    # colony.toml first: every building started from here inherits what it sets. The environment wins.
    try:
        taken = config.apply()
    except (config.ConfigError, ValueError) as exc:
        print(exc, flush=True)
        return 1
    if taken:
        print(f"From {config.where().name}: {', '.join(taken)}.", flush=True)
    if args.pad:
        return make_pad(args.pad, args.pad_mb, args.pad_from)
    if args.move_data:
        try:
            moved = data.move()
        except ValueError as exc:
            print(exc, flush=True)
            return 1
        print(f"Copied {', '.join(moved) or 'nothing'} into {data.folder()}. The originals are still in nullcolony/.", flush=True)
        return 0
    chosen = [name.strip() for name in args.only.split(",") if name.strip()] or config.only() or ORDER
    unknown = [name for name in chosen if name not in SCRIPTS]
    if unknown:
        parser.error(f"unknown building: {', '.join(unknown)}")
    chosen = [name for name in SCRIPTS if name in chosen]  # in starting order; a workshop last

    print("Checking the colony:", flush=True)
    ready = preflight.report(chosen)
    if args.check:
        return 0 if ready else 1
    if not ready:
        print("Not starting. Fix what is marked NO, then run again.", flush=True)
        return 1

    stop_on_signals()
    env = environment(chosen)
    print(f"Starting {', '.join(chosen)}. Buildings check in at {env.get('REGISTER_URL', 'https://nullcolony.net')}.", flush=True)
    buildings = [Building(name, env) for name in chosen]
    for building in buildings:
        building.start()
        time.sleep(1)
    try:
        while True:
            for building in buildings:
                building.watch()
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[colony] Stopping.", flush=True)
    finally:
        for building in reversed(buildings):
            building.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
