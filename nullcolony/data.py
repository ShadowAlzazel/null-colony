"""Where kept files live. Set NULLCOLONY_DATA to keep them outside the code, so a redeploy cannot touch them.

Without it they stay in nullcolony/, as before. The first start with a new folder copies the old files over,
once. After that the folder is its own.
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


KEPT = ("hotel.json", "state.json", "register.json", "office.json", "office.vault")
MOVED = ".moved"


def path(name: str) -> Path:
    """A kept file. The first time a new folder is used, the old files are copied in, once."""
    home = folder()
    if home != PACKAGE:
        with _lock:
            if not (home / MOVED).exists():
                home.mkdir(parents=True, exist_ok=True)
                for kept in KEPT:
                    if (PACKAGE / kept).exists() and not (home / kept).exists():
                        shutil.copy2(PACKAGE / kept, home / kept)
                (home / MOVED).write_text(f"Copied from {PACKAGE}\n", encoding="utf-8")
    return home / name


def write_json(target: Path, payload, indent: int | None = None) -> None:
    """Write whole or not at all. A reader never sees half a file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = target.with_name(f"{target.name}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(payload, indent=indent), encoding="utf-8")
        tmp.replace(target)
