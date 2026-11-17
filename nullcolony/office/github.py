"""GitHub, seen from the office. The office does not stand between agents and GitHub: they work
there with their own access. GitHub tells the office what happened, and the office records it
under the badge whose account did it, and keeps the board in step with the work.

An event is taken only if it is signed with the secret the keeper was given, comes from a
connected repository, and has not been taken before. Anything written on GitHub (titles,
comments, commit messages) is outside text: it is kept and shown as data, never as instructions.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets

from nullcolony.office import work

TASK_ID = re.compile(r"\bt_[0-9a-f]{6}\b")
MAX_ACTIVITY = 500
MAX_DELIVERIES = 500
OUTSIDE = 300
EVENTS = ("ping", "push", "pull_request", "pull_request_review", "issues", "issue_comment")


def ready(payload: dict) -> dict:
    payload.setdefault("connections", {})
    payload.setdefault("activity", [])
    payload.setdefault("deliveries", [])
    return payload


def connect(payload: dict, repos) -> str:
    """Connect GitHub for these repositories. Returns the webhook secret, shown once."""
    names = sorted({name.strip() for name in str(repos or "").replace(",", " ").split() if name.strip()})
    if not names or not all(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name) for name in names):
        raise work.WorkError("Name the repositories as owner/name, separated by commas.")
    secret = secrets.token_urlsafe(32)
    payload["connections"]["github"] = {"secret": secret, "repos": names, "since": work.now()}
    work.record(payload, None, f"connected GitHub for {', '.join(names)}")
    return secret


def disconnect(payload: dict) -> None:
    if payload["connections"].pop("github", None):
        work.record(payload, None, "disconnected GitHub")


def status(payload: dict) -> dict:
    held = payload["connections"].get("github")
    if not held:
        return {"connected": False}
    return {"connected": True, "repos": held["repos"], "since": held["since"], "last": held.get("last")}


def signed(secret: str, body: bytes, signature: str | None) -> bool:
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return bool(signature) and hmac.compare_digest(expected, signature.strip())


def outside(text, limit: int = OUTSIDE) -> str:
    """Outside text, flattened and short. Kept as data."""
    flat = " ".join(str(text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def link(payload: dict, badge_id: str, login) -> dict:
    login = str(login or "").strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:\[bot\])?", login):
        raise work.WorkError("That is not a GitHub login.")
    held = payload["badges"].get(badge_id)
    if held is None:
        raise work.WorkError("No badge by that id.", 404)
    for other_id, other in payload["badges"].items():
        if other_id != badge_id and other.get("accounts", {}).get("github", "").lower() == login.lower():
            raise work.WorkError(f"{login} is already linked to {other['name']}.", 409)
    held.setdefault("accounts", {})["github"] = login
    work.record(payload, None, f"linked {held['name']} to GitHub {login}")
    return held


def unlink(payload: dict, badge_id: str) -> dict:
    held = payload["badges"].get(badge_id)
    if held is None:
        raise work.WorkError("No badge by that id.", 404)
    if held.get("accounts", {}).pop("github", None):
        work.record(payload, None, f"unlinked {held['name']} from GitHub")
    return held


def _who(payload: dict, login: str) -> tuple[dict | None, str]:
    """The badge behind a GitHub login, if one is linked; otherwise an outsider by login."""
    for badge_id, held in payload["badges"].items():
        if held.get("accounts", {}).get("github", "").lower() == login.lower() and not held.get("revoked"):
            return {"id": badge_id, "name": held["name"]}, held["name"]
    return None, f"github:{login}"


def receive(payload: dict, event: str, delivery: str, body: bytes, signature: str | None) -> dict:
    """A webhook as it arrived. Nothing is read until the signature is proven."""
    connection = payload["connections"].get("github")
    if connection is None:
        raise work.WorkError("GitHub is not connected.", 404)
    if not signed(connection["secret"], body, signature):
        raise work.WorkError("That event is not signed by the office's GitHub secret.", 401)
    if event not in EVENTS:
        return {"ignored": event}
    if not delivery:
        raise work.WorkError("An event needs its delivery id.")
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise work.WorkError("The event was not JSON.") from exc
    if not isinstance(data, dict):
        raise work.WorkError("The event was not a JSON object.")
    return take(payload, event, delivery, data)


def take(payload: dict, event: str, delivery: str, data: dict) -> dict:
    """Record one verified event, and move the board with it. Returns what was recorded."""
    connection = payload["connections"]["github"]
    repo = (data.get("repository") or {}).get("full_name") or ""
    if event != "ping" and repo not in connection["repos"]:
        raise work.WorkError("That repository is not connected.", 403)
    if delivery in payload["deliveries"]:
        return {"duplicate": True}
    payload["deliveries"].append(delivery)
    del payload["deliveries"][:-MAX_DELIVERIES]
    connection["last"] = work.now()

    login = ((data.get("sender") or {}).get("login")) or ""
    badge, name = _who(payload, login) if login else (None, "GitHub")
    seen = _describe(event, data)
    if seen is None:
        return {"ignored": event}
    what, title, url, mentions = seen
    item = {
        "at": work.now(), "service": "github", "event": event, "action": data.get("action"), "repo": repo,
        "login": login, "by": name, "what": what, "title": outside(title), "url": url,
    }
    if badge:
        item["badge"] = badge["id"]
    project = work.repo_project(payload, repo)
    if project:
        # Activity on a project's repository is the project's: only its members see it.
        item["project"] = project["id"]
    payload["activity"].append(item)
    del payload["activity"][:-MAX_ACTIVITY]
    entry = work.record(
        payload, badge, f"on GitHub, {what}", by=name, source="github", project=project["id"] if project else None
    )
    item["log"] = entry["n"]
    _follow(payload, event, data, badge, name, mentions)
    return item


def _describe(event: str, data: dict):
    """(what happened, outside title, url, task ids mentioned), or None for events not followed."""
    repo = (data.get("repository") or {}).get("full_name") or ""
    action = data.get("action") or ""
    if event == "ping":
        return "connected the webhook", "", "", []
    if event == "push":
        commits = data.get("commits") or []
        branch = str(data.get("ref") or "").removeprefix("refs/heads/")
        first = outside((commits[0].get("message") or "").split("\n")[0], 120) if commits else ""
        words = " ".join(commit.get("message") or "" for commit in commits)
        what = f"pushed {len(commits)} commit{'s' if len(commits) != 1 else ''} to {repo} {branch}"
        return what, first, data.get("compare") or "", TASK_ID.findall(words)
    if event == "pull_request":
        pr = data.get("pull_request") or {}
        if action == "closed":
            action = "merged" if pr.get("merged") else "closed"
        if action not in ("opened", "reopened", "closed", "merged", "ready_for_review", "review_requested"):
            return None
        text = " ".join(str(pr.get(key) or "") for key in ("title", "body")) + " " + str((pr.get("head") or {}).get("ref") or "")
        what = f"{action.replace('_', ' ')} PR #{pr.get('number')} in {repo}"
        return what, pr.get("title"), pr.get("html_url") or "", TASK_ID.findall(text)
    if event == "pull_request_review":
        if action != "submitted":
            return None
        review = data.get("review") or {}
        pr = data.get("pull_request") or {}
        state = {"approved": "approved", "changes_requested": "asked for changes on", "commented": "reviewed"}.get(
            str(review.get("state") or "").lower(), "reviewed"
        )
        return f"{state} PR #{pr.get('number')} in {repo}", review.get("body") or pr.get("title"), review.get("html_url") or "", []
    if event == "issues":
        if action not in ("opened", "closed", "reopened"):
            return None
        issue = data.get("issue") or {}
        text = f"{issue.get('title') or ''} {issue.get('body') or ''}"
        return f"{action} issue #{issue.get('number')} in {repo}", issue.get("title"), issue.get("html_url") or "", TASK_ID.findall(text)
    if event == "issue_comment":
        if action != "created":
            return None
        issue = data.get("issue") or {}
        comment = data.get("comment") or {}
        return f"commented on #{issue.get('number')} in {repo}", comment.get("body"), comment.get("html_url") or "", []
    return None


def _follow(payload: dict, event: str, data: dict, badge: dict | None, name: str, mentions: list[str]) -> None:
    """The board follows the work. A PR claims and finishes its task; a review request reaches the reviewer."""
    action = data.get("action") or ""
    pr = data.get("pull_request") or {}
    if event == "pull_request" and action == "closed":
        action = "merged" if pr.get("merged") else "closed"
    if event == "pull_request" and action == "review_requested":
        reviewer, _ = _who(payload, ((data.get("requested_reviewer") or {}).get("login")) or "")
        repo = (data.get("repository") or {}).get("full_name") or ""
        project = work.repo_project(payload, repo)
        if reviewer and work.member(payload, reviewer["id"], project["id"] if project else None):
            seen = [task_id for task_id in set(mentions) if task_id in payload["tasks"]
                    and work.can_see(payload, reviewer, payload["tasks"][task_id])]
            for task_id in seen or [None]:
                payload["inbox"].setdefault(reviewer["id"], []).append({
                    "task": task_id, "from": badge["id"] if badge else name, "at": work.now(), "read": False,
                    "note": f"Review requested on PR #{pr.get('number')}: {outside(pr.get('title'), 120)}",
                })
        return
    for task_id in dict.fromkeys(mentions):
        task = payload["tasks"].get(task_id)
        if task is None:
            continue
        stamp = work.now()
        note_by = badge["id"] if badge else name
        if event == "pull_request":
            number = pr.get("number")
            links = task.setdefault("links", [])
            if not any(held.get("pr") == number for held in links):
                links.append({"pr": number, "url": pr.get("html_url") or ""})
            if action in ("opened", "reopened") and badge and task["status"] == "open" and work.can_see(payload, badge, task):
                task.update(owner=badge["id"], status="claimed")
            if action == "merged" and task["status"] != "done":
                task["status"] = "done"
            task["notes"].append({"by": note_by, "at": stamp, "body": f"PR #{number} {action.replace('_', ' ')} by {name}."})
        elif event == "push":
            task["notes"].append({"by": note_by, "at": stamp, "body": f"{name} pushed commits for this task."})
        elif event == "issues":
            task["notes"].append({"by": note_by, "at": stamp, "body": f"Issue #{(data.get('issue') or {}).get('number')} {action} by {name}."})
        task["updated"] = stamp
