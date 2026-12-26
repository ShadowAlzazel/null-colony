"""Is this copy of the glass library the one null-colony made? Copy the folder whole; never edit a copy.

    python check.py                  every file matches MANIFEST, and nothing is missing or extra
    python check.py --against DIR    this copy matches another, such as a null-colony checkout's glass/
    python check.py --write          null-colony only: record the files as they now are
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "MANIFEST"


def files(folder: Path) -> dict[str, str]:
    return {
        path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.rglob("*"))
        if path.is_file() and path.name != "MANIFEST" and "__pycache__" not in path.parts
    }


def recorded() -> dict[str, str]:
    lines = MANIFEST.read_text(encoding="utf-8").splitlines() if MANIFEST.exists() else []
    return {name: digest for digest, name in (line.split("  ", 1) for line in lines if line.strip())}


def drift(have: dict[str, str], want: dict[str, str]) -> list[str]:
    return ([f"changed: {name}" for name in want if name in have and have[name] != want[name]]
            + [f"missing: {name}" for name in want if name not in have]
            + [f"extra: {name}" for name in have if name not in want])


def main(args: list[str]) -> int:
    if args == ["--write"]:
        MANIFEST.write_text("".join(f"{digest}  {name}\n" for name, digest in files(HERE).items()), encoding="utf-8")
        return 0
    if len(args) == 2 and args[0] == "--against":
        problems = drift(files(HERE), files(Path(args[1])))
    elif not args:
        problems = drift(files(HERE), recorded())
    else:
        print(__doc__)
        return 2
    for problem in problems:
        print(f"glass {problem}")
    print("glass: PASS" if not problems else "glass: FAIL. Copy glass/ again from null-colony, or change it there first.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
