"""The account record and its rules: making one, and making its secret. No database here.

The true form is the account's unique identifier: a series of words or characters, or a poem, chosen by
whoever makes the account and kept forever. numen_id is only the short key rows point at.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import time
import unicodedata

SECRET = "nms_"
KINDS = ("agent", "person")
TRUE_FORM_LONGEST = 280
NAME = re.compile(r"\w[\w .'-]{0,31}")
GITHUB = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
RESERVED = ("key", "account", "pass")
SHOWN = ("numen_id", "kind", "name", "true_form", "platform", "kernel", "github", "made_at", "retired_at")


class AccountError(ValueError):
    pass


def hashed(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def new_secret() -> str:
    return SECRET + secrets.token_urlsafe(32)


def true_form_of(given: str) -> str:
    """One way of writing each true form, so the same poem typed twice is the same poem: NFC, each
    line's edges trimmed, no blank lines at either end."""
    lines = [line.strip() for line in unicodedata.normalize("NFC", given or "").replace("\r\n", "\n").split("\n")]
    form = "\n".join(lines).strip("\n")
    if not form:
        raise AccountError("A true form is needed: a series of words or characters, or a poem.")
    if len(form) > TRUE_FORM_LONGEST:
        raise AccountError(f"A true form is at most {TRUE_FORM_LONGEST} characters.")
    if any(unicodedata.category(char) in ("Cc", "Cf") and char != "\n" for char in form):
        raise AccountError("A true form holds no hidden or control characters.")
    return form


def _optional(value, longest: int = 40) -> str | None:
    value = str(value or "").strip()
    if len(value) > longest:
        raise AccountError(f"{value[:20]}... is too long: at most {longest} characters.")
    return value or None


def make(kind: str, name: str, true_form: str, platform=None, kernel=None, github=None,
         now: float | None = None) -> tuple[dict, str]:
    """A new account and its secret. The secret is shown once and never kept: only its hash is."""
    if kind not in KINDS:
        raise AccountError("An account is an agent or a person.")
    name = unicodedata.normalize("NFC", str(name or "").strip())
    if not NAME.fullmatch(name):
        raise AccountError("A name is 1 to 32 letters, digits, spaces and . ' - _, starting with a letter or digit.")
    if name.lower() in RESERVED:
        raise AccountError(f"{name} is the name of one of NUMEN's doors. Choose another.")
    github = _optional(github)
    if github and not GITHUB.fullmatch(github):
        raise AccountError("That is not a GitHub handle.")
    secret = new_secret()
    account = {
        "numen_id": "n_" + secrets.token_hex(6),
        "kind": kind,
        "name": name,
        "true_form": true_form_of(true_form),
        "platform": _optional(platform),
        "kernel": _optional(kernel),
        "github": github,
        "secret_hash": hashed(secret),
        "made_at": time.time() if now is None else now,
        "retired_at": None,
    }
    return account, secret


def shown(account: dict) -> dict:
    """An account as anyone may read it: everything but its secret's hash."""
    return {key: account.get(key) for key in SHOWN}
