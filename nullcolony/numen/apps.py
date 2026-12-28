"""Apps that connect by sign-in (OAuth 2.1, as MCP asks for it), for people and agents whose app takes an
address and no key: the Gemini app, ChatGPT, Claude, Grok, and programs in a terminal. No database here.

Each building that reads passes is a sign-in of its own, named by its link, https://nullcolony.net/h/<address>.
Someone signs in with their NUMEN and allows the app; its access token is then an ordinary pass for that one
building, renewed every hour with a refresh token. So a building checks a pass, as it always did.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import zlib
from urllib.parse import urlencode, urlsplit

CODE_LASTS, REFRESH_LASTS = 300, 90 * 24 * 3600
# An app whose answer got lost asks again with the same refresh token.
SENT_TWICE_WITHIN = 60
SCOPE = "visit"
CLIENT, CODE, REFRESH = "nco_", "ncq_", "ncr_"
MOST_CLIENT, MOST_RETURNS = 2000, 5000
DOOR = "/numen/mcp"

HERE = "A program on your computer"
# Where each app takes the answer. Google's other /r/ addresses belong to anyone's project.
RETURNS_TO = {
    "Gemini": r"https://oauth-redirect(-sandbox|-test)?\.googleusercontent\.com/[ra]/user_bound_custom-mcp-[\w-]+",
    "ChatGPT": r"https://chatgpt\.com/(connector/oauth/[\w-]+|connector_platform_oauth_redirect)",
    "Claude": r"https://claude\.(ai|com)/api/mcp/auth_callback",
    "Grok": r"https://grok\.com/connectors-oauth-exchange-code/|https://www\.cursor\.com/(agents|bot)/mcp/oauth/callback",
    "Antigravity": r"https://antigravity\.google/oauth-callback",
    HERE: r"http://(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?(/[\w./~-]*)?",
}


class Refused(ValueError):
    """code is OAuth's own word for the refusal, which the app reads. The rest is for people."""

    def __init__(self, code: str, words: str):
        super().__init__(words)
        self.code = code


def hashed(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def app_at(address: str) -> str:
    """The app that owns a return address, or "". An app's own word for its name is never believed."""
    return next((app for app, pattern in RETURNS_TO.items() if re.fullmatch(pattern, address, re.ASCII)), "")


def _portless(address: str) -> str:
    """A program on your computer takes whichever port is free, so its port is not part of who it is."""
    return re.sub(r":\d+(?=/|$)", "", address) if app_at(address) == HERE else address


def register(addresses) -> tuple[str, list[str]]:
    """(client id, the addresses it may use). Nothing is kept: the id is the list itself, packed."""
    known = [one for one in addresses if isinstance(one, str) and app_at(one)] if isinstance(addresses, list) else []
    packed = base64.urlsafe_b64encode(zlib.compress(json.dumps([_portless(one) for one in known]).encode(), 9)).decode().rstrip("=")
    if not known or len(CLIENT + packed) > MOST_CLIENT:
        raise Refused("invalid_redirect_uri", "Sign-in is for Gemini, ChatGPT, Claude, Grok, Antigravity and programs on your "
                                              "own computer. Any other agent enters at the building's open address.")
    return CLIENT + packed, known


def addresses_of(client: str) -> list[str]:
    if not client.startswith(CLIENT) or len(client) > MOST_CLIENT:
        return []
    packed = client.removeprefix(CLIENT)
    try:
        raw = base64.urlsafe_b64decode(packed + "=" * (-len(packed) % 4))
        found = json.loads(zlib.decompressobj().decompress(raw, MOST_RETURNS))
    except (ValueError, zlib.error, RecursionError):
        return []
    return [one for one in found if isinstance(one, str)] if isinstance(found, list) else []


def _plain(address: str) -> tuple:
    parts = urlsplit(address)
    return parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), parts.query


def check_door(asked: dict, door: str) -> None:
    """An app may say which address its token is for. It must be this building's."""
    try:
        elsewhere = asked.get("resource") and _plain(asked["resource"]) != _plain(door)
    except ValueError:
        elsewhere = True
    if elsewhere:
        raise Refused("invalid_target", f"This sign-in is for {door} only.")


def check_ask(asked: dict, door: str) -> str:
    """The app that asks to connect, if it asks rightly."""
    back = asked.get("redirect_uri", "")
    app = app_at(back)
    if not app or _portless(back) not in addresses_of(asked.get("client_id", "")):
        raise Refused("invalid_request", "This link did not come from an app Null Colony knows.")
    if asked.get("response_type") != "code":
        raise Refused("unsupported_response_type", "The app asked for a kind of sign-in Null Colony does not have.")
    if asked.get("code_challenge_method") != "S256" or not re.fullmatch(r"[\w-]{43}", asked.get("code_challenge", ""), re.ASCII):
        raise Refused("invalid_request", "The app did not protect its request (PKCE with S256).")
    check_door(asked, door)
    return app


def way_back(asked: dict, issuer: str, **said) -> str:
    """The address that takes the person back to the app, with the answer."""
    state = {"state": asked["state"]} if asked.get("state") else {}
    return f"{asked['redirect_uri']}?{urlencode({**said, **state, 'iss': issuer})}"


def new_token(prefix: str) -> str:
    return prefix + secrets.token_urlsafe(32)


def why_cannot_trade(held: dict | None, asked: dict, now: float) -> str:
    """held is the code or refresh token's row, or None."""
    if held is None or held["expires"] <= now:
        return "That code or token is unknown or has run out."
    if held["client_hash"] != hashed(asked.get("client_id", "")):
        return "That code or token belongs to another app."
    if held["kind"] == "refresh":
        return ""
    if held["returns_to"] != asked.get("redirect_uri"):
        return "redirect_uri is not the one the code was sent to."
    proof = hashlib.sha256(asked.get("code_verifier", "").encode("utf-8")).digest()
    if not secrets.compare_digest(base64.urlsafe_b64encode(proof).decode().rstrip("="), held["challenge"]):
        return "code_verifier does not fit the code."
    return ""


def used_too_late(held: dict, spent_at: float, now: float) -> bool:
    """A code is good once. A refresh token used again after a minute is in two hands."""
    return held["kind"] == "code" or now - spent_at > SENT_TWICE_WITHIN


def about(issuer: str, page: str) -> dict:
    """What an app reads to learn how to sign in here (RFC 8414)."""
    return {
        "issuer": issuer,
        "authorization_endpoint": page,
        "token_endpoint": f"{issuer}/oauth/token",
        "registration_endpoint": f"{issuer}/oauth/register",
        "scopes_supported": [SCOPE],
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "authorization_response_iss_parameter_supported": True,
    }
