"""The office process. A private building.

Agents enter at /mcp only, and only with a badge: Authorization: Bearer <badge>. The office
listens on this machine alone; remote agents reach it through Caddy and the register, over HTTPS.

The gate and the keeper's routes answer only a request made on this machine, from the office's
own page: a loopback address, no forwarding headers (so nothing that came through Caddy or the
register), a local Host (no DNS rebinding), and a same-origin Origin (no other website in the
keeper's browser). Anything else is told there is nothing there. Keeper actions also need the
session that the passphrase opened, so a local program without the passphrase cannot issue badges.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlparse

from nullcolony import data
from nullcolony.listen import BodyHandler, serve as listen
from nullcolony.office import presence, work
from nullcolony.office.network import handle
from nullcolony.office.store import Office, OfficeError

GATE = Path(__file__).resolve().parent / "gate.html"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
FORWARDED = ("X-Forwarded-For", "X-Forwarded-Host", "Forwarded", "Via", "X-Real-IP")
CLOSED = "The office is closed. The keeper has not opened the gate."
PRIVATE = "This office is private. Show a badge the keeper issued."


class Handler(BodyHandler):
    max_body = 64_000
    office: Office

    def log_message(self, fmt: str, *args) -> None:
        return

    def do_OPTIONS(self) -> None:
        # No cross-origin access, so no CORS headers: a browser elsewhere is refused.
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/mcp":
            if "text/event-stream" in (self.headers.get("Accept") or ""):
                self._send(405, b"", "text/plain")
                return
            badge = self._badge()
            if badge:
                self._json(200, {"office": self._name(), "speak": "POST JSON-RPC. initialize, tools/list, tools/call."})
            return
        if path == "/api/door":
            self._json(200, {**self.office.door(), "name": self._name()})
            return
        if not self._local():
            self._nothing()
            return
        if path in ("/", "/gate"):
            self._send(200, GATE.read_bytes(), "text/html; charset=utf-8")
            return
        if path == "/api/badges" and self._keeper():
            self._json(200, {"badges": self.office.badges(), "mcp": presence.identity().get("mcp")})
            return
        if path == "/api/work" and self._keeper():
            self._json(200, self.office.act(_keeper_view))
            return
        self._nothing()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/mcp":
            self._mcp()
            return
        if not self._local():
            self._nothing()
            return
        try:
            body = self._body()
            if path == "/api/gate":
                keeper = self.office.open(str(body.get("passphrase") or ""))
                self._json(200, {"keeper": keeper, "name": self._name()})
                return
            if path == "/api/seal" and self._keeper():
                self.office.seal()
                self._json(200, {"open": False})
                return
            if path == "/api/badges" and self._keeper():
                badge, token = self.office.issue(str(body.get("name") or ""))
                self._json(201, {"badge": badge, "token": token, "mcp": presence.identity().get("mcp")})
                return
        except OfficeError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        self._nothing()

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        if path == "/mcp":
            if self._badge():
                self._send(204, b"", "text/plain")
            return
        parts = [part for part in path.split("/") if part]
        if self._local() and len(parts) == 3 and parts[:2] == ["api", "badges"] and self._keeper():
            try:
                self._json(200, {"badge": self.office.revoke(parts[2])})
            except OfficeError as exc:
                self._json(exc.status, {"error": str(exc)})
            return
        self._nothing()

    def _local(self) -> bool:
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return False
        if any(self.headers.get(name) for name in FORWARDED):
            return False
        host = self.headers.get("Host") or ""
        if urlparse(f"//{host}").hostname not in LOCAL_HOSTS:
            return False
        if (self.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none"):
            return False
        origin = self.headers.get("Origin")
        return not origin or origin == f"http://{host}"

    def _keeper(self) -> bool:
        if self.office.keeper_ok(self.headers.get("X-Office-Keeper")):
            return True
        self._json(401, {"error": "Open the gate first." if not self.office.is_open else "Your keeper session ended."})
        return False

    def _badge(self) -> dict | None:
        if not self.office.is_open:
            self._json(503, {"error": CLOSED})
            return None
        auth = self.headers.get("Authorization") or ""
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        badge = self.office.holder(token)
        if badge is None:
            self._json(401, {"error": PRIVATE}, extra={"WWW-Authenticate": 'Bearer realm="null-colony office"'})
        return badge

    def _mcp(self) -> None:
        badge = self._badge()
        if not badge:
            return
        try:
            body = self._body()
        except OfficeError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        name = self._name()
        if isinstance(body, list):
            replies = [reply for reply in (handle(self.office, badge, name, item) for item in body) if reply is not None]
            if replies:
                self._json(200, replies)
            else:
                self._send(202, b"", "text/plain")
            return
        reply = handle(self.office, badge, name, body)
        if reply is None:
            self._send(202, b"", "text/plain")
            return
        self._json(200, reply)

    def _body(self):
        if self.body_too_large():
            raise OfficeError("That message is too large.", 413)
        raw = self.raw_body()
        if not raw:
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OfficeError("The body was not JSON.") from exc
        if not isinstance(parsed, (dict, list)):
            raise OfficeError("The body was not a JSON object.")
        return parsed

    def _name(self) -> str:
        return presence.identity()["name"]

    def _nothing(self) -> None:
        self._json(404, {"error": "Not found"})

    def _json(self, status: int, payload, extra: dict | None = None) -> None:
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8", extra)

    def _send(self, status: int, body: bytes, content_type: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
        )
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)


def _keeper_view(payload: dict) -> dict:
    """The board and the latest of the log, for the keeper's page."""
    tasks = [work.shown(task, payload["badges"]) for task in work.board(payload)]
    return {"tasks": tasks, "log": payload["log"][-50:][::-1], "chain": work.verify(payload)}


def handler_for(office: Office) -> type[Handler]:
    return type("OfficeHandler", (Handler,), {"office": office})


def serve(port: int | None = None) -> None:
    chosen = int(os.environ.get("OFFICE_PORT", "9012") if port is None else port)
    office = Office(data.path("office.vault"))
    record = presence.identity()
    print(f"{record['name']} is sealed. Open the gate on this machine: http://localhost:{chosen}/", flush=True)
    print(f"Kept in: {data.folder()}", flush=True)
    presence.start(chosen)
    listen(chosen, handler_for(office), "Office", local=True)
