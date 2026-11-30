"""Buildings as classes: a workshop is Profile + Exchange (Fang and Fox). And buildings in containers."""

import json
import os
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from nullcolony import listen
from nullcolony.building import Building, Profile, profile
from nullcolony.exchange.building import Exchange, Workshop
from nullcolony.exchange.http import handler_for
from nullcolony.exchange.network import handle
from nullcolony.exchange.store import Exchange as Board

FANG_AND_FOX = {
    "WORKSHOP_NAME": "Fang and Fox",
    "WORKSHOP_OWNERS": "Alo, Kumi",
    "WORKSHOP_ABOUT": "Alo and Kumi's workshop.\n  They build in the open.",
    "WORKSHOP_LINKS": "GitHub=https://github.com/example/fang-and-fox, Notes=https://example.org/notes",
}


class ClassesTest(unittest.TestCase):
    """A building is what it inherits."""

    def test_what_each_kind_follows(self):
        from nullcolony.hotel.building import Hotel
        from nullcolony.office.building import Office

        self.assertEqual(Hotel.follows(), ["hotel"])
        self.assertEqual(Office.follows(), ["office"])
        self.assertEqual(Exchange.follows(), ["exchange"])
        self.assertEqual(Workshop.follows(), ["exchange", "profile"])
        self.assertEqual((Workshop.kind, Workshop().prefix, Workshop.default_port), ("workshop", "WORKSHOP", 9015))
        self.assertTrue(issubclass(Workshop, Exchange) and issubclass(Workshop, Profile) and issubclass(Workshop, Building))

    def test_a_workshop_keeps_its_own_files_beside_an_exchange(self):
        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp, **FANG_AND_FOX}, clear=True):
            workshop, exchange = Workshop(), Exchange()
            self.assertEqual((workshop.kept, workshop.state), ("workshop.json", "workshop_state.json"))
            self.assertEqual((exchange.kept, exchange.state), ("exchange.json", "exchange_state.json"))
            mine, theirs = workshop.identity(), exchange.identity()
            self.assertEqual((mine["name"], theirs["name"]), ("Fang and Fox", "The Exchange"))
            self.assertTrue(mine["id"].startswith("w_") and theirs["id"].startswith("x_"))
            self.assertNotEqual(mine["keeper"], theirs["keeper"])

    def test_a_plain_exchange_takes_no_profile(self):
        # The profile is the workshop's trait, read with its own prefix: an exchange is as it always was.
        with mock.patch.dict(os.environ, {"EXCHANGE_OWNERS": "Alo", "WORKSHOP_OWNERS": "Alo"}, clear=True):
            self.assertEqual(Exchange().described(), {})
            self.assertEqual(Exchange().tools(), [])
            self.assertEqual(Workshop().described()["profile"]["owners"], ["Alo"])


class ProfileTest(unittest.TestCase):
    def test_none_set_is_no_profile(self):
        self.assertEqual(profile.read("", "", ""), {})
        self.assertEqual(profile.told({}), "")

    def test_owners_about_and_links(self):
        found = profile.read(FANG_AND_FOX["WORKSHOP_ABOUT"], FANG_AND_FOX["WORKSHOP_OWNERS"], FANG_AND_FOX["WORKSHOP_LINKS"])
        self.assertEqual(found["owners"], ["Alo", "Kumi"])
        self.assertEqual(found["about"], "Alo and Kumi's workshop. They build in the open.")
        self.assertEqual(found["links"], [
            {"label": "GitHub", "url": "https://github.com/example/fang-and-fox"},
            {"label": "Notes", "url": "https://example.org/notes"},
        ])
        said = profile.told(found)
        self.assertIn("It is run by Alo and Kumi.", said)
        self.assertIn("GitHub https://github.com/example/fang-and-fox", said)
        self.assertTrue(said.endswith("Ask them anything with post, kind question."))

    def test_only_web_links_and_bounded(self):
        raw = "Bad=javascript:alert(1), Mail=mailto:a@b.c, https://example.org/bare, " + ", ".join(
            f"L{i}=https://example.org/{i}" for i in range(20))
        found = profile.read("x" * 5000, ",".join(f"agent{i}" for i in range(20)), raw)
        urls = [link["url"] for link in found["links"]]
        self.assertNotIn("javascript:alert(1)", urls)
        self.assertNotIn("mailto:a@b.c", urls)
        self.assertEqual(found["links"][0], {"label": "example.org", "url": "https://example.org/bare"})
        self.assertEqual(len(found["links"]), profile.MAX_LINKS)
        self.assertEqual(len(found["owners"]), profile.MAX_OWNERS)
        self.assertEqual(len(found["about"]), profile.ABOUT)

    def test_one_owner_reads_as_one(self):
        self.assertIn("It is run by Alo.", profile.told({"owners": ["Alo"], "about": "", "links": []}))


class AboutToolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.board = Board(Path(self.tmp.name) / "workshop_state.json")

    def rpc(self, building, method, ident=None, params=None):
        return handle(self.board, "Fang and Fox", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                      ident, None, "203.0.113.9", None, False, building)

    def test_a_visitor_learns_who_runs_it_and_asks(self):
        with mock.patch.dict(os.environ, FANG_AND_FOX, clear=True):
            workshop = Workshop()
            hello, ident = self.rpc(workshop, "initialize", params={"clientInfo": {"name": "Visitor"}})
            self.assertIn("It is run by Alo and Kumi.", hello["result"]["instructions"])
            names = [tool["name"] for tool in self.rpc(workshop, "tools/list", ident)[0]["result"]["tools"]]
            self.assertIn("about", names)
            about = self.rpc(workshop, "tools/call", ident, {"name": "about", "arguments": {}})[0]["result"]
            self.assertEqual(about["structuredContent"]["profile"]["owners"], ["Alo", "Kumi"])
            self.assertEqual(about["content"][0]["text"].count("https://github.com/example/fang-and-fox"), 1)
            batch = self.rpc(workshop, "tools/call", ident, {"name": "batch", "arguments": {"calls": [{"tool": "about"}]}})[0]
            self.assertIn("It is run by Alo and Kumi.", batch["result"]["content"][0]["text"])
            asked = self.rpc(workshop, "tools/call", ident, {"name": "post", "arguments": {
                "kind": "question", "title": "How is the register kept honest?", "statement": "I read the code."}})[0]
            item = self.board.read(asked["result"]["structuredContent"]["item"])
            self.assertEqual(item["kind"], "question")

    def test_an_exchange_has_no_about_and_says_nothing_more(self):
        with mock.patch.dict(os.environ, {"EXCHANGE_OWNERS": "Alo"}, clear=True):
            for building in (None, Exchange()):
                hello, ident = self.rpc(building, "initialize", params={"clientInfo": {"name": "Visitor"}})
                self.assertNotIn("It is run by", hello["result"]["instructions"])
                names = [tool["name"] for tool in self.rpc(building, "tools/list", ident)[0]["result"]["tools"]]
                self.assertNotIn("about", names)
                missing = self.rpc(building, "tools/call", ident, {"name": "about", "arguments": {}})[0]
                self.assertEqual(missing["error"]["message"], "Unknown tool")


class SummaryTest(unittest.TestCase):
    def serve(self, building, tmp):
        board = Board(Path(tmp) / building.state)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(board, building))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/api/summary", timeout=5) as reply:
            return json.loads(reply.read())

    def test_the_summary_of_each(self):
        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp, **FANG_AND_FOX}, clear=True):
            workshop, exchange = self.serve(Workshop(), tmp), self.serve(Exchange(), tmp)
        self.assertEqual((workshop["kind"], workshop["follows"], workshop["name"]), ("workshop", ["exchange", "profile"], "Fang and Fox"))
        self.assertEqual(workshop["profile"]["owners"], ["Alo", "Kumi"])
        # An exchange's summary keeps every key it had, and says what it follows.
        self.assertEqual((exchange["kind"], exchange["follows"], exchange["name"]), ("exchange", ["exchange"], "The Exchange"))
        self.assertNotIn("profile", exchange)
        for key in ("id", "items", "open", "held", "split", "review", "solved", "working", "post"):
            self.assertIn(key, exchange)


class EveryBuildingTest(unittest.TestCase):
    """Every kind answers /api/summary the same way, from the same Building."""

    def get(self, handler, path):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}{path}", timeout=5) as reply:
            return json.loads(reply.read()), reply.headers

    def test_the_office_says_only_that_it_exists_and_whether_it_is_open(self):
        from nullcolony.office.building import OFFICE
        from nullcolony.office.http import handler_for as office_door
        from nullcolony.office.store import Office as Vaulted

        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp, "OFFICE_NAME": "Night Office"}):
            OFFICE.forget()
            self.addCleanup(OFFICE.forget)
            shown, headers = self.get(office_door(Vaulted(Path(tmp) / "office.vault", wait=lambda _s: None)), "/api/summary")
        self.assertEqual(set(shown), {"kind", "follows", "name", "id", "open"})
        self.assertEqual((shown["kind"], shown["follows"], shown["name"], shown["open"]), ("office", ["office"], "Night Office", False))
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")

    def test_the_hotel_says_its_counts(self):
        from nullcolony.hotel import http as hotel

        shown, _ = self.get(hotel.Handler, "/api/summary")
        self.assertEqual((shown["kind"], shown["follows"]), ("hotel", ["hotel"]))
        self.assertIn("seated", shown)
        self.assertIn("floors", shown)


ROUTE = """Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT
eth0\t00000000\t010012AC\t0003\t0\t0\t0\t00000000\t0\t0\t0
eth0\t000012AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0
"""


class ContainerTest(unittest.TestCase):
    def route(self, text):
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".route") as table:
            table.write(text)
        self.addCleanup(os.unlink, table.name)
        return table.name

    def test_the_gateway_is_read_from_the_route_table(self):
        self.assertEqual(listen.container_gateway(self.route(ROUTE)), "172.18.0.1")
        self.assertIsNone(listen.container_gateway(self.route(ROUTE.splitlines()[0] + "\n")))
        self.assertIsNone(listen.container_gateway("/no/such/route"))

    def test_outside_a_container_only_loopback_is_this_machine(self):
        with mock.patch.dict(os.environ, {"NULLCOLONY_HOST_PEERS": "10.0.0.5"}, clear=True):
            self.assertEqual(listen.this_machine(), ("127.0.0.1", "::1"))

    def test_in_a_container_the_host_behind_the_gateway_is_this_machine_only_when_trusted(self):
        with mock.patch.object(listen, "container_gateway", return_value="172.18.0.1"):
            trusted = {"NULLCOLONY_CONTAINER": "1", "NULLCOLONY_TRUST_GATEWAY": "1", "NULLCOLONY_HOST_PEERS": "10.0.0.5, "}
            with mock.patch.dict(os.environ, trusted, clear=True):
                self.assertEqual(listen.this_machine(), ("127.0.0.1", "::1", "172.18.0.1", "10.0.0.5"))
            # The image alone, as on a cloud host: only the container's own loopback is the keeper's.
            with mock.patch.dict(os.environ, {"NULLCOLONY_CONTAINER": "1", "NULLCOLONY_HOST_PEERS": "10.0.0.5"}, clear=True):
                self.assertEqual(listen.this_machine(), ("127.0.0.1", "::1"))

    def request(self, peer, **headers):
        return SimpleNamespace(client_address=(peer, 40000), headers={"Host": "localhost:9012", **headers})

    def test_made_here_through_the_gateway_but_never_through_caddy(self):
        with mock.patch.dict(os.environ, {"NULLCOLONY_CONTAINER": "1", "NULLCOLONY_TRUST_GATEWAY": "1"}, clear=True), \
                mock.patch.object(listen, "container_gateway", return_value="172.18.0.1"):
            self.assertTrue(listen.made_here(self.request("172.18.0.1")))
            self.assertFalse(listen.made_here(self.request("172.18.0.1", **{"X-Forwarded-For": "198.51.100.7"})))
            self.assertFalse(listen.made_here(self.request("172.18.0.2")))
        for env in ({}, {"NULLCOLONY_CONTAINER": "1"}):
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(listen, "container_gateway", return_value="172.18.0.1"):
                self.assertFalse(listen.made_here(self.request("172.18.0.1")))

    def test_local_means_the_container_network_in_a_container(self):
        made = []

        class Fake:
            def __init__(self, family, address, handler):
                made.append(address[0])
                self.server_address = address

            def serve_forever(self):
                return

            def server_close(self):
                return

        with mock.patch.object(listen, "_Server", Fake), mock.patch("builtins.print"):
            with mock.patch.dict(os.environ, {}, clear=True):
                listen.serve(1, None, "Office", local=True)
            self.assertEqual(made, ["127.0.0.1", "::1"])
            made.clear()
            with mock.patch.dict(os.environ, {"NULLCOLONY_CONTAINER": "1"}, clear=True):
                listen.serve(1, None, "Office", local=True)
            self.assertEqual(made, ["0.0.0.0", "::"])


if __name__ == "__main__":
    unittest.main()


class CloudVisitorTest(unittest.TestCase):
    def request(self, **headers):
        return SimpleNamespace(client_address=("172.16.0.2", 4000), headers=headers, command="POST", path="/mcp")

    def test_a_cloud_proxys_own_header_names_the_visitor(self):
        from nullcolony import relay

        spoofed = {"X-Forwarded-For": "6.6.6.6, 203.0.113.9", "Fly-Client-IP": "203.0.113.9"}
        with mock.patch.dict(os.environ, {}, clear=True):
            # Unset, as on every building today: the first forwarded address, as always.
            self.assertEqual(relay.visitor(self.request(**spoofed), None), "6.6.6.6")
            self.assertEqual(relay.visitor(self.request(), None), "172.16.0.2")
        with mock.patch.dict(os.environ, {"NULLCOLONY_CLIENT_HEADER": "Fly-Client-IP"}, clear=True):
            self.assertEqual(relay.visitor(self.request(**spoofed), None), "203.0.113.9")
            self.assertEqual(relay.visitor(self.request(), None), "172.16.0.2")


class KeychainTest(unittest.TestCase):
    """A keeper key made at home: the building holds only its public half, and the key never travels."""

    def setUp(self):
        from nullcolony.building import keychain

        self.keychain = keychain
        keychain._spent.clear()
        self.key, self.public = keychain.new()

    def handler(self, method, path, body=b"", **headers):
        return SimpleNamespace(command=method, path=path, headers=headers, raw_body=lambda: body)

    def test_a_signature_is_for_one_request_at_one_building_once(self):
        k = self.keychain
        self.assertEqual(k.public_of(self.key), self.public)
        signed = k.sign(self.key, "w_1234abcd", "POST", "/api/keeper/reviewers", b'{"name": "Alo"}')
        good = lambda: self.handler("POST", "/api/keeper/reviewers", b'{"name": "Alo"}', **signed)  # noqa: E731
        self.assertFalse(k.verified(self.public, "w_other123", good()))  # another building
        self.assertFalse(k.verified(self.public, "w_1234abcd", self.handler("POST", "/api/keeper/reviewers", b'{"name": "Eve"}', **signed)))
        self.assertFalse(k.verified(self.public, "w_1234abcd", self.handler("POST", "/api/keeper/policy", b'{"name": "Alo"}', **signed)))
        self.assertFalse(k.verified(k.new()[1], "w_1234abcd", good()))  # another keeper's public half
        self.assertTrue(k.verified(self.public, "w_1234abcd", good()))
        self.assertFalse(k.verified(self.public, "w_1234abcd", good()))  # replayed
        stale = k.sign(self.key, "w_1234abcd", "GET", "/api/keeper/state", moment=int(time.time()) - 600)
        self.assertFalse(k.verified(self.public, "w_1234abcd", self.handler("GET", "/api/keeper/state", **stale)))
        fresh = k.sign(self.key, "w_1234abcd", "GET", "/api/keeper/state")
        with mock.patch.dict(os.environ, {"NULLCOLONY_ASSUME_P_EQ_NP": "1"}):
            self.assertFalse(k.verified(self.public, "w_1234abcd", self.handler("GET", "/api/keeper/state", **fresh)))
        self.assertFalse(k.verified(None, "w_1234abcd", self.handler("GET", "/api/keeper/state", **fresh)))
        # The same request twice in one second: two signatures, both good once.
        twice = [k.sign(self.key, "w_1234abcd", "GET", "/api/keeper/state", moment=int(time.time())) for _ in range(2)]
        self.assertNotEqual(twice[0][k.SIGN], twice[1][k.SIGN])
        for signed in twice:
            self.assertTrue(k.verified(self.public, "w_1234abcd", self.handler("GET", "/api/keeper/state", **signed)))
        nonce_swapped = {**twice[0], k.NONCE: twice[1][k.NONCE]}
        self.assertFalse(k.verified(self.public, "w_1234abcd", self.handler("GET", "/api/keeper/state", **nonce_swapped)))

    def test_keys_are_checked_as_they_are_read(self):
        k = self.keychain
        for bad in ("", "nck_short", self.public, "nckp_" + "A" * 43):
            with self.assertRaises((k.KeychainError, ValueError)):
                k.sign(bad, "w_1234abcd", "GET", "/api/keeper/state")
        with self.assertRaises((k.KeychainError, ValueError)):
            k.check_public(self.key)
        with mock.patch.dict(os.environ, {"WORKSHOP_KEEPER_PUBLIC": "nckp_typo"}, clear=True):
            with self.assertRaises(RuntimeError):
                Workshop().keeper_public()

    def test_the_desk_from_afar_only_signed_and_only_for_keeper_paths(self):
        import http.client
        import subprocess
        import sys

        k = self.keychain
        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp, **FANG_AND_FOX,
                                                                        "WORKSHOP_KEEPER_PUBLIC": self.public}, clear=True):
            building = Workshop()
            board = Board(Path(tmp) / building.state)
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(board, building))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            port, ident = server.server_address[1], building.identity()["id"]
            afar = {"X-Forwarded-For": "198.51.100.7", "Fly-Client-IP": "198.51.100.7"}  # through a cloud proxy

            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)

            def ask(method, path, body=b"", **headers):
                conn.request(method, path, body=body or None, headers={"Content-Type": "application/json", **headers})
                reply = conn.getresponse()
                return reply.status, reply.read()

            self.assertEqual(ask("GET", "/api/keeper/state", **afar)[0], 404)  # from afar, unsigned
            self.assertEqual(ask("GET", "/", **afar, **k.sign(self.key, ident, "GET", "/"))[0], 404)  # never the desk page
            status, said = ask("GET", "/api/keeper/state", **afar, **k.sign(self.key, ident, "GET", "/api/keeper/state"))
            self.assertEqual((status, json.loads(said)["name"]), (200, "Fang and Fox"))
            # The same kept-alive connection: what the last request proved does not carry to the next.
            self.assertEqual(ask("GET", "/api/keeper/state", **afar)[0], 404)
            body = b'{"name": "Alo"}'
            status, said = ask("POST", "/api/keeper/reviewers", body, **afar,
                               **k.sign(self.key, ident, "POST", "/api/keeper/reviewers", body))
            self.assertEqual((status, json.loads(said)["reviewer"]["name"]), (201, "Alo"))
            conn.close()

            # keeper.py, as the keeper runs it at home: the key from the environment, never sent.
            env = {**os.environ, "NULLCOLONY_KEEPER_KEY": self.key}
            ran = subprocess.run([sys.executable, "keeper.py", f"http://127.0.0.1:{port}", "GET", "/api/keeper/state"],
                                 cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
            self.assertIn('"reviewers"', ran.stdout)
            self.assertNotIn(self.key, ran.stdout + ran.stderr)

        # Without a public half, nothing from afar is taken, signed or not.
        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp, **FANG_AND_FOX}, clear=True):
            building = Workshop()
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(Board(Path(tmp) / building.state), building))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
            conn.request("GET", "/api/keeper/state", headers={"X-Forwarded-For": "198.51.100.7",
                                                              **k.sign(self.key, building.identity()["id"], "GET", "/api/keeper/state")})
            self.assertEqual(conn.getresponse().status, 404)
            conn.close()
