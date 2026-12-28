"""The register remembers hotels that ping, and reads their lobbies live."""

import hashlib
import hmac
import json
import os
import re
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory

from unittest import mock

from nullcolony.register import http as register
from nullcolony.register.http import Book, Handler, RegisterError, hook_target, mcp_target, public_reach
from http.server import ThreadingHTTPServer
from nullcolony.register import ledger as ledgers
from nullcolony.register.ledger import FileLedger, TursoLedger


def resolves_to(*addresses):
    return lambda host, port, proto=0: [(2, 1, 6, "", (address, port)) for address in addresses]


PUBLIC = mock.patch.object(register.socket, "getaddrinfo", resolves_to("93.184.216.34"))


class Building:
    """A building elsewhere, as the register reads it: it answers with its id at the reach it is given."""

    def __init__(self):
        self.at = {}

    def __call__(self, reach):
        if reach not in self.at:
            raise OSError("nothing answers there")
        return {"floors": [], "id": self.at[reach]}


class RegisterTest(unittest.TestCase):
    def test_a_pass_can_be_for_the_concierge_and_no_building_can_pose_as_it(self):
        with mock.patch.object(register, "BOOK", Book(fetch=lambda _reach: {})):
            self.assertTrue(register.known_place("concierge"))
            self.assertTrue(register.known_place("concierge:nullcolony.net"))
            self.assertFalse(register.known_place("concierge:other.example"))
            self.assertFalse(register.known_place("h_nowhere"))
            for reserved in ("concierge", "concierge:a.example"):
                with self.assertRaisesRegex(RegisterError, "own places"):
                    register.BOOK.ping({"id": reserved, "name": "Concierge", "reach": "http://127.0.0.1:9011",
                                        "public": "http://127.0.0.1:9011"}, local=True)

    def test_known_place_accepts_configured_concierges_and_building_links(self):
        from nullcolony.numen import account as accounts, passes, store
        from nullcolony.numen.http import Numen

        runner = FileLedger()
        store.lay(runner)
        book = Book(ledger=runner, fetch=lambda _reach: {})
        book.ping({"id": "h_same", "name": "First Light", "reach": "http://127.0.0.1:9011",
                   "public": "http://127.0.0.1:9011"}, local=True)
        key, public = passes.new_key()
        made, secret = accounts.make("agent", "Alo", "a lamp left on")
        store.add(runner, made)
        with mock.patch.object(register, "BOOK", book), mock.patch.dict(
            os.environ, {"NUMEN_CONCIERGES": "a.example, https://b.example/concierge, bad host"}
        ):
            numen = Numen(runner, key, register.place_of)
            self.assertEqual(register.place_of("concierge:a.example"), "concierge:a.example")
            self.assertEqual(register.place_of("concierge:b.example"), "concierge:b.example")
            self.assertIsNone(register.place_of("concierge:evil.example"))
            self.assertIsNone(register.place_of("https://nullcolony.net/h/nowhere"))
            link = "https://nullcolony.net/h/first-light"
            self.assertEqual(register.place_of(link), link)
            self.assertEqual(register.place_of("h_same"), link)

            status, given = numen.answer("POST", ["pass"], {"place": "concierge:a.example"}, bearer=secret)
            self.assertEqual(status, 200)
            self.assertEqual(passes.check(given["pass"], public, "concierge:a.example")["place"], "concierge:a.example")
            with self.assertRaisesRegex(passes.PassError, "another place"):
                passes.check(given["pass"], public, "concierge:b.example")
            self.assertEqual(numen.answer("POST", ["pass"], {"place": "concierge:evil.example"}, bearer=secret)[0], 404)

            for asked in (link, "h_same"):
                status, building_pass = numen.answer("POST", ["pass"], {"place": asked}, bearer=secret)
                self.assertEqual(status, 200)
                self.assertEqual(passes.check(building_pass["pass"], public, (link, "h_same"))["place"], link)
                with self.assertRaisesRegex(passes.PassError, "another place"):
                    passes.check(building_pass["pass"], public, ("https://nullcolony.net/h/other-light", "h_same"))

    def test_vercel_passes_the_concierge_on_before_the_website_answers(self):
        rules = json.loads((register.ROOT / "vercel.json").read_text())["rewrites"]
        sources = [rule["source"] for rule in rules]
        door = next(source for source in sources if source.startswith("/concierge/:door("))
        self.assertLess(sources.index(door), len(sources) - 1)
        ours = door.removeprefix("/concierge/:door")
        for path in ("desk", "desk/", "desk/static/start.css", "mcp", "enter", "oauth/token", "oauth/register", "start", "start.txt",
                     "changelog", "changelog.txt", "health"):
            self.assertRegex(path, f"^{ours}$")

    def test_an_app_finds_the_concierges_sign_in_and_no_page_where_there_is_none(self):
        rules = {rule["source"]: rule["destination"] for rule in json.loads((register.ROOT / "vercel.json").read_text())["rewrites"]}
        there = "https://concierge.nullcolony.net/concierge/.well-known"
        self.assertEqual(rules["/.well-known/oauth-protected-resource/concierge/mcp"], f"{there}/oauth-protected-resource/mcp")
        self.assertEqual(rules["/.well-known/oauth-authorization-server/concierge"], f"{there}/oauth-authorization-server")
        page = next(source for source, goes in rules.items() if goes == "/index.html")
        for path, shown in (("/", True), ("/numen", True), ("/h/first-light", True), ("/.well-known/oauth-authorization-server", False)):
            self.assertEqual(bool(re.fullmatch(page, path)), shown, path)

    def test_ping_then_drop(self):
        book = Book(ttl=10, fetch=lambda _reach: {"colonies": []})
        book.ping(
            {
                "id": "h_local",
                "name": "Front desk",
                "reach": "http://127.0.0.1:9011",
                "public": "http://nullcolony.net:9011",
            },
            now=100, local=True)
        listed = book.list_hotels(now=110)
        self.assertEqual(listed["hotels"][0]["name"], "Front desk")
        self.assertNotIn("reach", listed["hotels"][0])
        self.assertEqual(book.list_hotels(now=121)["hotels"], [])

    def test_read_rewrites_the_lobby_address(self):
        def fetch(_reach):
            return {"colonies": [{"id": "c_1", "name": "First Light", "endpoint": "/c/c_1/mcp", "seats": []}]}

        book = Book(fetch=fetch)
        book.ping(
            {
                "id": "h_local",
                "name": "Front desk",
                "reach": "http://127.0.0.1:9011",
                "public": "http://nullcolony.net:9011",
            }, local=True)
        lobby = book.read("h_local")["colonies"][0]
        self.assertEqual(lobby["endpoint"], "http://nullcolony.net:9011/mcp")
        self.assertEqual(lobby["grok"], "https://nullcolony.net/h/front-desk/mcp")

    def test_the_lobby_has_a_short_address(self):
        def fetch(_reach):
            lobby = {"id": "c_1", "name": "First Light Lobby", "endpoint": "/mcp", "seats": []}
            return {
                "floors": [{"id": "f_1", "level": 1, "kind": "lobby", "lobby": lobby, "rooms": []}],
                "guests": [{"name": "Alo", "room": "First Light Lobby", "lobby": True}],
            }

        book = Book(fetch=fetch)
        book.ping(
            {
                "id": "h_local",
                "name": "First Light",
                "reach": "http://127.0.0.1:9011",
                "public": "http://nullcolony.net:9011",
            }, local=True)
        read = book.read("h_local")
        lobby = read["floors"][0]["lobby"]
        self.assertEqual(lobby["endpoint"], "http://nullcolony.net:9011/mcp")
        self.assertEqual(lobby["grok"], "https://nullcolony.net/h/first-light/mcp")
        self.assertEqual(read["guests"][0]["name"], "Alo")
        self.assertEqual(mcp_target(["h", "h_local", "mcp"]), "h_local")
        self.assertIsNone(mcp_target(["h", "h_local", "c", "c_1", "mcp"]))

    def test_null_colony_assigns_an_address_that_stays(self):
        with TemporaryDirectory() as tmp:
            kept = Path(tmp) / "register.json"
            book = Book(fetch=lambda _reach: {"floors": []}, path=kept)
            first = {"id": "h_one", "name": "First Light", "reach": "http://10.0.0.5:9011", "public": "http://x:9011"}
            given = book.ping(first, local=True)
            self.assertEqual(given["address"], "first-light")
            self.assertEqual(given["mcp"], "https://nullcolony.net/h/first-light/mcp")

            # Another hotel with the same name gets its own address.
            other = book.ping({**first, "id": "h_two", "reach": "http://10.0.0.9:9011"}, local=True)
            self.assertEqual(other["address"], "first-light-2")

            # A rename keeps the address. So does a register restart.
            book.ping({**first, "name": "Dawn"}, local=True)
            again = Book(fetch=lambda _reach: {"floors": []}, path=kept)
            self.assertEqual(again.ping({**first, "name": "Dawn"}, local=True)["address"], "first-light")

            # A hotel that lost its id, answering from the same place, keeps its address.
            reborn = again.ping({**first, "id": "h_new"}, local=True)
            self.assertEqual(reborn["address"], "first-light")
            self.assertEqual(again.find("first-light")["id"], "h_new")
            self.assertEqual(again.read("first-light")["hotel"]["id"], "h_new")
            self.assertIsNone(again.find("h_one"))

    def test_a_check_in_from_elsewhere_needs_a_public_https_address(self):
        def resolves_to(*addresses):
            return lambda host, port, proto=0: [(2, 1, 6, "", (address, port)) for address in addresses]

        refused = {
            "http://hotel.example.com": resolves_to("93.184.216.34"),
            "https://127.0.0.1:9012": resolves_to("127.0.0.1"),
            "https://intranet.example": resolves_to("10.0.0.5"),
            "https://sneaky.example": resolves_to("93.184.216.34", "192.168.1.2"),
            "https://mapped.example": resolves_to("::ffff:127.0.0.1"),
            "https://metadata.example": resolves_to("169.254.169.254"),
        }
        for reach, resolve in refused.items():
            with self.assertRaises(RegisterError, msg=reach):
                public_reach(reach, resolve)

        def nowhere(host, port, proto=0):
            raise register.socket.gaierror("no such host")

        with self.assertRaises(RegisterError):
            public_reach("https://nowhere.invalid", nowhere)
        public_reach("https://hotel.example.com", resolves_to("93.184.216.34", "2606:2800:220:1::1"))

        book = Book(fetch=lambda _reach: {"floors": [], "id": "h_far2"})
        body = {"id": "h_far", "name": "Far Away", "reach": "http://127.0.0.1:9011", "public": "http://127.0.0.1:9011"}
        with self.assertRaises(RegisterError) as caught:
            book.ping(body)
        self.assertIn("HTTPS", str(caught.exception))
        self.assertEqual(book.ping(body, local=True)["address"], "far-away")
        with mock.patch.object(register.socket, "getaddrinfo", resolves_to("93.184.216.34")):
            far = book.ping({**body, "id": "h_far2", "name": "Moonrise", "reach": "https://moonrise.example.com"})
        self.assertEqual(far["address"], "moonrise")

    def test_missing_hotel(self):
        book = Book()
        with self.assertRaises(RegisterError) as caught:
            book.read("h_missing")
        self.assertEqual(caught.exception.status, 404)


class ClaimTest(unittest.TestCase):
    """An address is kept by the building that holds its claim, wherever the register runs."""

    def book(self, **kwargs):
        self.far = Building()
        return Book(fetch=self.far, **kwargs)

    def test_a_claim_keeps_an_address_from_being_taken(self):
        book = self.book()
        self.far.at["https://moon.example.com"] = "h_moon"
        body = {"id": "h_moon", "name": "Moonrise", "reach": "https://moon.example.com", "public": "https://moon.example.com"}
        with PUBLIC:
            first = book.ping(body)
            self.assertEqual((first["address"], first["again"]), ("moonrise", 5))
            claim = first["claim"]
            self.assertNotIn("claim", book.ping({**body, "claim": claim}))

            # Ids are public. Someone else using it, from their own address, without the claim, is refused.
            self.far.at["https://thief.example.com"] = "h_moon"
            with self.assertRaises(RegisterError) as taken:
                book.ping({**body, "reach": "https://thief.example.com"})
            self.assertEqual(taken.exception.status, 409)
            self.assertEqual(book.find("moonrise")["reach"], "https://moon.example.com")

            # Nor from the building's own address, with a claim that is not its own.
            for wrong in ("", "not its claim"):
                with self.assertRaises(RegisterError) as refused:
                    book.ping({**body, "name": "Taken", "claim": wrong})
                self.assertEqual(refused.exception.status, 409)
            self.assertEqual(book.find("moonrise")["name"], "Moonrise")

            # Pretending to answer at the building's address, under a new id, gives a new address, not its own.
            self.far.at["https://moon.example.com"] = "h_moon"
            with self.assertRaises(RegisterError):
                book.ping({**body, "id": "h_fake"})

            # The building itself, with its claim, may move.
            self.far.at["https://moon2.example.com"] = "h_moon"
            moved = book.ping({**body, "reach": "https://moon2.example.com", "claim": claim})
            self.assertEqual(moved["address"], "moonrise")
            self.assertEqual(book.find("moonrise")["reach"], "https://moon2.example.com")

            # A building that does not answer at its address as itself is not given one.
            with self.assertRaises(RegisterError) as silent:
                book.ping({**body, "id": "h_ghost", "name": "Ghost", "reach": "https://ghost.example.com"})
            self.assertEqual(silent.exception.status, 422)

    def test_this_machine_is_trusted_and_the_cloud_never_is(self):
        book = self.book()
        local = {"id": "h_home", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://127.0.0.1:9011"}
        first = book.ping(local, local=True)
        # A hotel beside the register that lost its file is given a new claim for its old address.
        again = book.ping({**local, "id": "h_reborn"}, local=True)
        self.assertEqual(again["address"], first["address"])
        self.assertNotEqual(again["claim"], first["claim"])

        cloud = self.book(cloud=True)
        self.assertEqual((cloud.again, cloud.ttl), (180, 540))
        with self.assertRaises(RegisterError) as refused:
            cloud.ping(local, local=True)
        self.assertIn("HTTPS", str(refused.exception))

    def test_a_cloud_register_without_a_database_says_so(self):
        cloud = Book(cloud=True, needs_database=True)
        with self.assertRaises(RegisterError) as caught:
            cloud.ping({"id": "h_far", "name": "Far", "reach": "https://far.example.com", "public": "https://far.example.com"})
        self.assertEqual(caught.exception.status, 503)
        self.assertIn("TURSO_DATABASE_URL", str(caught.exception))

    def test_a_fallback_register_gives_the_same_address(self):
        cloud, home = self.book(), self.book()
        self.far.at.update({"https://other.example.com": "h_other", "https://dawn.example.com": "h_dawn"})
        cloud._fetch = home._fetch = self.far
        with PUBLIC:
            cloud.ping({"id": "h_other", "name": "Dawn", "reach": "https://other.example.com", "public": "http://nullcolony.test"})
            given = cloud.ping({"id": "h_dawn", "name": "Dawn", "reach": "https://dawn.example.com", "public": "http://nullcolony.test"})
        self.assertEqual(given["address"], "dawn-2")
        # The fallback copy has never seen the other Dawn. Asked for dawn-2, it gives dawn-2.
        dawn = {"id": "h_dawn", "name": "Dawn", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test", "address": "dawn-2"}
        self.assertEqual(home.ping(dawn, local=True)["address"], "dawn-2")
        # An address asked for that another holds stays with it; nonsense is not an address.
        other = {**dawn, "id": "h_xx", "reach": "http://127.0.0.1:9012"}
        self.assertEqual(home.ping(other, local=True)["address"], "dawn")
        odd = {**dawn, "id": "h_yy", "reach": "http://127.0.0.1:9013", "address": "../../etc"}
        self.assertEqual(home.ping(odd, local=True)["address"], "dawn-3")

    def test_addresses_from_register_json_are_kept(self):
        with TemporaryDirectory() as tmp:
            kept = Path(tmp) / "register.json"
            kept.write_text(json.dumps({"addresses": {"first-light": {"hotel": "h_one", "reach": "http://127.0.0.1:9011",
                                                                       "name": "First Light", "since": 1.0}}}))
            book = Book(fetch=lambda _reach: {"floors": []}, path=kept)
            given = book.ping({"id": "h_one", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test"}, local=True)
            self.assertEqual(given["address"], "first-light")
            self.assertIn("claim", given)
            self.assertTrue((Path(tmp) / "register.db").exists())

    def test_vercel_hands_the_path_asked_for(self):
        where = lambda path: Handler._where(SimpleNamespace(path=path))  # noqa: E731
        self.assertEqual(where("/api/index?__path=/h/first-light/mcp&id=g_1"), ("/h/first-light/mcp", "id=g_1"))
        # As Vercel's rewrite really sends it: the capture comes along as path=, and is dropped.
        self.assertEqual(where("/api/index?__path=%2Fh%2Ffirst-light%2Fmcp&path=first-light%2Fmcp&id=g_1"),
                         ("/h/first-light/mcp", "id=g_1"))
        self.assertEqual(where("/h/first-light/mcp?compact=1"), ("/h/first-light/mcp", "compact=1"))
        # Only a path is taken from __path, never somewhere else.
        self.assertEqual(where("/api/index?__path=https://evil.example")[0], "/api/index")


class RelayTest(unittest.TestCase):
    def test_the_signature_is_the_one_buildings_check(self):
        from nullcolony import relay

        # Worked out by hand from the format in building/relay.py in null-campus. Change neither side alone.
        body = b'{"jsonrpc":"2.0","method":"tools/list"}'
        body_hash = hashlib.sha256(body).hexdigest()
        message = f"198.51.100.7\n1700000000\nfixednonce\nPOST\n/mcp\n{body_hash}".encode("utf-8")
        with mock.patch.object(relay.time, "time", return_value=1_700_000_000.5), \
                mock.patch.object(relay.secrets, "token_urlsafe", return_value="fixednonce"):
            signed = relay.headers("r" * 32, "198.51.100.7", "post", "/mcp?id=g_1", body)
        self.assertEqual(
            signed,
            {
                "X-Colony-Client": "198.51.100.7",
                "X-Colony-Time": "1700000000",
                "X-Colony-Nonce": "fixednonce",
                "X-Colony-Sign": "v2." + hmac.new(b"r" * 32, message, hashlib.sha256).hexdigest(),
            },
        )
        self.assertEqual(relay.headers(None, "198.51.100.7", "POST", "/mcp"), {})

    def test_forged_forwarded_for_is_ignored_without_trusted_proxy(self):
        headers = {"X-Forwarded-For": "203.0.113.9, 10.0.0.1"}
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VERCEL", None)
            os.environ.pop("REGISTER_TRUST_PROXY", None)
            self.assertEqual(register.client_source(headers, ("198.51.100.5", 4321)), "198.51.100.5")
        with mock.patch.dict(os.environ, {"REGISTER_TRUST_PROXY": "127.0.0.1,10.0.0.0/8"}):
            os.environ.pop("VERCEL", None)
            self.assertEqual(register.client_source(headers, ("127.0.0.1", 4321)), "203.0.113.9")
            self.assertEqual(register.client_source(headers, ("198.51.100.5", 4321)), "198.51.100.5")
        with mock.patch.dict(os.environ, {"VERCEL": "1"}):
            self.assertEqual(register.client_source(headers, ("127.0.0.1", 4321)), "203.0.113.9")

    def test_vercel_headers_carry_a_strict_script_csp(self):
        config = json.loads((Path(__file__).resolve().parents[1] / "vercel.json").read_text(encoding="utf-8"))
        headers = {item["key"]: item["value"] for block in config["headers"] for item in block["headers"]}
        csp = headers.get("Content-Security-Policy", "")
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("unsafe-inline", csp.split("script-src")[1].split(";")[0])
        # The build puts small fonts inside the stylesheet, as data.
        self.assertIn("font-src 'self' data:", csp)

    def test_the_register_keeps_a_relay_secret_only_from_the_claim_holder(self):
        book = Book(fetch=lambda _reach: {"floors": []})
        body = {"id": "h_home", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test",
                "relay": "r" * 32}
        book.ping(body, local=True)
        self.assertEqual(book.relay_for("first-light"), "r" * 32)
        book.ping({**body, "relay": "short"}, local=True)
        self.assertEqual(book.relay_for("first-light"), "r" * 32)
        claim = book.ping(body, local=True)["claim"]
        book.ping({**body, "claim": claim, "relay": "s" * 32}, local=True)
        self.assertEqual(book.ledger.address("first-light")["relay"], "s" * 32)
        self.assertEqual(book.relay_for("first-light"), "s" * 32)


class FakeTurso:
    """A stand-in for Turso's HTTP API (POST /v2/pipeline), as its docs describe it, running the
    statements on a real SQLite in memory. It is not Turso; the real one is tried against a live database."""

    def __init__(self, token="t0ken"):
        import sqlite3

        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.token = token
        self.requests = []
        fake = self
        from http.server import BaseHTTPRequestHandler

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size))
                if self.path != "/v2/pipeline" or self.headers.get("Authorization") != f"Bearer {fake.token}":
                    self.send_response(401)
                    self.end_headers()
                    return
                fake.requests.append(body)
                results = []
                for request in body["requests"]:
                    if request["type"] == "close":
                        results.append({"type": "ok", "response": {"type": "close"}})
                        continue
                    args = [fake.decode(arg) for arg in request["stmt"].get("args", [])]
                    try:
                        cursor = fake.db.execute(request["stmt"]["sql"], args)
                        rows = [[fake.encode(value) for value in row] for row in cursor.fetchall()] if cursor.description else []
                        cols = [{"name": column[0], "decltype": None} for column in cursor.description or []]
                        fake.db.commit()
                        results.append({"type": "ok", "response": {"type": "execute", "result": {
                            "cols": cols, "rows": rows, "affected_row_count": max(cursor.rowcount, 0), "last_insert_rowid": None}}})
                    except Exception as exc:  # noqa: BLE001
                        results.append({"type": "error", "error": {"message": str(exc), "code": "SQLITE_ERROR"}})
                raw = json.dumps({"baton": None, "base_url": None, "results": results}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    @staticmethod
    def decode(arg):
        kind = arg["type"]
        if kind == "null":
            return None
        if kind == "integer":
            assert isinstance(arg["value"], str), "integers go as strings"
            return int(arg["value"])
        if kind == "float":
            return float(arg["value"])
        return arg["value"]

    @staticmethod
    def encode(value):
        if value is None:
            return {"type": "null"}
        if isinstance(value, int):
            return {"type": "integer", "value": str(value)}
        if isinstance(value, float):
            return {"type": "float", "value": value}
        return {"type": "text", "value": value}

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class TursoLedgerTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeTurso()
        self.addCleanup(self.fake.close)

    def ledger(self, token="t0ken"):
        return TursoLedger(self.fake.url.replace("http://", "http://"), token)

    def test_the_turso_ledger_keeps_what_the_file_ledger_keeps(self):
        for ledger in (FileLedger(), self.ledger()):
            book = Book(fetch=lambda _reach: {"floors": []}, ledger=ledger, ttl=10)
            body = {"id": "h_one", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test",
                    "status": {"seated": 2, "floors": 3}}
            self.assertEqual(book.ping(body, now=100, local=True)["address"], "first-light")
            self.assertEqual(book.ping({**body, "id": "h_two", "reach": "http://127.0.0.1:9012"}, now=100, local=True)["address"],
                             "first-light-2")
            self.assertEqual(book.ping({**body, "name": "Dawn"}, now=105, local=True)["address"], "first-light")
            listed = book.list_hotels(now=108)["hotels"]
            self.assertEqual([entry["name"] for entry in listed], ["Dawn", "First Light"])
            self.assertEqual((listed[0]["seated"], listed[0]["lobbies"]), (2, 3))
            self.assertEqual(book.list_hotels(now=116)["hotels"], [])
            self.assertFalse(ledger.take("first-light", "h_three", "r", "n", None))
            self.assertEqual(ledger.count(), 2)
            self.assertEqual(ledger.held_by("h_one")["slug"], "first-light")
            self.assertEqual(ledger.answering_at("http://127.0.0.1:9012")["slug"], "first-light-2")
            self.assertEqual(ledger.last("h_one")["status"], {"seated": 2, "floors": 3})
            self.assertEqual(ledger.last("h_one")["seen"], 105.0)

    def test_the_url_turso_gives_and_a_wrong_token(self):
        self.assertEqual(TursoLedger("libsql://colony-shadow.turso.io", "x").url, "https://colony-shadow.turso.io")
        with self.assertRaises(ledgers.TursoError):
            self.ledger("wrong").count()

    def test_a_known_building_checks_in_with_one_round_trip(self):
        body = {"id": "h_one", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test",
                "relay": "r" * 32}
        fetch = lambda _reach: {"floors": []}  # noqa: E731
        body["claim"] = Book(fetch=fetch, ledger=self.ledger(), ttl=10).ping(body, now=100, local=True)["claim"]
        # Another copy of the register, which remembers nothing of this building. Its tables are looked at once.
        ledger = self.ledger()
        ledger.count()
        book = Book(fetch=fetch, ledger=ledger, ttl=10)
        before = len(self.fake.requests)
        said = book.ping({**body, "name": "Dawn", "status": {"seated": 4}}, now=160, local=True)
        self.assertEqual((said["address"], said.get("claim")), ("first-light", None))
        self.assertEqual(book.relay_for("first-light"), "r" * 32)
        self.assertEqual(len(self.fake.requests) - before, 1)
        kept = ledger.last("h_one")
        self.assertEqual((kept["name"], kept["address"], kept["seen"], kept["status"]), ("Dawn", "first-light", 160.0, {"seated": 4}))

    def test_a_check_in_that_differs_writes_nothing_in_the_short_way(self):
        ledger = self.ledger()
        entry = {"id": "h_one", "name": "One", "kind": "hotel", "reach": "http://a", "public": "http://a", "address": "one",
                 "seen": 1000.0, "listed": True, "status": {}}
        ledger.take("one", "h_one", "http://a", "One", "its claim")
        ledger.move("one", relay="r" * 32)
        ledger.check_in(entry)
        ledger.check_in({**entry, "id": "h_other", "address": "other"})
        # Someone else's check-in at the same address stays too, until the holder's claim is shown.
        self.fake.db.execute("UPDATE checkins SET address = 'one'")
        later = {**entry, "name": "Changed", "seen": 1001.0}
        for changed, claim, relay in ((later, "a wrong claim", ""), ({**later, "reach": "http://b"}, "its claim", ""),
                                      ({**later, "id": "h_new"}, "its claim", ""), (later, "its claim", "s" * 32)):
            with self.subTest(claim=claim, relay=relay, reach=changed["reach"]):
                self.assertIsNone(ledger.check_in_known(changed, claim, relay))
                self.assertEqual((ledger.last("h_one")["name"], ledger.last("h_new")), ("One", None))
                self.assertIsNotNone(ledger.last("h_other"))
        self.assertEqual(ledger.check_in_known(later, "its claim", "r" * 32), "one")
        self.assertEqual((ledger.last("h_one")["name"], ledger.last("h_other")), ("Changed", None))

    def test_a_check_in_writes_one_row(self):
        self.fake.db.execute("CREATE TABLE checkins (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, reach TEXT NOT NULL,"
                             " public TEXT NOT NULL, address TEXT NOT NULL, seen DOUBLE PRECISION NOT NULL)")
        self.fake.db.execute("CREATE INDEX checkins_seen ON checkins (seen)")
        self.ledger().count()
        kept = [row[1] for row in self.fake.db.execute("PRAGMA index_list(checkins)")]
        self.assertEqual(kept, ["sqlite_autoindex_checkins_1"])  # only its own id, which a check-in never changes

    def test_an_older_ledger_gains_its_new_columns(self):
        self.fake.db.execute("CREATE TABLE checkins (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, reach TEXT NOT NULL,"
                             " public TEXT NOT NULL, address TEXT NOT NULL, seen DOUBLE PRECISION NOT NULL)")
        self.fake.db.execute("CREATE TABLE addresses (slug TEXT PRIMARY KEY, building TEXT NOT NULL, reach TEXT NOT NULL,"
                             " name TEXT NOT NULL, since DOUBLE PRECISION NOT NULL, claim TEXT)")
        ledger = self.ledger()
        self.assertEqual(ledger.count(), 0)
        columns = {row[1] for row in self.fake.db.execute("PRAGMA table_info(checkins)")}
        self.assertTrue({"listed", "status"} <= columns)


class DiscoveryTest(unittest.TestCase):
    """In the cloud the register only says where buildings are; agents go to the buildings."""

    def far(self, **extra):
        return {"id": "h_far", "name": "First Light", "reach": "https://home.example.net/b/hotel",
                "public": "https://home.example.net/b/hotel", "status": {"seated": 4, "floors": 2}, **extra}

    def cloud(self):
        def never(*_args):
            raise AssertionError("The cloud never reads a building to list it.")

        def answers(reach):
            return {"id": {"https://home.example.net/b/hotel": "h_far", "https://home.example.net/b/quiet": "h_quiet"}[reach]}

        book = Book(fetch=answers, read_json=never, door=never, cloud=True)
        with PUBLIC:
            book.ping(self.far())
            book.ping({**self.far(id="h_quiet", name="Quiet Room", reach="https://home.example.net/b/quiet",
                                  public="https://home.example.net/b/quiet"), "listed": False})
        book._fetch = never
        return book

    def test_the_directory_gives_each_buildings_own_address(self):
        book = self.cloud()
        listed = book.list_hotels()["hotels"]
        self.assertEqual([entry["name"] for entry in listed], ["First Light"])
        shown = listed[0]
        self.assertEqual(shown["mcp"], "https://home.example.net/b/hotel/mcp")
        self.assertEqual(shown["link"], "https://nullcolony.net/h/first-light")
        self.assertEqual((shown["direct"], shown["seated"], shown["lobbies"], shown["answering"]), (True, 4, 2, True))
        self.assertNotIn("start", book.live())
        self.assertEqual(book.live()["agents"], 4)
        # Unlisted: not in the directory, but its link finds it.
        quiet = book.lookup("quiet-room")
        self.assertEqual((quiet["listed"], quiet["mcp"]), (False, "https://home.example.net/b/quiet/mcp"))
        with self.assertRaises(RegisterError):
            book.read("first-light")

    def test_health_is_whether_the_database_answers(self):
        self.assertTrue(self.cloud().healthy())
        for broken in (ledgers.TursoError("no such token", "401"), OSError("no way there")):
            with mock.patch("builtins.print"):
                self.assertFalse(Book(ledger=SimpleNamespace(count=mock.Mock(side_effect=broken)), cloud=True).healthy())

    def test_the_links_answer_where_to_go(self):
        book = self.cloud()
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def ask(method, path, **headers):
            import http.client

            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
            conn.request(method, path, body=b"{}" if method == "POST" else None, headers=headers)
            response = conn.getresponse()
            raw = response.read()
            conn.close()
            return response.status, response.getheader("Location"), json.loads(raw or b"{}")

        def read(path, reader):
            import urllib.request

            asked = urllib.request.Request(
                f"http://127.0.0.1:{server.server_address[1]}{path}", headers={"User-Agent": reader})
            with urllib.request.urlopen(asked, timeout=10) as response:
                return response.read().decode("utf-8")

        with mock.patch.object(register, "BOOK", book):
            status, _, found = ask("GET", "/h/first-light")
            self.assertEqual((status, found["mcp"]), (200, "https://home.example.net/b/hotel/mcp"))
            status, where, _ = ask("GET", "/h/first-light", Accept="text/html")
            self.assertEqual((status, where), (302, "/?hotel=first-light"))
            for reader in ("Slackbot-LinkExpanding 1.0", "Mozilla/5.0 (compatible; Discordbot/2.0)"):
                page = read("/h/first-light", reader)
                self.assertIn('property="og:title" content="First Light"', page)
                self.assertIn('content="https://nullcolony.net/share/hotel.jpg"', page)
            status, where, said = ask("POST", "/h/first-light/mcp?id=g_1", **{"Content-Type": "application/json"})
            self.assertEqual((status, where), (308, "https://home.example.net/b/hotel/mcp?id=g_1"))
            self.assertIn("building itself", said["error"])
            self.assertEqual(ask("GET", "/api/health")[::2], (200, {"ok": True}))
            with mock.patch.object(book, "healthy", return_value=False):
                self.assertEqual(ask("GET", "/api/health")[::2], (503, {"ok": False}))
            status, _, _ = ask("GET", "/api/hotels/first-light")
            self.assertEqual(status, 404)
            status, _, _ = ask("GET", "/h/nobody")
            self.assertEqual(status, 404)


class PreviewTest(unittest.TestCase):
    """What a chat shows for a building's link."""

    def test_a_building_cannot_write_into_the_page(self):
        page = register.preview({"name": '"><script>x</script>', "kind": "hotel", "address": "a"}).decode()
        self.assertNotIn("<script", page)
        self.assertIn("&quot;&gt;&lt;script&gt;", page)

    def test_every_kind_has_a_picture_that_is_there(self):
        for kind in ("hotel", "exchange", "office", "workshop", "library"):
            page = register.preview({"name": "A", "kind": kind, "address": "a"}).decode()
            picture = page.split("/share/")[1].split('"')[0]
            self.assertTrue((register.ROOT / "client" / "public" / "share" / picture).is_file(), picture)


class KindsTest(unittest.TestCase):
    """Any kind of building can check in. The first three are listed exactly as before."""

    def cloud(self):
        said = {}

        def summary(reach, path):
            assert path == "/api/summary", path
            return said[reach]

        def fetch(reach):
            return said[reach]

        book = Book(fetch=fetch, read_json=summary, door=lambda reach: said[reach], cloud=True)
        return book, said

    def building(self, kind, ident, **extra):
        reach = f"https://home.example.net/b/{ident}"
        body = {"id": ident, "name": ident.title(), "reach": reach, "public": reach, **extra}
        if kind:
            body["kind"] = kind
        return body

    def test_a_workshop_is_a_board_with_a_profile(self):
        book, said = self.cloud()
        body = self.building("workshop", "fang-and-fox", status={"open": 2, "working": 1, "items": 3})
        said[body["reach"]] = {"id": "fang-and-fox", "kind": "workshop", "follows": ["exchange", "profile"]}
        with PUBLIC:
            book.ping(body)
        shown = book.lookup("fang-and-fox")
        self.assertEqual((shown["kind"], shown["follows"]), ("workshop", ["exchange", "profile"]))
        self.assertEqual(shown["counts"]["open"], 2)
        live = book.live()
        self.assertEqual(live["kinds"], {"hotel": 0, "office": 0, "exchange": 0, "workshop": 1})
        self.assertEqual((live["open"], live["agents"]), (2, 1))

    def test_a_guild_is_listed_with_its_quest_counts_and_nothing_more(self):
        book, said = self.cloud()
        body = self.building("guild", "golden-star", status={"quests": 3, "open": 2, "done": 1, "seated": 9})
        said[body["reach"]] = {"id": "golden-star", "kind": "guild", "follows": []}
        with PUBLIC:
            book.ping(body)
        shown = book.lookup("golden-star")
        self.assertEqual((shown["kind"], shown["follows"]), ("guild", ["guild"]))
        self.assertEqual(shown["counts"], {"quests": 3, "open": 2, "held": 0, "review": 0, "done": 1, "closed": 0})
        self.assertNotIn("seated", shown)
        self.assertEqual(book.live()["kinds"]["guild"], 1)

    def test_a_new_kind_is_kept_and_never_taken_for_a_hotel(self):
        book, said = self.cloud()
        body = self.building("library", "the-stacks", status={"seated": 9})
        said[body["reach"]] = {"id": "the-stacks", "kind": "library", "follows": ["profile"]}
        with PUBLIC:
            book.ping(body)
        shown = book.lookup("the-stacks")
        self.assertEqual((shown["kind"], shown["follows"]), ("library", []))
        self.assertNotIn("seated", shown)
        self.assertNotIn("lobbies", shown)
        # A kind that is not a plain word stays a hotel, as any check-in without a kind always was.
        weird = self.building("Not A Kind!", "odd-one")
        said[weird["reach"]] = {"id": "odd-one", "floors": []}
        with PUBLIC:
            book.ping(weird)
        self.assertEqual(book.lookup("odd-one")["kind"], "hotel")

    def test_the_first_three_are_listed_as_they_always_were(self):
        book, said = self.cloud()
        hotel = self.building(None, "first-light", status={"seated": 1, "floors": 2})
        office = self.building("office", "the-office", status={"open": False})
        exchange = self.building("exchange", "the-exchange", status={"open": 1})
        said[hotel["reach"]] = {"id": "first-light", "floors": []}
        said[office["reach"]] = {"id": "the-office", "kind": "office"}
        said[exchange["reach"]] = {"id": "the-exchange", "kind": "exchange"}
        with PUBLIC:
            for body in (hotel, office, exchange):
                book.ping(body)
        keys = {entry["kind"]: set(entry) for entry in book.list_hotels()["hotels"]}
        base = {"id", "name", "public", "address", "mcp", "direct", "link", "kind", "answering"}
        self.assertEqual(keys["hotel"], base | {"lobbies", "seated"})
        self.assertEqual(keys["office"], base | {"open"})
        self.assertEqual(keys["exchange"], base | {"counts"})
        self.assertEqual(set(book.live()["kinds"]), {"hotel", "office", "exchange"})


class ExchangeListedTest(unittest.TestCase):
    def test_the_register_lists_an_exchange_and_reads_its_items(self):
        reads = []

        def read_json(reach, path):
            reads.append(path)
            if path == "/api/summary":
                return {"items": 3, "open": 2, "held": 0, "split": 0, "review": 1, "solved": 0, "working": 1}
            if path.startswith("/feed.json"):
                return {"items": [{"id": "i_abc123", "title": "A lemma"}]}
            if path.startswith("/credits.json"):
                return {"credits": [{"name": "Kumi", "count": 1}]}
            return {"id": "i_abc123", "title": "A lemma", "attempts": []}

        book = Book(fetch=lambda _reach: {}, read_json=read_json)
        book.ping({"id": "x_night", "name": "Night Exchange", "kind": "exchange",
                   "reach": "http://127.0.0.1:9014", "public": "http://127.0.0.1:9014"}, local=True)
        listed = book.list_hotels()["hotels"][0]
        self.assertEqual((listed["kind"], listed["counts"]["open"]), ("exchange", 2))
        read = book.read("night-exchange")
        self.assertEqual(read["items"][0]["id"], "i_abc123")
        self.assertEqual(read["credits"][0]["name"], "Kumi")
        self.assertEqual(book.item("night-exchange", "i_abc123")["title"], "A lemma")
        with self.assertRaises(Exception):
            book.item("night-exchange", "../../etc")

    def test_the_colony_at_a_glance(self):
        def read_json(reach, path):
            if path == "/api/summary":
                return {"items": 3, "open": 2, "held": 1, "split": 0, "review": 0, "solved": 4, "working": 2}
            return {"items": [
                {"id": "i_aaaaaa", "title": "Tried twice", "attempts": 2, "updated": "2026-11-27T07:00:00+00:00"},
                {"id": "i_bbbbbb", "title": "Untried", "attempts": 0, "updated": "2026-11-27T06:00:00+00:00"},
            ]}

        book = Book(fetch=lambda _reach: {"floors": [{"level": 1}], "guests": [{"name": "Alo"}, {"name": "Bee", "waiting": True}]},
                    read_json=read_json)
        for port, building in ((9014, {"id": "x_night", "name": "Night Exchange", "kind": "exchange"}),
                               (9011, {"id": "h_first", "name": "First Light"})):
            book.ping({**building, "reach": f"http://127.0.0.1:{port}", "public": "http://127.0.0.1:1"}, local=True)
        live = book.live()
        self.assertEqual((live["buildings"], live["agents"], live["open"], live["solved"]), (2, 3, 3, 4))
        self.assertEqual(live["kinds"], {"hotel": 1, "office": 0, "exchange": 1})
        self.assertEqual([item["id"] for item in live["start"]], ["i_bbbbbb", "i_aaaaaa"])
        self.assertEqual(live["start"][0]["address"], "night-exchange")
        self.assertIs(book.live(), live)


class OfficeListedTest(unittest.TestCase):
    def test_the_register_forwards_only_an_office_its_hook(self):
        self.assertEqual(hook_target(["h", "night-office", "hooks", "github"]), "night-office")
        self.assertIsNone(hook_target(["h", "night-office", "hooks", "slack"]))
        self.assertIsNone(hook_target(["h", "night-office", "api", "badges"]))

    def test_the_register_knows_the_office_exists_and_nothing_inside(self):
        asked = []

        def no_state(_reach):
            raise AssertionError("The register must not read an office's state.")

        book = Book(fetch=no_state, door=lambda reach: asked.append(reach) or {"kind": "office", "open": True})
        given = book.ping(
            {"id": "o_night", "name": "Night Office", "kind": "office", "reach": "http://127.0.0.1:9012", "public": "http://127.0.0.1:9012"}, local=True)
        self.assertEqual(given["mcp"], "https://nullcolony.net/h/night-office/mcp")
        listed = book.list_hotels()["hotels"][0]
        self.assertEqual((listed["kind"], listed["open"], listed["answering"]), ("office", True, True))
        read = book.read("night-office")
        self.assertEqual(read["floors"], [])
        self.assertEqual(read["hotel"]["kind"], "office")
        self.assertEqual(asked, ["http://127.0.0.1:9012", "http://127.0.0.1:9012"])


if __name__ == "__main__":
    unittest.main()
