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


class PortTest(unittest.TestCase):
    """A building never shares its port. A clash stops it at start, and the check names it."""

    def held(self):
        squatter = socket.socket()
        squatter.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        squatter.bind(("127.0.0.1", 0))
        squatter.listen()
        self.addCleanup(squatter.close)
        return squatter.getsockname()[1]

    def test_a_building_will_not_share_its_port(self):
        from nullcolony.listen import serve

        number = self.held()
        with self.assertRaises(OSError) as refused:
            serve(number, Refuser, "Test", local=True)
        self.assertIn("Another program holds it", str(refused.exception))
        with self.assertRaises(OSError):
            serve(number, Refuser, "Test")

    def test_the_check_finds_a_program_on_loopback_only(self):
        from nullcolony import preflight

        number = self.held()
        self.assertFalse(preflight._free(number, local=False))
        self.assertFalse(preflight._free(number, local=True))
        spare = socket.socket()
        spare.bind(("127.0.0.1", 0))
        free = spare.getsockname()[1]
        spare.close()
        self.assertTrue(preflight._free(free, local=False))


class RegisterCheckInTest(unittest.TestCase):
    """Over a real socket: only the register's own machine may check in a private address."""

    def test_where_a_check_in_comes_from(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), RegisterHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        body = b'{"id": "h_here", "name": "Here", "reach": "http://127.0.0.1:9011", "public": "http://127.0.0.1:9011"}'
        replies = []
        for extra in (b"", b"X-Forwarded-For: 203.0.113.9\r\n", b"Via: 1.1 Caddy\r\n"):
            raw = (
                b"POST /register HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\n"
                + extra + b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body
            )
            reply = BodyTest.exchange(self, server.server_address[1], raw)
            replies.append(re.findall(r"HTTP/1\.1 (\d{3}) ", reply)[0])
        self.assertEqual(replies, ["200", "400", "400"])


class OneReplyTest(unittest.TestCase):
    """A refused keeper request gets one reply, so the next request on the connection gets its own."""

    def exchange_on_one_connection(self, handler, first):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        raw = first + b"GET /api/door HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
        return re.findall(r"HTTP/1\.1 (\d{3}) ", BodyTest.exchange(self, server.server_address[1], raw))

    def test_office_and_exchange_answer_a_refused_keeper_once(self):
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest import mock

        from nullcolony.exchange.http import handler_for as exchange_handler
        from nullcolony.exchange.store import Exchange
        from nullcolony.office.http import handler_for as office_handler
        from nullcolony.office.store import Office

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        office = Office(Path(tmp.name) / "office.vault", wait=lambda _s: None)
        office.open("lamps low, silver down")
        refused = b"GET /api/badges HTTP/1.1\r\nHost: localhost\r\n\r\n"
        self.assertEqual(self.exchange_on_one_connection(office_handler(office), refused), ["401", "200"])
        exchange = Exchange(Path(tmp.name) / "exchange_state.json")
        refused = b"GET /api/keeper/state HTTP/1.1\r\nHost: localhost\r\n\r\n"
        # The exchange has no /api/door: its second answer is a plain 404, and there are only two.
        self.assertEqual(self.exchange_on_one_connection(exchange_handler(exchange), refused), ["401", "404"])


class HotelKeeperTest(unittest.TestCase):
    """Caddy and the register connect from this machine too. What they pass on is not the keeper."""

    def test_the_keeper_is_at_this_machine_or_holds_the_key(self):
        import http.client
        import os
        from tempfile import TemporaryDirectory
        from unittest import mock

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp.name}):
            from nullcolony.hotel import http as hotel
            from nullcolony.hotel.building import HOTEL

            key = HOTEL.identity()["keeper"]
        server = ThreadingHTTPServer(("127.0.0.1", 0), hotel.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def status(**headers):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
            conn.request("GET", "/api/rooms", headers=headers)
            code = conn.getresponse().status
            conn.close()
            return code

        self.assertEqual(status(), 200)
        for passed_on in ({"X-Forwarded-For": "203.0.113.9"}, {"Via": "1.1 Caddy"}, {"Via": "1.1 null-colony-register"},
                          {"Host": "nullcolony.net"}, {"Origin": "http://evil.example"}, {"X-Keeper-Key": "wrong"}):
            headers = passed_on if "X-Keeper-Key" not in passed_on else {"X-Forwarded-For": "203.0.113.9", **passed_on}
            self.assertEqual(status(**headers), 401, headers)
        self.assertEqual(status(**{"X-Forwarded-For": "203.0.113.9", "X-Keeper-Key": key}), 200)

    def test_buildings_listen_on_this_machine_by_default(self):
        import os
        from unittest import mock

        from nullcolony import preflight
        from nullcolony.listen import open_to_all

        with mock.patch.dict(os.environ, {"NULLCOLONY_LISTEN": ""}):
            self.assertFalse(open_to_all())
            self.assertTrue(all(local for _name, (_var, _port, local) in preflight.BUILDINGS.items()))
        with mock.patch.dict(os.environ, {"NULLCOLONY_LISTEN": "all"}):
            self.assertTrue(open_to_all())


if __name__ == "__main__":
    unittest.main()
