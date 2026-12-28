"""Make a pass and check one. Plain functions, no database: this file is what a place follows.

    ncp1.<payload>.<signature>     base64url, no padding; the signature covers "ncp1.<payload>"

The pass key is Ed25519: npk_ and the private half, npkp_ and the public half, each base64url.
Under the P = NP switch no pass is believed.
"""

from __future__ import annotations

import base64
import json
import secrets
import time

from nullcolony import pnp

VERSION = "ncp1"
KEY, PUBLIC = "npk_", "npkp_"
LONGEST = 3600
SKEW = 60
VERBS = ("walk", "speak", "write")


class PassError(ValueError):
    pass


def _ed25519():
    from cryptography.hazmat.primitives.asymmetric import ed25519

    return ed25519


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _raw(prefix: str, text: str) -> bytes:
    text = (text or "").strip()
    if not text.startswith(prefix):
        raise PassError(f"That is not a pass key: it should start with {prefix}.")
    try:
        raw = _unb64(text[len(prefix):])
    except ValueError as exc:
        raise PassError("That pass key is not written right: copy it again, whole.") from exc
    if len(raw) != 32:
        raise PassError("That pass key is not written right: copy it again, whole.")
    return raw


def new_key() -> tuple[str, str]:
    """A new pass key and its public half."""
    private = _ed25519().Ed25519PrivateKey.generate()
    return KEY + _b64(private.private_bytes_raw()), PUBLIC + _b64(private.public_key().public_bytes_raw())


def public_of(key: str) -> str:
    private = _ed25519().Ed25519PrivateKey.from_private_bytes(_raw(KEY, key))
    return PUBLIC + _b64(private.public_key().public_bytes_raw())


def make(key: str, account: dict, place: str, may=VERBS, now: float | None = None, lasting: int = LONGEST) -> tuple[str, dict]:
    """A signed pass for this account, at this place, for at most an hour."""
    now = int(time.time() if now is None else now)
    payload = {
        "v": 1,
        "pass": "p_" + secrets.token_hex(16),
        "numen": account["numen_id"],
        "name": account["name"],
        "kind": account["kind"],
        "place": place,
        "may": [verb for verb in VERBS if verb in may],
        "issued": now,
        "expires": now + min(max(1, lasting), LONGEST),
    }
    head = f"{VERSION}.{_b64(json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8'))}"
    signature = _ed25519().Ed25519PrivateKey.from_private_bytes(_raw(KEY, key)).sign(head.encode("ascii"))
    return f"{head}.{_b64(signature)}", payload


def check(token: str, public: str, place: str | tuple[str, ...] | list[str] | set[str], now: float | None = None, cancelled=()) -> dict:
    """The pass's payload, if it is good here and now. Otherwise PassError says why."""
    if pnp.on():
        raise PassError(pnp.SAID + " No pass is believed.")
    parts = (token or "").strip().split(".")
    if len(parts) != 3 or parts[0] != VERSION:
        raise PassError("That is not a pass.")
    try:
        key = _ed25519().Ed25519PublicKey.from_public_bytes(_raw(PUBLIC, public))
        key.verify(_unb64(parts[2]), f"{parts[0]}.{parts[1]}".encode("ascii"))
        payload = json.loads(_unb64(parts[1]).decode("utf-8"))
    except PassError:
        raise
    except Exception as exc:  # noqa: BLE001  (a bad signature, encoding or body: all are no)
        raise PassError("That pass is not signed by Null Colony.") from exc
    now = time.time() if now is None else now
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise PassError("That pass is of a version this place does not read.")
    allowed = (place,) if isinstance(place, str) else tuple(place)
    if payload.get("place") not in allowed:
        raise PassError("That pass is for another place.")
    issued, expires = payload.get("issued"), payload.get("expires")
    if not (isinstance(issued, int) and isinstance(expires, int)) or expires - issued > LONGEST or issued > now + SKEW:
        raise PassError("That pass's times are not right.")
    if now >= expires:
        raise PassError("That pass has run out. Ask Null Colony for a new one.")
    if payload.get("pass") in cancelled:
        raise PassError("That pass was cancelled.")
    return payload
