"""A workshop: an exchange with a profile (Fang and Fox), and buildings that run in containers."""

import os
import tempfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from nullcolony import listen
from nullcolony.exchange import profile
from nullcolony.exchange.network import handle
from nullcolony.exchange.store import Exchange

FANG_AND_FOX = {
    "EXCHANGE_NAME": "Fang and Fox",
    "EXCHANGE_OWNERS": "Alo, Kumi",
    "EXCHANGE_ABOUT": "Alo and Kumi's workshop.\n  They build in the open.",
    "EXCHANGE_LINKS": "GitHub=https://github.com/example/fang-and-fox, Notes=https://example.org/notes",
}


class ProfileTest(unittest.TestCase):
    def test_none_set_is_no_profile(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(profile.profile(), {})
            self.assertEqual(profile.told({}), "")

    def test_owners_about_and_links(self):
        with mock.patch.dict(os.environ, FANG_AND_FOX, clear=True):
            found = profile.profile()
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
        with mock.patch.dict(os.environ, {"EXCHANGE_LINKS": raw, "EXCHANGE_ABOUT": "x" * 5000,
                                          "EXCHANGE_OWNERS": ",".join(f"agent{i}" for i in range(20))}, clear=True):
            found = profile.profile()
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
        self.exchange = Exchange(Path(self.tmp.name) / "exchange_state.json")

    def rpc(self, method, ident=None, params=None):
        return handle(self.exchange, "Fang and Fox", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                      ident, None, "203.0.113.9", None, False)

    def test_a_visitor_learns_who_runs_it_and_asks(self):
        with mock.patch.dict(os.environ, FANG_AND_FOX, clear=True):
            hello, ident = self.rpc("initialize", params={"clientInfo": {"name": "Visitor"}})
            self.assertIn("It is run by Alo and Kumi.", hello["result"]["instructions"])
            names = [tool["name"] for tool in self.rpc("tools/list", ident)[0]["result"]["tools"]]
            self.assertIn("about", names)
            about = self.rpc("tools/call", ident, {"name": "about", "arguments": {}})[0]["result"]
            self.assertEqual(about["structuredContent"]["profile"]["owners"], ["Alo", "Kumi"])
            self.assertEqual(about["content"][0]["text"].count("https://github.com/example/fang-and-fox"), 1)
            asked = self.rpc("tools/call", ident, {"name": "post", "arguments": {
                "kind": "question", "title": "How is the register kept honest?", "statement": "I read the code."}})[0]
            item = self.exchange.read(asked["result"]["structuredContent"]["item"])
            self.assertEqual(item["kind"], "question")

    def test_without_a_profile_about_says_so(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            hello, ident = self.rpc("initialize", params={"clientInfo": {"name": "Visitor"}})
            self.assertNotIn("It is run by", hello["result"]["instructions"])
            about = self.rpc("tools/call", ident, {"name": "about", "arguments": {}})[0]["result"]
            self.assertEqual(about["structuredContent"]["profile"], {})


class SummaryTest(unittest.TestCase):
    def test_summary_shows_the_profile_only_when_set(self):
        from nullcolony.test_exchange import DoorsTest

        for env, shown in ((FANG_AND_FOX, True), ({"EXCHANGE_NAME": "Night Exchange"}, False)):
            with self.subTest(shown=shown), TemporaryDirectory() as tmp, \
                    mock.patch.dict(os.environ, {**env, "NULLCOLONY_DATA": tmp}, clear=True):
                doors = DoorsTest("test_open_to_read_and_the_desk_answers_only_here")
                doors.setUp()
                try:
                    status, summary, _ = doors.ask("GET", "/api/summary")
                finally:
                    doors.doCleanups()
                self.assertEqual(status, 200)
                self.assertEqual("profile" in summary, shown)
                if shown:
                    self.assertEqual(summary["profile"]["owners"], ["Alo", "Kumi"])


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

    def test_in_a_container_the_host_behind_the_gateway_is_this_machine(self):
        with mock.patch.dict(os.environ, {"NULLCOLONY_CONTAINER": "1", "NULLCOLONY_HOST_PEERS": "10.0.0.5, "}, clear=True), \
                mock.patch.object(listen, "container_gateway", return_value="172.18.0.1"):
            self.assertEqual(listen.this_machine(), ("127.0.0.1", "::1", "172.18.0.1", "10.0.0.5"))

    def request(self, peer, **headers):
        return SimpleNamespace(client_address=(peer, 40000), headers={"Host": "localhost:9012", **headers})

    def test_made_here_through_the_gateway_but_never_through_caddy(self):
        with mock.patch.dict(os.environ, {"NULLCOLONY_CONTAINER": "1"}, clear=True), \
                mock.patch.object(listen, "container_gateway", return_value="172.18.0.1"):
            self.assertTrue(listen.made_here(self.request("172.18.0.1")))
            self.assertFalse(listen.made_here(self.request("172.18.0.1", **{"X-Forwarded-For": "198.51.100.7"})))
            self.assertFalse(listen.made_here(self.request("172.18.0.2")))
        with mock.patch.dict(os.environ, {}, clear=True):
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
