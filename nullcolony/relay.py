"""The register vouches for the visitors it passes on.

Through the cloud register and Caddy, every agent would seem to come from a few of the cloud's own
addresses, and a hotel's seats-per-address limit would turn everyone away. So a building gives each
register a relay secret when it checks in. The register signs the visitor's address with it, and the
building believes a signed address, and only a signed one. Anything else falls back to what the
connection itself says.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from urllib.parse import urlparse

from nullcolony import pnp

CLIENT, MOMENT, SIGN = "X-Colony-Client", "X-Colony-Time", "X-Colony-Sign"
WINDOW = 120


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def sign(secret: str, client: str, moment: int, method: str, path: str) -> str:
    message = f"{client}\n{moment}\n{method.upper()}\n{urlparse(path).path}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def headers(secret: str | None, client: str, method: str, path: str) -> dict:
    # Under the P = NP switch an HMAC can be forged by anyone who has seen a few: none is sent.
    if not secret or not client or pnp.on():
        return {}
    moment = int(time.time())
    return {CLIENT: client, MOMENT: str(moment), SIGN: sign(secret, client, moment, method, path)}


def vouched(handler, secret: str | None) -> str | None:
    """The visitor's address, if the register signed it with this building's secret, lately."""
    client, moment, given = (handler.headers.get(name) or "" for name in (CLIENT, MOMENT, SIGN))
    if pnp.on():
        return None
    if not (secret and client and moment.isdigit() and given):
        return None
    if abs(time.time() - int(moment)) > WINDOW:
        return None
    expected = sign(secret, client, int(moment), handler.command, handler.path)
    return client if hmac.compare_digest(expected, given) else None


def visitor(handler, secret: str | None) -> str:
    """Where a visitor connects from: the register's word for it when signed, else the forwarding
    header, else the connection."""
    signed = vouched(handler, secret)
    if signed:
        return signed
    forwarded = (handler.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    return forwarded or handler.client_address[0]
