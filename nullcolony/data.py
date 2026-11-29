"""Where kept files live. Set NULLCOLONY_DATA to keep them outside the code, so a redeploy cannot touch them.

Without it they stay in nullcolony/, as before. A new folder starts empty: a second hotel given its own
folder is a new hotel, never a copy of the first. To move existing files into a folder, run
python colony.py --move-data, which copies them once and refuses if the folder already holds any.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent

_lock = threading.Lock()


def folder() -> Path:
    chosen = os.environ.get("NULLCOLONY_DATA")
    return Path(chosen).expanduser().resolve() if chosen else PACKAGE


KEPT = ("hotel.json", "state.json", "register.json", "register.db", "office.json", "office.vault", "exchange.json", "exchange_state.json")


def path(name: str) -> Path:
    return folder() / name


def move() -> list[str]:
    """Copy the kept files from nullcolony/ into the chosen folder. Only into a folder that holds none."""
    home = folder()
    if home == PACKAGE:
        raise ValueError("Set NULLCOLONY_DATA to the folder to move the files into.")
    present = [kept for kept in KEPT if (home / kept).exists()]
    if present:
        raise ValueError(f"{home} already holds {', '.join(present)}. Nothing was copied.")
    home.mkdir(parents=True, exist_ok=True)
    moved = []
    for kept in KEPT:
        if (PACKAGE / kept).exists():
            shutil.copy2(PACKAGE / kept, home / kept)
            moved.append(kept)
    return moved


def write_json(target: Path, payload, indent: int | None = None) -> None:
    """Write whole or not at all. A reader never sees half a file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = target.with_name(f"{target.name}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        tmp.replace(target)
