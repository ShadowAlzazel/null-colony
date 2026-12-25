"""Where kept files live. Set NULLCOLONY_DATA to keep them outside the code, so a redeploy cannot touch them.

Without it they stay in nullcolony/. A new folder starts empty.
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


def folder() -> Path:
    chosen = os.environ.get("NULLCOLONY_DATA")
    return Path(chosen).expanduser().resolve() if chosen else PACKAGE


def path(name: str) -> Path:
    return folder() / name
