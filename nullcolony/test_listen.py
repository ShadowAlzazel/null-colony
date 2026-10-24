"""A request body is read before the reply, so the next request on the connection is its own."""

import re
import socket
import threading
import unittest
from http.server import ThreadingHTTPServer

from nullcolony.listen import BodyHandler
from nullcolony.register.http import Handler as RegisterHandler


class Refuser(BodyHandler):
    max_body = 64

    def log_message(self, fmt, *args):
        return

    def do_POST(self):
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")


class BodyTest(unittest.TestCase):
    def serve(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1]

    def exchange(self, port, raw):
        with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
            conn.sendall(raw)
            conn.shutdown(socket.SHUT_WR)
            chunks = []
            while chunk := conn.recv(65536):
                chunks.append(chunk)
        return b"".join(chunks).decode("utf-8", "replace")

    def statuses(self, reply):
        return re.findall(r"HTTP/1\.1 (\d{3}) ", reply)

    def test_a_refused_body_does_not_leak_into_the_next_request(self):
        port = self.serve(Refuser)
        body = b'{"jsonrpc": "2.0", "id": 1, "method": "initialize"}'
        raw = (
            b"POST /anything HTTP/1.1\r\nHost: x\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body
            + b"GET /next HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
        )
        self.assertEqual(self.statuses(self.exchange(port, raw)), ["404", "200"])

    def test_a_body_too_large_closes_the_connection(self):
        port = self.serve(Refuser)
        body = b"x" * 200
        raw = (
            b"POST /anything HTTP/1.1\r\nHost: x\r\nContent-Length: 200\r\n\r\n" + body
            + b"GET /next HTTP/1.1\r\nHost: x\r\n\r\n"
        )
        self.assertEqual(self.statuses(self.exchange(port, raw)), ["404"])

    def test_the_register_reads_a_request_for_an_unregistered_hotel(self):
        port = self.serve(RegisterHandler)
        body = b'{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}'
        raw = (
            b"POST /h/h_missing/mcp HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: "
            + str(len(body)).encode() + b"\r\n\r\n" + body
            + b"POST /api/hotels/h_missing/enter HTTP/1.1\r\nHost: x\r\nContent-Length: 12\r\n\r\n"
            + b'{"key": "k"}'
            + b"GET /api/hotels HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"
        )
        reply = self.exchange(port, raw)
        self.assertEqual(self.statuses(reply), ["404", "404", "200"])
        self.assertIn("That hotel is not registered.", reply)
        self.assertNotIn("501", reply)


if __name__ == "__main__":
    unittest.main()
