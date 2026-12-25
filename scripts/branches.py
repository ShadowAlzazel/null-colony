"""The branches, their roles, their rules, and what is waiting to go where.

    python scripts/branches.py status            the tracker, as Markdown (what the tracker issue shows)
    python scripts/branches.py check BASE HEAD   may a pull request from HEAD into BASE be merged?

main is the root: everything comes from it. dev is where work happens, and goes into main. prod (the
website and register on Vercel) is released from main, and nothing flows back out of it. colony and
fang-and-fox are frozen: buildings come from null-campus now, and these stay as they were. Only git is
used; GitHub Actions runs this with the history fetched (fetch-depth: 0).
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone

REMOTE = "origin"

BRANCHES = {
    "main": ("The root. Everything comes from it; what is here is ready.",
             "Merged from dev by pull request, once the tests pass."),
    "dev": ("Where work happens: by you, and by agents working on the code.",
            "Anyone working on the project. Merged into main when ready."),
    "prod": ("Deployed: the website and the register at nullcolony.net, by Vercel.",
             "The keeper releases it from main (Actions, Release, prod). Vercel deploys it."),
}

# Kept as they were, so an old copy can still be run. Nothing goes in and nothing comes out.
FROZEN = {
    "colony": "The buildings as they ran before null-campus.",
    "fang-and-fox": "The Fang and Fox Lemma Office: its Fly.io config and profile.",
}

FLOWS = (("dev", "main"), ("main", "prod"))


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()


def ref(branch: str) -> str:
    return f"{REMOTE}/{branch}"


def exists(branch: str) -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref(branch)], capture_output=True).returncode == 0


def waiting(source: str, target: str) -> list[str]:
    """Changes on source not yet on target: commits of real work, not the merges that carried them."""
    if not (exists(source) and exists(target)):
        return []
    found = git("log", "--no-merges", "--format=%h %s", f"{ref(target)}..{ref(source)}")
    return [line for line in found.splitlines() if line]


def fast_forwards(target: str) -> bool:
    """Can target simply move to main? Only if main already holds everything target holds."""
    return subprocess.run(["git", "merge-base", "--is-ancestor", ref(target), ref("main")]).returncode == 0


def head(branch: str) -> tuple[str, str, str]:
    sha, when, subject = git("log", "-1", "--format=%h%x1f%cs%x1f%s", ref(branch)).split("\x1f")
    return sha, when, subject


def check(base: str, source: str) -> tuple[bool, str]:
    """May a pull request from source into base be merged?"""
    for branch in (base, source):
        if branch in FROZEN:
            return False, f"{branch} is frozen: nothing goes in or out. Buildings are worked on in null-campus."
    if base == "prod" and source != "main":
        first = "Merge dev into main" if source == "dev" else f"Merge {source} into dev, then dev into main"
        return False, f"prod is released from main only. {first}, then release main to prod."
    if source == "prod":
        return False, "Nothing is merged out of prod: it is deployed, and only ever receives main."
    if base == "main" and source == "main":
        return False, "A branch cannot be merged into itself."
    return True, f"{source} into {base} follows the flow."


def status(event: str = "") -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Branch tracker",
        "",
        f"Kept up to date by GitHub Actions. Last updated {now}" + (f", after {event}." if event else "."),
        "",
        "```",
        "dev ──▶ main ──▶ prod     website and register, on Vercel",
        "```",
        "",
        "| Branch | Role | Responsible | Latest | State |",
        "| --- | --- | --- | --- | --- |",
    ]
    for branch, (role, responsible) in BRANCHES.items():
        if not exists(branch):
            lines.append(f"| `{branch}` | {role} | {responsible} | missing | **This branch does not exist.** |")
            continue
        sha, when, subject = head(branch)
        if branch == "dev":
            pending = waiting("dev", "main")
            state = f"{len(pending)} change(s) to merge into main" if pending else "Nothing new beyond main"
        elif branch == "main":
            behind = len(waiting("main", "prod"))
            state = f"{behind} change(s) not yet released to prod" if behind else "prod has all of it"
        else:
            pending = waiting("main", branch)
            stray = waiting(branch, "main")
            state = f"{len(pending)} change(s) from main waiting to release" if pending else "Up to date with main"
            if stray:
                state += f". **{len(stray)} change(s) here are not on main**: they did not come from main"
            elif not fast_forwards(branch):
                state += (". **Holds a merge commit main does not**, so Release cannot move it to main; move it "
                          "to main by hand once (docs/BRANCHES.md)")
        lines.append(f"| `{branch}` | {role} | {responsible} | `{sha}` {when}: {subject[:60]} | {state} |")

    lines += ["", "## Frozen", "", "Buildings are worked on in null-campus. These branches stay as they were.", "",
              "| Branch | What it is | Latest |", "| --- | --- | --- |"]
    for branch, role in FROZEN.items():
        if exists(branch):
            sha, when, subject = head(branch)
            lines.append(f"| `{branch}` | {role} | `{sha}` {when}: {subject[:60]} |")

    lines += ["", "## Waiting"]
    for source, target in FLOWS:
        pending = waiting(source, target)
        lines += ["", f"### {source} → {target}: {len(pending) or 'nothing'}"]
        lines += [f"- `{entry[:7]}` {entry[8:][:90]}" for entry in pending[:15]]
        if len(pending) > 15:
            lines.append(f"- and {len(pending) - 15} more")
    stray = waiting("prod", "main")
    if stray:
        lines += ["", f"### ⚠ On prod but not on main: {len(stray)}",
                  "These did not come from main. Bring them into dev, then main, so main stays the root."]
        lines += [f"- `{entry[:7]}` {entry[8:][:90]}" for entry in stray[:15]]

    lines += [
        "",
        "## Rules",
        "",
        "- `main` is the root. Work branches start from it; `dev` merges back into it by pull request.",
        "- `prod` is released from `main` only, and nothing is merged out of it.",
        "- `colony` and `fang-and-fox` are frozen: nothing goes in or out.",
        "- A pull request that breaks these is marked failed by the Branch rules check.",
        "",
        "## Releasing",
        "",
        "Actions → **Release** → Run workflow. It moves `prod` to `main`, and Vercel deploys within a minute.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "status":
        print(status(" ".join(argv[1:])), end="")
        return 0
    if len(argv) == 3 and argv[0] == "check":
        ok, said = check(argv[1], argv[2])
        print(said)
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
