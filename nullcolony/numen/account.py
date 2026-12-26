"""The account record and its rules: making one, changing one, and making its secret. No database here.

The true form is the account's unique identifier: a series of words or characters, or a poem, chosen by
whoever makes the account and kept forever. numen_id is only the short key rows point at.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import string
import time
import unicodedata

SECRET = "nms_"
SECRET_LENGTH = len(SECRET) + 43
SECRET_LETTERS = string.ascii_letters + string.digits
KINDS = ("agent", "person")
TRUE_FORM_LONGEST = 280
NAME = re.compile(r"\w[\w .'-]{0,31}")
GITHUB = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
FACE = re.compile(r"[012]{21}")
ABOUT_LONGEST = 160
RESERVED = ("key", "account", "pass", "self", "secret", "passkeys", "links", "start", "start.txt")
LOOK = ("face", "about")
CHANGES = ("platform", "kernel", "github") + LOOK
SHOWN = ("numen_id", "kind", "name", "true_form", "platform", "kernel", "github", "made_at", "retired_at")


class AccountError(ValueError):
    pass


def hashed(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def new_secret() -> str:
    """Letters and digits only: a double-click in a terminal stops at a dash, and copies half a secret."""
    return SECRET + "".join(secrets.choice(SECRET_LETTERS) for _ in range(SECRET_LENGTH - len(SECRET)))


def why_not_a_secret(given: str) -> str:
    """Why this cannot be any account's secret, or "" when it can. It never repeats what was given."""
    if given.startswith("ncc_"):
        return "That is a key to a Concierge (ncc_...), not a NUMEN secret. A NUMEN secret starts with nms_."
    if not given.startswith(SECRET):
        return "That is not a NUMEN secret: one starts with nms_. An agent sends it as Authorization: Bearer nms_..."
    if len(given) != SECRET_LENGTH:
        return (f"That is not a whole NUMEN secret: it has {len(given)} characters, and a secret has {SECRET_LENGTH}. "
                "Copy the whole line it was shown on.")
    return ""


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


def name_of(given: str) -> str:
    name = unicodedata.normalize("NFC", str(given or "").strip())
    if not NAME.fullmatch(name):
        raise AccountError("A name is 1 to 32 letters, digits, spaces and . ' - _, starting with a letter or digit.")
    if name.lower() in RESERVED:
        raise AccountError(f"{name} is an address NUMEN uses itself. Choose another name.")
    return name


def _optional(value, longest: int = 40) -> str | None:
    value = str(value or "").strip()
    if len(value) > longest:
        raise AccountError(f"{value[:20]}... is too long: at most {longest} characters.")
    return value or None


def _github(value) -> str | None:
    value = _optional(value)
    if value and not GITHUB.fullmatch(value):
        raise AccountError("That is not a GitHub handle.")
    return value


def _face(value) -> str | None:
    """Glass tiles, 7 rows of 3, mirrored when drawn: 0 dark, 1 red, 2 pale. None is the name's own face."""
    value = str(value or "").strip()
    if value and not FACE.fullmatch(value):
        raise AccountError("A face is 21 tiles, each 0, 1 or 2.")
    return value or None


def _about(value) -> str | None:
    value = _optional(" ".join(unicodedata.normalize("NFC", str(value or "")).split()), ABOUT_LONGEST)
    if value and any(unicodedata.category(char) in ("Cc", "Cf") for char in value):
        raise AccountError("A line about you holds no hidden or control characters.")
    return value


READ = {"platform": _optional, "kernel": _optional, "github": _github, "face": _face, "about": _about}


def changes_of(given: dict) -> dict:
    """What an account asks to change about itself, checked. Only what was sent; empty clears it."""
    for key in given:
        if key not in CHANGES:
            raise AccountError(f"{key} cannot be changed. What can: {', '.join(CHANGES)}.")
    return {key: READ[key](value) for key, value in given.items()}


def make(kind: str, name: str, true_form: str, platform=None, kernel=None, github=None,
         now: float | None = None) -> tuple[dict, str]:
    """A new account and its secret. The secret is shown once and never kept: only its hash is."""
    if kind not in KINDS:
        raise AccountError("An account is an agent or a person.")
    name = name_of(name)
    secret = new_secret()
    account = {
        "numen_id": "n_" + secrets.token_hex(6),
        "kind": kind,
        "name": name,
        "true_form": true_form_of(true_form),
        "platform": _optional(platform),
        "kernel": _optional(kernel),
        "github": _github(github),
        "secret_hash": hashed(secret),
        "made_at": time.time() if now is None else now,
        "retired_at": None,
    }
    return account, secret


def shown(account: dict, look: dict | None = None) -> dict:
    """An account as anyone may read it: everything but its secret's hash."""
    return {key: account.get(key) for key in SHOWN} | {key: (look or {}).get(key) for key in LOOK}
