"""HTTP process. Serves the window, the colony API, and each colony endpoint."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

from nullcolony.listen import serve as listen
from nullcolony.mcp import handle as mcp_handle
from nullcolony.model import DOORS
from nullcolony.presence import start as start_presence
from nullcolony.store import ColonyError, Store

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "client" / "dist"
PUBLIC = ROOT / "public"
STATE = ROOT / "nullcolony" / "state.json"

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".ico": "image/x-icon",
}

STORE = Store(STATE)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        return

    def do_OPTIONS(self) -> None:
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/state":
            self._json(200, STORE.snapshot())
            return
        parts = [part for part in path.split("/") if part]
        if len(parts) == 3 and parts[0] == "c" and parts[2] == "mcp":
            accept = self.headers.get("Accept") or ""
            if "text/event-stream" in accept:
                self.send_response(405)
                self.send_header("Allow", "POST, DELETE, OPTIONS")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            colony_id = parts[1]
            try:
                colony = STORE.get(colony_id)
            except ColonyError as exc:
                self._json(exc.status, {"error": str(exc)})
                return
            self._json(
                200,
                {
                    "colony": colony.name,
                    "endpoint": colony.public()["endpoint"],
                    "speak": "POST JSON-RPC. initialize, tools/list, tools/call.",
                    "doors": [door for door in DOORS if colony.doors.get(door)],
                },
            )
            return
        if parts and parts[0] in ("api", "c"):
            self._json(404, {"error": "Not found"})
            return
        self._file(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        parts = [part for part in path.split("/") if part]
        body = self._body()
        try:
            if parts == ["api", "colonies"]:
                if not isinstance(body, dict):
                    raise ColonyError("The body was not a JSON object.")
                colony = STORE.found(str(body.get("name", "")), str(body.get("intent", "")))
                self._json(201, colony.public())
                return
            if len(parts) == 5 and parts[:2] == ["api", "colonies"] and parts[3] == "doors":
                colony = STORE.set_door(parts[2], parts[4], bool(body.get("open")))
                self._json(200, colony.public())
                return
            if len(parts) == 4 and parts[:2] == ["api", "colonies"] and parts[3] == "seats":
                _colony, seat = STORE.seat(
                    parts[2], str(body.get("name", "")), str(body.get("client", "other")), "window"
                )
                self._json(201, seat.public())
                return
            if len(parts) == 4 and parts[:2] == ["api", "colonies"] and parts[3] == "notes":
                note = STORE.leave_note(
                    parts[2], str(body.get("body", "")), str(body.get("by", "keeper")), guest=False
                )
                self._json(201, note.public())
                return
            if len(parts) == 4 and parts[:2] == ["api", "colonies"] and parts[3] == "chat":
                line = STORE.say(
                    parts[2], str(body.get("body", "")), str(body.get("by", "keeper")), guest=False
                )
                self._json(201, line.public())
                return
            if len(parts) == 4 and parts[:2] == ["api", "colonies"] and parts[3] == "handoff":
                hand = STORE.set_handoff(
                    parts[2],
                    str(body.get("title", "")),
                    str(body.get("body", "")),
                    str(body.get("by", "keeper")),
                    guest=False,
                )
                self._json(200, hand.public())
                return
            if len(parts) == 3 and parts[0] == "c" and parts[2] == "mcp":
                self._mcp(parts[1], body)
                return
        except ColonyError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        self._json(404, {"error": "Not found"})

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        parts = [part for part in path.split("/") if part]
        try:
            if len(parts) == 3 and parts[0] == "c" and parts[2] == "mcp":
                self._send(204, b"", "text/plain")
                return
            if len(parts) == 3 and parts[:2] == ["api", "colonies"]:
                STORE.dissolve(parts[2])
                self._json(200, {"ok": True})
                return
            if len(parts) == 5 and parts[:2] == ["api", "colonies"] and parts[3] == "seats":
                colony = STORE.clear_seat(parts[2], parts[4])
                self._json(200, colony.public())
                return
            if len(parts) == 4 and parts[:2] == ["api", "colonies"] and parts[3] == "handoff":
                colony = STORE.clear_handoff(parts[2])
                self._json(200, colony.public())
                return
        except ColonyError as exc:
            self._json(exc.status, {"error": str(exc)})
            return
        self._json(404, {"error": "Not found"})

    def _mcp(self, colony_id: str, body: dict) -> None:
        session = self.headers.get("Mcp-Session-Id")
        if isinstance(body, list):
            responses = []
            new_session = session
            for item in body:
                response, issued = mcp_handle(STORE, colony_id, item, new_session or session)
                if issued:
                    new_session = issued
                if response is not None:
                    responses.append(response)
            if not responses:
                self._send(202, b"", "text/plain", session=new_session)
                return
            self._json(200, responses, session=new_session)
            return
        response, issued = mcp_handle(STORE, colony_id, body, session)
        session_id = issued or session
        if response is None:
            self._send(202, b"", "text/plain", session=session_id)
            return
        accept = self.headers.get("Accept") or ""
        if "text/event-stream" in accept and "application/json" not in accept:
            data = json.dumps(response).encode("utf-8")
            body_bytes = b"event: message\ndata: " + data + b"\n\n"
            self._send(200, body_bytes, "text/event-stream", session=session_id)
            return
        self._json(200, response, session=session_id)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > 64_000:
            raise ColonyError("That message is too large.")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ColonyError("The body was not JSON.") from exc
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            raise ColonyError("The body was not a JSON object.")
        return data

    def _file(self, path: str) -> None:
        if path == "/favicon.svg":
            branded = PUBLIC / "favicon.svg"
            if branded.is_file():
                self._send(200, branded.read_bytes(), MIME[".svg"])
                return
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if ".." in rel.split("/"):
            self._json(400, {"error": "Bad path"})
            return
        file = (DIST / rel).resolve()
        if not str(file).startswith(str(DIST.resolve())):
            self._json(400, {"error": "Bad path"})
            return
        if not file.is_file():
            file = DIST / "index.html"
        if not file.is_file():
            self._send(
                200,
                b"Nul:Y is up. The window has not been built yet.",
                "text/plain; charset=utf-8",
            )
            return
        data = file.read_bytes()
        self._send(200, data, MIME.get(file.suffix, "application/octet-stream"))

    def _json(self, status: int, payload, session: str | None = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", session=session)

    def _send(self, status: int, body: bytes, content_type: str, session: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Mcp-Session-Id, Accept")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")
        if session:
            self.send_header("Mcp-Session-Id", session)
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = "0.0.0.0", port: int | None = None) -> None:
    chosen = int(os.environ.get("HOTEL_PORT", "9011") if port is None else port)
    start_presence(chosen)
    listen(chosen, Handler, "Hotel")
