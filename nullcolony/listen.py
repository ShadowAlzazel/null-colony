"""Listen on IPv4 and IPv6. localhost is often ::1, not 127.0.0.1."""

from __future__ import annotations

import errno
import os
import socket
import threading
from urllib.parse import urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class BodyHandler(BaseHTTPRequestHandler):
    """Every request body is read off the socket before the reply goes out.

    A connection is kept open between requests. A body left unread would be taken for the
    start of the next request on that connection. A body too large to read closes the
    connection instead.
    """

    protocol_version = "HTTP/1.1"
    max_body = 1_000_000

    def parse_request(self) -> bool:
        self._raw = b""
        self._answered = False
        ok = super().parse_request()
        if ok:
            self._raw = None
        return ok

    def raw_body(self) -> bytes:
        if self._raw is not None:
            return self._raw
        self._raw = b""
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self._raw
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > self.max_body:
            self.close_connection = True
            return self._raw
        if length:
            self._raw = self.rfile.read(length)
        return self._raw

    def body_too_large(self) -> bool:
        try:
            return int(self.headers.get("Content-Length") or 0) > self.max_body
        except ValueError:
            return True

    def send_response(self, code: int, message: str | None = None) -> None:
        if getattr(self, "_raw", b"") is None:
            self.raw_body()
        self._answered = True
        super().send_response(code, message)

    @property
    def answered(self) -> bool:
        """This request has its reply. A second one would be read as the answer to the next request."""
        return getattr(self, "_answered", False)


LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
FORWARDED = ("X-Forwarded-For", "X-Forwarded-Host", "Forwarded", "Via", "X-Real-IP")


def open_to_all() -> bool:
    """Every building listens on this machine only, unless NULLCOLONY_LISTEN=all. Caddy, on the same
    machine, is the one door to the internet: a forwarded router port reaches nothing else."""
    return os.environ.get("NULLCOLONY_LISTEN", "").strip().lower() == "all"


def made_here(handler) -> bool:
    """A request made on this machine, from the building's own page.

    A loopback address, nothing passed on by Caddy or the register (no forwarding headers), a
    local Host (no DNS rebinding), and the same origin (no other website in the keeper's browser).
    """
    if handler.client_address[0] not in ("127.0.0.1", "::1"):
        return False
    if any(handler.headers.get(name) for name in FORWARDED):
        return False
    host = handler.headers.get("Host") or ""
    if urlparse(f"//{host}").hostname not in LOCAL_HOSTS:
        return False
    if (handler.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none"):
        return False
    origin = handler.headers.get("Origin")
    return not origin or origin == f"http://{host}"


def claim(sock: socket.socket) -> None:
    """Hold the port alone. On Windows, SO_REUSEADDR lets another program bind the same port, so a
    second listener could quietly take some of the traffic. SO_EXCLUSIVEADDRUSE forbids that, and a
    clash fails here, at start, instead of half working."""
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)


class _Server(ThreadingHTTPServer):
    # Elsewhere SO_REUSEADDR only lets a restart reclaim the port at once. On Windows it would
    # let two programs share it, so there the port is claimed exclusively instead.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def __init__(self, family: int, address, handler):
        self.address_family = family
        super().__init__(address, handler)

    def server_bind(self):
        claim(self.socket)
        if self.address_family == socket.AF_INET6:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


def serve(port: int, handler, label: str, local: bool = False) -> None:
    """Listen on every address, or with local only on this machine's own."""
    if local:
        targets = [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]
    else:
        targets = [(socket.AF_INET, "0.0.0.0"), (socket.AF_INET6, "::")]
    servers = []
    refused = []
    for family, host in targets:
        try:
            servers.append(_Server(family, (host, port), handler))
        except OSError as exc:
            # An address family this machine lacks is fine. A port someone else holds is not.
            if exc.errno in (errno.EADDRINUSE, errno.EACCES) or getattr(exc, "winerror", None) in (10013, 10048):
                refused.append(f"{host}:{port}")
            continue
    if refused or not servers:
        for server in servers:
            server.server_close()
        held = ", ".join(refused) or f"port {port}"
        raise OSError(f"{label} could not take {held}. Another program holds it. Run: python colony.py --check")
    names = ", ".join(server.server_address[0] for server in servers)
    print(f"{label} listening on port {port} ({names})", flush=True)
    for extra in servers[1:]:
        threading.Thread(target=extra.serve_forever, name=label, daemon=True).start()
    servers[0].serve_forever()
