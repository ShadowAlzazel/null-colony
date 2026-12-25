"""Is the colony up? Run from outside it, by GitHub Actions, every quarter of an hour.

    python scripts/watch.py          look, and print what is wrong
    python scripts/watch.py issue    the same, and keep one GitHub issue in step: open while something is wrong

A place is looked at three times before it counts as down. The issue says only what is written here and
a status number, never what a place answered: a page's words are not to be trusted in an issue.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

LOOKS, BETWEEN, TIMEOUT = 3, 20, 20
BACKUP_AGE = timedelta(days=2)
LABEL = "watch"

HOME = "https://home.nullcolony.net/b"
# What each place is called, and an address that answers 200 with JSON only when the place really works.
PLACES = {
    "The register and its database": "https://nullcolony.net/api/health",
    "NUMEN": "https://nullcolony.net/api/numen/key",
    "The Concierge and its database": "https://concierge.nullcolony.net/concierge/health",
    "First Light": f"{HOME}/hotel/api/state",
    "The Exchange": f"{HOME}/exchange/api/summary",
    "The Office": f"{HOME}/office/api/door",  # answers sealed or open; sealed is not down
}
WEBSITE = "https://nullcolony.net/"
BACKED_UP = "The Exchange"  # its summary says when the home machine last made a good backup


def ask(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "null-colony-watch", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read(1_000_000)


def look(url: str, page: bool = False) -> tuple[str, dict]:
    """What is wrong at an address, or "", and the JSON it gave."""
    try:
        said = ask(url)
        found = {} if page else json.loads(said)
    except urllib.error.HTTPError as exc:
        return f"answers {exc.code}", {}
    except (OSError, ValueError) as exc:
        return "answers something other than JSON" if isinstance(exc, ValueError) else "does not answer", {}
    return "", found if isinstance(found, dict) else {}


def backup_trouble(summary: dict, now: datetime) -> str:
    """Too old a backup. Nothing is said where backups were never set up."""
    try:
        made = datetime.fromisoformat(summary["backed_up"])
        return f"the last good one is from {made:%d %B, %H:%M} UTC" if now - made > BACKUP_AGE else ""
    except (KeyError, TypeError, ValueError):
        return ""


def trouble(sleep=time.sleep) -> dict[str, str]:
    """Each place that is down, and how. Only those still down at the last look."""
    waiting = {"The website": WEBSITE, **PLACES}
    down: dict[str, str] = {}
    stale = ""
    for number in range(LOOKS):
        if number:
            sleep(BETWEEN)
        down = {}
        for name, url in waiting.items():
            wrong, said = look(url, page=url == WEBSITE)
            if wrong:
                down[name] = wrong
            elif name == BACKED_UP:
                stale = backup_trouble(said, datetime.now(timezone.utc))
        waiting = {name: waiting[name] for name in down}
        if not down:
            break
    return {**down, **({"Backups": stale} if stale else {})}


def body(down: dict[str, str]) -> str:
    lines = [f"- **{name}**: {wrong}" for name, wrong in down.items()]
    return "\n".join([*lines, "", "This issue closes by itself once everything answers again. What to look at first is in docs/WATCH.md."])


def steps(down: dict[str, str], issue: dict | None) -> list[list[str]]:
    """The `gh issue` commands that bring the issue in step. None when nothing changed."""
    title = f"Not right: {', '.join(down)}"
    if not down:
        return [["close", str(issue["number"]), "--comment", "Everything answers again."]] if issue else []
    if not issue:
        return [["create", "--title", title, "--label", LABEL, "--body", body(down), "--assignee", "{owner}"]]
    if issue["title"] == title:
        return []
    number = str(issue["number"])
    return [["edit", number, "--title", title], ["comment", number, "--body", body(down)]]


def gh(*args: str, check: bool = True) -> str:
    return subprocess.run(["gh", *args], check=check, capture_output=True, text=True).stdout


def main() -> int:
    down = trouble()
    print(body(down) if down else "Everything answers.")
    if sys.argv[1:] == ["issue"]:
        gh("label", "create", LABEL, "--color", "b3261e", "--description", "Kept in step by the Watch workflow", check=False)
        found = json.loads(gh("issue", "list", "--label", LABEL, "--state", "open", "--limit", "1", "--json", "number,title"))
        owner = os.environ["GITHUB_REPOSITORY_OWNER"]
        for step in steps(down, found[0] if found else None):
            gh("issue", *(owner if word == "{owner}" else word for word in step))
    return 0


if __name__ == "__main__":
    sys.exit(main())
