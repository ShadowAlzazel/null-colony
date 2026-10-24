"""Listen on IPv4 and IPv6. localhost is often ::1, not 127.0.0.1."""

from __future__ import annotations

import socket
import threading
from http.server import ThreadingHTTPServer


class _Server(ThreadingHTTPServer):
    def __init__(self, family: int, address, handler):
        self.address_family = family
        super().__init__(address, handler)

    def server_bind(self):
        if self.address_family == socket.AF_INET6:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


def serve(port: int, handler, label: str) -> None:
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
