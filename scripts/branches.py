"""The four branches, the building branches, their roles, their rules, and what is waiting to go where.

    python scripts/branches.py status            the tracker, as Markdown (what the tracker issue shows)
    python scripts/branches.py check BASE HEAD   may a pull request from HEAD into BASE be merged?
    python scripts/branches.py buildings         the building branches, one per line

main is the root: everything comes from it. dev is where work happens, and goes into main. prod (the
website and register on Vercel) and colony (the buildings: their code and how each is deployed) are released from
main, and nothing flows back out of them. A building branch (fang-and-fox) is made from colony for one
building deployed on its own: it holds only that building's files, takes colony, and is never merged
back. Only git is used; GitHub Actions runs this with the history fetched (fetch-depth: 0).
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
    "colony": ("Deployed: the buildings. First Light, the office and the exchange on the keeper's machine; "
               "the shared code every building branch takes.",
               "The keeper releases it from main (Actions, Release, colony), then pulls and restarts the buildings. "
               "A release also carries colony into every building branch."),
}

# Building branches: one per building deployed on its own, such as in the cloud. Each is made from colony
# and holds only that building's own files (its deploy config, its profile). It takes colony, which a
# release to colony merges into it, and nothing is ever merged out of it.
BUILDINGS = {
    "fang-and-fox": ("The Fang and Fox Lemma Office: its Fly.io config and profile. Deployed to Fly.io from here.",
                     "Its keepers: ShadowAlzazel, Alo and Kumi. Takes colony; its own files change only here."),
}

# Where each branch may be merged from. Anything else is refused.
ALLOWED_FROM = {
    "prod": {"main"},
    "colony": {"main"},
    **{building: {"colony"} for building in BUILDINGS},
}
# Branches nothing may be merged from, except into each other's root.
DEPLOYED = {"prod", "colony"}

FLOWS = (("dev", "main"), ("main", "prod"), ("main", "colony"), *(("colony", building) for building in BUILDINGS))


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
    if base in BUILDINGS:
        if source in ALLOWED_FROM[base]:
            return True, f"colony into {base}: the shared code, into one building's branch."
        return False, (f"{base} is a building branch: it takes colony only. Change the shared code on dev; "
                       f"change {base}'s own files on {base} itself.")
    if source in BUILDINGS:
        return False, (f"Nothing is merged out of {source}: it holds one building's own files. Change the shared "
                       "code on dev, and it reaches every building through main and colony.")
    if base in ALLOWED_FROM and source not in ALLOWED_FROM[base]:
        first = "Merge dev into main" if source == "dev" else f"Merge {source} into dev, then dev into main"
        return False, f"{base} is released from main only. {first}, then release main to {base}."
    if source in DEPLOYED:
        return False, f"Nothing is merged out of {source}: it is deployed, and only ever receives main."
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
        "dev ──▶ main ──┬──▶ prod     website and register, on Vercel",
        "               └──▶ colony   the buildings: on the keeper's machine, and in the cloud",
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
            behind = {target: len(waiting("main", target)) for target in ("prod", "colony")}
            state = "; ".join(f"{count} change(s) not yet released to {target}" if count else f"{target} has all of it"
                              for target, count in behind.items())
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

    lines += ["", "## Building branches", "", "Made from `colony`, one per building deployed on its own. Each holds",
              "only that building's own files, takes `colony`, and is never merged back.", "",
              "| Branch | What it is | Responsible | Latest | State |", "| --- | --- | --- | --- | --- |"]
    for branch, (role, responsible) in BUILDINGS.items():
        if not exists(branch):
            lines.append(f"| `{branch}` | {role} | {responsible} | missing | Not made yet. |")
            continue
        sha, when, subject = head(branch)
        pending = waiting("colony", branch)
        own = waiting(branch, "colony")
        state = (f"{len(pending)} change(s) from colony to take" if pending else "Has all of colony") + \
                f"; {len(own)} commit(s) of its own"
        lines.append(f"| `{branch}` | {role} | {responsible} | `{sha}` {when}: {subject[:60]} | {state} |")

    lines += ["", "## Waiting"]
    for source, target in FLOWS:
        pending = waiting(source, target)
        lines += ["", f"### {source} → {target}: {len(pending) or 'nothing'}"]
        lines += [f"- `{entry[:7]}` {entry[8:][:90]}" for entry in pending[:15]]
        if len(pending) > 15:
            lines.append(f"- and {len(pending) - 15} more")
    for branch in sorted(DEPLOYED):
        stray = waiting(branch, "main")
        if stray:
            lines += ["", f"### ⚠ On {branch} but not on main: {len(stray)}",
                      f"These did not come from main. Bring them into dev, then main, so main stays the root."]
            lines += [f"- `{entry[:7]}` {entry[8:][:90]}" for entry in stray[:15]]

    lines += [
        "",
        "## Rules",
        "",
        "- `main` is the root. Work branches start from it; `dev` merges back into it by pull request.",
        "- `prod` and `colony` are released from `main` only, and nothing is merged out of them.",
        "- A building branch takes `colony` only, and nothing is merged out of it.",
        "- A pull request that breaks these is marked failed by the Branch rules check.",
        "",
        "## Releasing",
        "",
        "Actions → **Release** → Run workflow → choose `prod` or `colony`. It merges `main` into it and pushes.",
        "`prod`: Vercel deploys within a minute. `colony`: on the keeper's machine, stop the colony, `git pull`,",
        "`python colony.py`. A release to `colony` also merges it into every building branch, which then",
        "deploys from its own branch (`deploy/<provider>/`).",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "status":
        print(status(" ".join(argv[1:])), end="")
        return 0
    if argv == ["buildings"]:
        print("\n".join(BUILDINGS))
        return 0
    if len(argv) == 3 and argv[0] == "check":
        ok, said = check(argv[1], argv[2])
        print(said)
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
