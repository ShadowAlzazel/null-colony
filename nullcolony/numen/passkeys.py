"""Passkeys: signing in with a fingerprint, a face or a device's PIN instead of the secret. No database here.

The browser's proof is checked by the webauthn library, never by hand. Two notes signed with the pass key
hold what a server would otherwise remember, so any server can answer the next step:

    nct1.<payload>.<signature>   a ticket: the challenge just given, for one purpose, for five minutes
    ncs1.<payload>.<signature>   a session: what a passkey opens, in place of the secret, for eight hours

A session is tied to the account's secret, so a new secret ends every session given before it.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import urlsplit

from nullcolony import pnp
from nullcolony.numen import passes

SESSION, TICKET = "ncs1", "nct1"
SESSION_LASTS, TICKET_LASTS = 8 * 3600, 300
SITE = "https://nullcolony.net"
MOST = 10


class PasskeyError(ValueError):
    pass


def _refuse_if_switched() -> None:
    if pnp.on():
        raise PasskeyError(pnp.SAID + " No passkey is believed.")


def _signed(version: str, key: str, payload: dict) -> str:
    head = f"{version}.{passes._b64(json.dumps(payload, separators=(',', ':')).encode())}"
    private = passes._ed25519().Ed25519PrivateKey.from_private_bytes(passes._raw(passes.KEY, key))
    return f"{head}.{passes._b64(private.sign(head.encode('ascii')))}"


def _opened(version: str, public: str, token: str, refusal: str, now: float | None) -> dict:
    _refuse_if_switched()
    try:
        given, body, signature = (token or "").split(".")
        key = passes._ed25519().Ed25519PublicKey.from_public_bytes(passes._raw(passes.PUBLIC, public))
        key.verify(passes._unb64(signature), f"{given}.{body}".encode("ascii"))
        payload = json.loads(passes._unb64(body))
        good = given == version and (time.time() if now is None else now) < payload["expires"]
    except Exception as exc:  # noqa: BLE001  (a bad shape, signature or body: all are no)
        raise PasskeyError(refusal) from exc
    if not good:
        raise PasskeyError(refusal)
    return payload


def _tag(account: dict) -> str:
    return hashlib.sha256(f"session:{account['secret_hash']}".encode()).hexdigest()[:32]


def session(key: str, account: dict, now: float | None = None) -> str:
    now = time.time() if now is None else now
    return _signed(SESSION, key, {"numen": account["numen_id"], "tag": _tag(account), "expires": int(now) + SESSION_LASTS})


def read_session(public: str, token: str, account_of, now: float | None = None) -> dict:
    """The account a session opens. account_of(numen_id) finds it."""
    refusal = "You have been signed out. Sign in again."
    payload = _opened(SESSION, public, token, refusal, now)
    account = account_of(payload["numen"])
    if not account or not secrets.compare_digest(_tag(account), payload["tag"]):
        raise PasskeyError(refusal)
    return account


def _ticket(key: str, purpose: str, challenge: bytes, numen_id: str, now: float | None) -> str:
    now = time.time() if now is None else now
    return _signed(TICKET, key, {"for": purpose, "challenge": passes._b64(challenge), "numen": numen_id, "expires": int(now) + TICKET_LASTS})


def _challenge(public: str, purpose: str, ticket: str, numen_id: str, now: float | None) -> dict:
    refusal = "That took too long. Try again."
    payload = _opened(TICKET, public, ticket, refusal, now)
    if payload["for"] != purpose or payload["numen"] != numen_id:
        raise PasskeyError(refusal)
    return payload


def _host(site: str) -> str:
    return urlsplit(site).hostname or ""


def ask_to_add(key: str, account: dict, held: list[str], site: str = SITE, now: float | None = None) -> dict:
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
            "ticket": _ticket(key, "add", challenge, account["numen_id"], now)}


def ask_to_sign_in(key: str, site: str = SITE, now: float | None = None) -> dict:
    import webauthn
    from webauthn.helpers import structs

    _refuse_if_switched()
    challenge = secrets.token_bytes(32)
    options = webauthn.generate_authentication_options(
        rp_id=_host(site), challenge=challenge, user_verification=structs.UserVerificationRequirement.REQUIRED)
    return {"options": json.loads(webauthn.options_to_json(options)), "ticket": _ticket(key, "sign-in", challenge, "", now)}


def added(public: str, account: dict, credential: dict, ticket: str, site: str = SITE, now: float | None = None) -> tuple[dict, dict]:
    """The new passkey's row and the ticket it used."""
    import webauthn

    used = _challenge(public, "add", ticket, account["numen_id"], now)
    try:
        made = webauthn.verify_registration_response(
            credential=credential, expected_challenge=passes._unb64(used["challenge"]), expected_rp_id=_host(site),
            expected_origin=site, require_user_verification=True)
    except Exception as exc:  # noqa: BLE001  (whatever is wrong with a proof, the answer is no)
        raise PasskeyError("That passkey could not be checked. Try again.") from exc
    return {"passkey": passes._b64(made.credential_id), "numen_id": account["numen_id"],
            "public_key": base64.b64encode(made.credential_public_key).decode("ascii"), "sign_count": made.sign_count,
            "made_at": time.time() if now is None else now, "used_at": None}, used


def signed_in(public: str, held: dict, credential: dict, ticket: str, site: str = SITE, now: float | None = None) -> tuple[int, dict]:
    """The passkey's new count and the ticket it used, if the proof is good for the passkey held."""
    import webauthn

    used = _challenge(public, "sign-in", ticket, "", now)
    try:
        proof = webauthn.verify_authentication_response(
            credential=credential, expected_challenge=passes._unb64(used["challenge"]), expected_rp_id=_host(site),
            expected_origin=site, credential_public_key=base64.b64decode(held["public_key"]),
            credential_current_sign_count=held["sign_count"], require_user_verification=True)
    except Exception as exc:  # noqa: BLE001
        raise PasskeyError("That passkey could not be checked. Try again.") from exc
    return proof.new_sign_count, used
