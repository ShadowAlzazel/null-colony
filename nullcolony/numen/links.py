"""Signing in through an outside service, GitHub first, for a person who chose to link it. No database here.

The secret stays the account's root: a link is only another way to open it. The page is sent to the service and
comes back with a code, which is traded here for who that is. The service's token is used once and not kept.
Between the steps nothing is remembered: signed tickets carry what the next one needs, as passkeys.py does.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from nullcolony.numen import passkeys

ASKED_LASTS, MAKING_LASTS = 600, 1800
WAYS = {
    "github": {
        "called": "GitHub",
        "settings": ("GITHUB_SIGN_IN_ID", "GITHUB_SIGN_IN_SECRET"),
        "asks": "https://github.com/login/oauth/authorize",
        "trades": "https://github.com/login/oauth/access_token",
        "tells": "https://api.github.com/user",
        "who": ("id", "login"),
    },
}


class LinkError(ValueError):
    pass


def open_ways(settings) -> dict:
    """The services whose id and secret are both set, as {way: (id, secret)}. The others are not offered."""
    found = {way: tuple((settings.get(name) or "").strip() for name in told["settings"]) for way, told in WAYS.items()}
    return {way: pair for way, pair in found.items() if all(pair)}


def called(way: str) -> str:
    return WAYS[way]["called"]


def _verifier(ticket_key: str, state: str) -> str:
    """PKCE's secret half, made again from the state when needed, keyed separately from passes."""
    return hmac.new(f"link:{ticket_key}".encode("utf-8"), state.encode("utf-8"), hashlib.sha256).hexdigest()


def _ticket(ticket_key: str, lasts: int, now: float | None, **holds) -> str:
    now = time.time() if now is None else now
    return passkeys._signed(passkeys.TICKET, ticket_key, holds | {"expires": int(now) + lasts})


def _back(site: str) -> str:
    return f"{site}/numen"


def ask(ticket_key: str, way: str, client: str, site: str, account: dict | None = None, now: float | None = None) -> dict:
    """Where to send the page, and the ticket it keeps meanwhile. With an account, coming back links to it."""
    passkeys._refuse_if_switched()
    state = secrets.token_urlsafe(32)
    proof = base64.urlsafe_b64encode(hashlib.sha256(_verifier(ticket_key, state).encode()).digest()).rstrip(b"=").decode()
    asked = {"client_id": client, "redirect_uri": _back(site), "state": state, "code_challenge": proof, "code_challenge_method": "S256"}
    ticket = _ticket(ticket_key, ASKED_LASTS, now, **{"for": "link", "way": way, "challenge": state,
                     "numen": account["numen_id"] if account else "", "tag": passkeys._tag(account) if account else ""})
    return {"url": f"{WAYS[way]['asks']}?{urllib.parse.urlencode(asked)}", "ticket": ticket}


def _opened(ticket_key: str, purpose: str, ticket: str, now: float | None) -> dict:
    refusal = "That took too long. Try again."
    held = passkeys._opened(passkeys.TICKET, ticket_key, ticket, refusal, now)
    if held["for"] != purpose:
        raise LinkError(refusal)
    return held


def came_back(ticket_key: str, ticket: str, state: str, now: float | None = None) -> dict:
    """The ticket this page left with. A page that did not start this holds no ticket for this state."""
    held = _opened(ticket_key, "link", ticket, now)
    if not hmac.compare_digest(held["challenge"].encode(), state.encode()):
        raise LinkError("That sign-in was not started on this page. Try again.")
    return held


def _asked(request: urllib.request.Request) -> dict:
    with urllib.request.urlopen(request, timeout=6) as reply:
        return json.loads(reply.read().decode("utf-8"))


def who(ticket_key: str, held: dict, code: str, client: str, secret: str, site: str, fetch=_asked) -> tuple[str, str]:
    """Trades the code and asks the service who came: its own lasting id for them, and the name they use there."""
    told = WAYS[held["way"]]
    form = {"client_id": client, "client_secret": secret, "code": code, "redirect_uri": _back(site),
            "code_verifier": _verifier(ticket_key, held["challenge"])}
    plain = {"accept": "application/json", "user-agent": "null-colony"}
    try:
        token = fetch(urllib.request.Request(told["trades"], urllib.parse.urlencode(form).encode(), plain)).get("access_token")
        if not token:
            raise LinkError(f"{told['called']} did not accept that. Try again.")
        person = fetch(urllib.request.Request(told["tells"], headers=plain | {"authorization": f"Bearer {token}"}))
        lasting, name = (str(person[field]) for field in told["who"])
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        if isinstance(exc, LinkError):
            raise
        raise LinkError(f"{told['called']} did not answer. Try again in a minute.") from exc
    return lasting, name


def making(ticket_key: str, way: str, subject: str, known_as: str, now: float | None = None) -> str:
    """For someone new: a ticket that links the account they are about to make."""
    return _ticket(ticket_key, MAKING_LASTS, now, **{"for": "make", "way": way, "subject": subject, "known_as": known_as})


def made_with(ticket_key: str, ticket: str, now: float | None = None) -> dict:
    return _opened(ticket_key, "make", ticket, now)


def row(numen_id: str, way: str, subject: str, known_as: str, now: float | None = None) -> dict:
    return {"way": way, "subject": subject, "numen_id": numen_id, "known_as": known_as[:64],
            "made_at": time.time() if now is None else now, "used_at": None}
