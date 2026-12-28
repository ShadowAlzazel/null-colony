"""The register vouches for the visitors it passes on.

Through the cloud register and Caddy, every agent would seem to come from a few of the cloud's own
addresses, and a hotel's seats-per-address limit would turn everyone away. So a building gives each
register a relay secret when it checks in. The register signs the visitor's address with it, and the
building believes a signed address, and only a signed one. The building's half is building/relay.py in
null-campus: the two must agree on these headers and on what is signed.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from urllib.parse import urlparse

from nullcolony import pnp

CLIENT, MOMENT, SIGN, NONCE = "X-Colony-Client", "X-Colony-Time", "X-Colony-Sign", "X-Colony-Nonce"


def sign(
    secret: str,
    client: str,
    moment: int,
    method: str,
    path: str,
    body: bytes = b"",
    nonce: str = "",
) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    message = f"{client}\n{moment}\n{nonce}\n{method.upper()}\n{urlparse(path).path}\n{body_hash}".encode("utf-8")
    return "v2." + hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def headers(secret: str | None, client: str, method: str, path: str, body: bytes = b"") -> dict:
    # Under the P = NP switch an HMAC can be forged by anyone who has seen a few: none is sent.
    if not secret or not client or pnp.on():
        return {}
    moment = int(time.time())
    nonce = secrets.token_urlsafe(16)
    return {
        CLIENT: client,
        MOMENT: str(moment),
        NONCE: nonce,
        SIGN: sign(secret, client, moment, method, path, body, nonce),
    }
