"""Listen on IPv4 and IPv6. localhost is often ::1, not 127.0.0.1."""

from __future__ import annotations

import socket
import threading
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
        super().send_response(code, message)


class _Server(ThreadingHTTPServer):
    def __init__(self, family: int, address, handler):
        self.address_family = family
        super().__init__(address, handler)

    def server_bind(self):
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
    for family, host in targets:
        try:
            servers.append(_Server(family, (host, port), handler))
        except OSError:
            continue
    if not servers:
        raise OSError(f"{label} could not bind port {port}")
    names = ", ".join(server.server_address[0] for server in servers)
    print(f"{label} listening on port {port} ({names})", flush=True)
    for extra in servers[1:]:
        threading.Thread(target=extra.serve_forever, name=label, daemon=True).start()
    servers[0].serve_forever()
