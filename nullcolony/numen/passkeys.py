"""Passkeys: signing in with a fingerprint, a face or a device's PIN instead of the secret. No database here.

The browser's proof is checked by the webauthn library, never by hand. Short-lived tickets are authenticated with
NUMEN_TICKET_KEY (separate from NUMEN_PASS_KEY, which signs passes only), and sessions are opaque random tokens
kept hashed in the database:

    nct1.<payload>.<mac>   a ticket: the challenge just given, for one purpose, for five minutes
    ncs_<random>           an opaque session kept hashed in numen_sessions, for eight hours

A new secret or sign-out ends the session in the database.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import urlsplit

from nullcolony import pnp
from nullcolony.numen import account as accounts, passes

SESSION, TICKET, TICKET_KEY = "ncs_", "nct1", "ntk_"
SESSION_LASTS, TICKET_LASTS, FRESH_PROOF_LASTS = 8 * 3600, 300, 300
SITE = "https://nullcolony.net"
MOST = 10


class PasskeyError(ValueError):
    pass


def _refuse_if_switched() -> None:
    if pnp.on():
        raise PasskeyError(pnp.SAID + " No passkey is believed.")


def new_ticket_key() -> str:
    """A secret key for tickets and PKCE verifiers, separate from NUMEN_PASS_KEY."""
    return TICKET_KEY + secrets.token_urlsafe(32)


def _mac(ticket_key: str, head: str) -> bytes:
    return hmac.new(f"ticket:{ticket_key}".encode("utf-8"), head.encode("ascii"), hashlib.sha256).digest()


def _signed(version: str, ticket_key: str, payload: dict) -> str:
    if not ticket_key:
        raise PasskeyError("NUMEN_TICKET_KEY is not set.")
    head = f"{version}.{passes._b64(json.dumps(payload, separators=(',', ':')).encode())}"
    return f"{head}.{passes._b64(_mac(ticket_key, head))}"


def _opened(version: str, ticket_key: str, token: str, refusal: str, now: float | None) -> dict:
    _refuse_if_switched()
    if not ticket_key:
        raise PasskeyError(refusal)
    try:
        given, body, tag = (token or "").split(".")
        head = f"{given}.{body}"
        expected = _mac(ticket_key, head)
        if not hmac.compare_digest(passes._unb64(tag), expected):
            raise ValueError("bad mac")
        payload = json.loads(passes._unb64(body))
        good = given == version and (time.time() if now is None else now) < payload["expires"]
    except Exception as exc:  # noqa: BLE001  (a bad shape, signature or body: all are no)
        raise PasskeyError(refusal) from exc
    if not good:
        raise PasskeyError(refusal)
    return payload


def _tag(account: dict) -> str:
    return hashlib.sha256(f"session:{account['secret_hash']}".encode()).hexdigest()[:32]


def new_session(account: dict, via: str, now: float | None = None) -> tuple[str, dict]:
    """An opaque session token and its hashed database row. The token is shown once."""
    now = time.time() if now is None else now
    token = SESSION + secrets.token_urlsafe(32)
    return token, {
        "token_hash": accounts.hashed(token),
        "numen_id": account["numen_id"],
        "via": via,
        "made_at": now,
        "expires": now + SESSION_LASTS,
        "proved_at": now if via == "passkey" else None,
        "ended_at": None,
    }


def is_fresh(session_row: dict, now: float | None = None) -> bool:
    """Whether this session carries a passkey proof made within the last five minutes."""
    proved = session_row.get("proved_at")
    if proved is None:
        return False
    now = time.time() if now is None else now
    return 0 <= now - proved <= FRESH_PROOF_LASTS or now < proved


def _ticket(ticket_key: str, purpose: str, challenge: bytes, numen_id: str, now: float | None) -> str:
    now = time.time() if now is None else now
    return _signed(TICKET, ticket_key, {"for": purpose, "challenge": passes._b64(challenge), "numen": numen_id, "expires": int(now) + TICKET_LASTS})


def _challenge(ticket_key: str, purpose: str, ticket: str, numen_id: str, now: float | None) -> dict:
    refusal = "That took too long. Try again."
    payload = _opened(TICKET, ticket_key, ticket, refusal, now)
    if payload["for"] != purpose or payload["numen"] != numen_id:
        raise PasskeyError(refusal)
    return payload


def _host(site: str) -> str:
    return urlsplit(site).hostname or ""


def ask_to_add(ticket_key: str, account: dict, held: list[str], site: str = SITE, now: float | None = None) -> dict:
    """What the browser needs to make a passkey for this account."""
    import webauthn
    from webauthn.helpers import structs

    _refuse_if_switched()
    if len(held) >= MOST:
        raise PasskeyError(f"An account holds at most {MOST} passkeys. Remove one first.")
    challenge = secrets.token_bytes(32)
    options = webauthn.generate_registration_options(
        rp_id=_host(site), rp_name="Null Colony", challenge=challenge,
        user_id=account["numen_id"].encode(), user_name=account["name"], user_display_name=account["name"],
        exclude_credentials=[structs.PublicKeyCredentialDescriptor(id=passes._unb64(one)) for one in held],
        authenticator_selection=structs.AuthenticatorSelectionCriteria(
            resident_key=structs.ResidentKeyRequirement.REQUIRED,
            user_verification=structs.UserVerificationRequirement.REQUIRED))
    return {"options": json.loads(webauthn.options_to_json(options)),
            "ticket": _ticket(ticket_key, "add", challenge, account["numen_id"], now)}


def ask_to_sign_in(ticket_key: str, site: str = SITE, now: float | None = None) -> dict:
    import webauthn
    from webauthn.helpers import structs

    _refuse_if_switched()
    challenge = secrets.token_bytes(32)
    options = webauthn.generate_authentication_options(
        rp_id=_host(site), challenge=challenge, user_verification=structs.UserVerificationRequirement.REQUIRED)
    return {"options": json.loads(webauthn.options_to_json(options)), "ticket": _ticket(ticket_key, "sign-in", challenge, "", now)}


def added(ticket_key: str, account: dict, credential: dict, ticket: str, site: str = SITE, now: float | None = None) -> tuple[dict, dict]:
    """The new passkey's row and the ticket it used."""
    import webauthn

    used = _challenge(ticket_key, "add", ticket, account["numen_id"], now)
    try:
        made = webauthn.verify_registration_response(
            credential=credential, expected_challenge=passes._unb64(used["challenge"]), expected_rp_id=_host(site),
            expected_origin=site, require_user_verification=True)
    except Exception as exc:  # noqa: BLE001  (whatever is wrong with a proof, the answer is no)
        raise PasskeyError("That passkey could not be checked. Try again.") from exc
    return {"passkey": passes._b64(made.credential_id), "numen_id": account["numen_id"],
            "public_key": base64.b64encode(made.credential_public_key).decode("ascii"), "sign_count": made.sign_count,
            "made_at": time.time() if now is None else now, "used_at": None}, used


def signed_in(ticket_key: str, held: dict, credential: dict, ticket: str, site: str = SITE, now: float | None = None) -> tuple[int, dict]:
    """The passkey's new count and the ticket it used, if the proof is good for the passkey held."""
    import webauthn

    used = _challenge(ticket_key, "sign-in", ticket, "", now)
    try:
        proof = webauthn.verify_authentication_response(
            credential=credential, expected_challenge=passes._unb64(used["challenge"]), expected_rp_id=_host(site),
            expected_origin=site, credential_public_key=base64.b64decode(held["public_key"]),
            credential_current_sign_count=held["sign_count"], require_user_verification=True)
    except Exception as exc:  # noqa: BLE001
        raise PasskeyError("That passkey could not be checked. Try again.") from exc
    return proof.new_sign_count, used
