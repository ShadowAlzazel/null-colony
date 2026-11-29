"""The register remembers hotels that ping, and reads their lobbies live."""

import json
import os
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory

from unittest import mock

from nullcolony.register import http as register
from nullcolony.checkin import CheckIn
from nullcolony.register.http import Book, Handler, RegisterError, mcp_target, public_reach
from http.server import ThreadingHTTPServer
from nullcolony.register import ledger as ledgers
from nullcolony.register.ledger import FileLedger, Pocket, PocketLedger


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
        self.assertEqual((cloud.again, cloud.ttl), (60, 180))
        with self.assertRaises(RegisterError) as refused:
            cloud.ping(local, local=True)
        self.assertIn("HTTPS", str(refused.exception))

    def test_a_cloud_register_without_a_database_says_so(self):
        cloud = Book(cloud=True, needs_database=True)
        with self.assertRaises(RegisterError) as caught:
            cloud.ping({"id": "h_far", "name": "Far", "reach": "https://far.example.com", "public": "https://far.example.com"})
        self.assertEqual(caught.exception.status, 503)
        self.assertIn("POCKETBASE_URL", str(caught.exception))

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
        self.assertEqual(where("/h/first-light/mcp?compact=1"), ("/h/first-light/mcp", "compact=1"))
        # Only a path is taken from __path, never somewhere else.
        self.assertEqual(where("/api/index?__path=https://evil.example")[0], "/api/index")


class RelayTest(unittest.TestCase):
    def test_a_building_believes_only_a_visitor_the_register_signed(self):
        from nullcolony import relay

        secret = relay.new_secret()
        signed = relay.headers(secret, "198.51.100.7", "POST", "/mcp?id=g_1")

        def asked(headers, client="127.0.0.1", path="/mcp?id=g_1", method="POST"):
            return SimpleNamespace(headers=headers, client_address=(client, 1), path=path, command=method)

        self.assertEqual(relay.visitor(asked({**signed, "X-Forwarded-For": "203.0.113.1"}), secret), "198.51.100.7")
        # Forged, for another path, for another building, or stale: the connection's own word is used.
        forged = {**signed, relay.CLIENT: "192.0.2.99"}
        self.assertEqual(relay.visitor(asked({**forged, "X-Forwarded-For": "203.0.113.1"}), secret), "203.0.113.1")
        self.assertIsNone(relay.vouched(asked(signed, path="/api/enter"), secret))
        self.assertIsNone(relay.vouched(asked(signed), relay.new_secret()))
        with mock.patch.object(relay.time, "time", return_value=int(signed[relay.MOMENT]) + 600):
            self.assertIsNone(relay.vouched(asked(signed), secret))
        self.assertEqual(relay.visitor(asked({}), secret), "127.0.0.1")

    def test_the_register_keeps_a_relay_secret_only_from_the_claim_holder(self):
        book = Book(fetch=lambda _reach: {"floors": []})
        body = {"id": "h_home", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test",
                "relay": "r" * 32}
        book.ping(body, local=True)
        self.assertEqual(book.relay_for("first-light"), "r" * 32)
        book.ping({**body, "relay": "short"}, local=True)
        self.assertEqual(book.relay_for("first-light"), "r" * 32)


class CheckInTest(unittest.TestCase):
    def test_a_building_checks_in_with_the_cloud_and_its_fallback(self):
        record = {"id": "x_night", "name": "Night Exchange"}
        sent = []

        def post(url, body):
            sent.append((url, dict(body)))
            if url.startswith("https://nullcolony.net"):
                return {"address": "night-exchange", "mcp": "https://nullcolony.net/h/night-exchange/mcp", "claim": "c1", "again": 30}
            return {"address": "night-exchange", "mcp": "https://nullcolony.net/h/night-exchange/mcp", "claim": "c2", "again": 5}

        keep = lambda **changes: record.update(changes)  # noqa: E731
        building = CheckIn("Exchange", "exchange", lambda: dict(record), keep, "http://127.0.0.1:9014", None, post=post)
        with mock.patch.dict(os.environ, {"REGISTER_URL": "https://nullcolony.net, http://127.0.0.1:9020"}):
            from nullcolony.checkin import registers
            cloud, home = registers()
            # Without a public address, the cloud is skipped, and said so; the copy here is not.
            self.assertEqual(building.once(cloud, True), 300)
            self.assertEqual(building.once(home, False), 5)
            self.assertEqual(sent[-1][1]["reach"], "http://127.0.0.1:9014")
            self.assertEqual(record["claims"], {"http://127.0.0.1:9020": "c2"})

            building.public_url = "https://home.example.com/b/exchange"
            self.assertEqual(building.once(cloud, True), 30)
            self.assertEqual((sent[-1][1]["reach"], sent[-1][1]["kind"]), ("https://home.example.com/b/exchange", "exchange"))
            self.assertEqual(sent[-1][1]["address"], "night-exchange")
            self.assertEqual(record["claims"], {"http://127.0.0.1:9020": "c2", "https://nullcolony.net": "c1"})
            building.once(home, False)
            self.assertEqual(sent[-1][1]["claim"], "c2")
            # One relay secret, made once, sent to every register.
            self.assertEqual({body["relay"] for _url, body in sent}, {record["relay"]})


class FakePocketBase:
    """A small stand-in for PocketBase's REST API, as its docs describe it (v0.42): enough to test the
    register's client. It is not PocketBase; the real one is tried against a live instance."""

    def __init__(self):
        self.collections: dict[str, dict] = {}
        self.records: dict[str, dict[str, dict]] = {}
        self.accounts = {"superuser": ("root@example.com", "root-password")}
        self.tokens: dict[str, str] = {}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self.handler())
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def handler(self):
        fake = self
        from http.server import BaseHTTPRequestHandler
        from urllib.parse import parse_qs, urlparse

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def reply(self, status, payload=None):
                body = json.dumps(payload if payload is not None else {}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def body(self):
                size = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(size) or b"{}")

            def who(self):
                return fake.tokens.get(self.headers.get("Authorization") or "")

            def handle_any(self, method):
                url = urlparse(self.path)
                parts = [part for part in url.path.split("/") if part]
                query = {key: values[0] for key, values in parse_qs(url.query).items()}
                if method == "POST" and len(parts) == 4 and parts[3] == "auth-with-password":
                    given = self.body()
                    role, password = fake.account(parts[2], given.get("identity"))
                    if role and given.get("password") == password:
                        token = f"t_{len(fake.tokens)}_{role}"
                        fake.tokens[token] = role
                        return self.reply(200, {"token": token})
                    return self.reply(400, {"message": "Failed to authenticate."})
                who = self.who()
                if who is None:
                    return self.reply(401, {"message": "The request requires valid record authorization token."})
                if parts == ["api", "collections"] and method == "POST":
                    if who != "superuser":
                        return self.reply(403, {"message": "Only superusers."})
                    made = self.body()
                    fake.collections[made["name"]] = made
                    fake.records[made["name"]] = {}
                    return self.reply(200, made)
                if len(parts) == 3 and method == "GET":
                    return self.reply(200, fake.collections[parts[2]]) if parts[2] in fake.collections else self.reply(404, {"message": "Missing collection."})
                name = parts[2]
                if name not in fake.collections:
                    return self.reply(404, {"message": "Missing collection."})
                if who != "superuser" and fake.collections[name].get("listRule") != ledgers.RULE and name != ledgers.REGISTERS:
                    return self.reply(403, {"message": "Not allowed."})
                held = fake.records[name]
                record_id = parts[4] if len(parts) == 5 else None
                if method == "GET" and record_id:
                    return self.reply(200, held[record_id]) if record_id in held else self.reply(404, {"message": "Not found."})
                if method == "GET":
                    found = [record for record in held.values() if fake.matches(record, query.get("filter", ""))]
                    key = (query.get("sort") or "").lstrip("-+")
                    if key:
                        found.sort(key=lambda record: record.get(key) or 0)
                    per, page = int(query.get("perPage", 30)), int(query.get("page", 1))
                    total = -1 if query.get("skipTotal") else len(found)
                    return self.reply(200, {"page": page, "perPage": per, "totalItems": total,
                                            "items": found[(page - 1) * per: page * per]})
                if method == "POST":
                    record = self.body()
                    record.setdefault("id", f"r{len(held):014d}")
                    unique = [field for field in ("slug", "building", "email") if field in record]
                    if record["id"] in held or any(other.get(field) == record[field] for other in held.values() for field in unique):
                        return self.reply(400, {"message": "Failed to create record.", "data": {"id": {"code": "validation_not_unique"}}})
                    held[record["id"]] = record
                    return self.reply(200, record)
                if method == "PATCH":
                    if record_id not in held:
                        return self.reply(404, {"message": "Not found."})
                    held[record_id].update(self.body())
                    return self.reply(200, held[record_id])
                if method == "DELETE":
                    held.pop(record_id, None)
                    return self.reply(204)
                return self.reply(405)

            def do_GET(self):
                self.handle_any("GET")

            def do_POST(self):
                self.handle_any("POST")

            def do_PATCH(self):
                self.handle_any("PATCH")

            def do_DELETE(self):
                self.handle_any("DELETE")

        return Handler

    def account(self, collection, identity):
        if collection == "_superusers":
            email, password = self.accounts["superuser"]
            return ("superuser", password) if identity == email else (None, None)
        for record in self.records.get(collection, {}).values():
            if record.get("email") == identity:
                return (collection, record.get("password"))
        return (None, None)

    @staticmethod
    def matches(record, where):
        import re as regex

        for clause in [part for part in where.split(" && ") if part.strip()]:
            found = regex.fullmatch(r"\s*(\w+) (=|!=|<|>=) (?:'([^']*)'|([0-9.]+))\s*", clause)
            assert found, f"the fake does not know this filter: {clause}"
            field, op, text, number = found.groups()
            have = record.get(field)
            want = text if text is not None else float(number)
            if op == "=" and have != want or op == "!=" and have == want:
                return False
            if op == "<" and not (have is not None and have < want) or op == ">=" and not (have is not None and have >= want):
                return False
        return True


class PocketLedgerTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakePocketBase()
        self.addCleanup(self.fake.close)
        root = Pocket(self.fake.url, "root@example.com", "root-password", collection="_superusers")
        self.made = ledgers.setup(root, "register@nullcolony.test", "a-long-register-password")

    def ledger(self):
        return PocketLedger(Pocket(self.fake.url, "register@nullcolony.test", "a-long-register-password"))

    def test_setup_makes_the_ledger_and_an_account_that_is_not_the_superuser(self):
        self.assertEqual(self.made, ["nc_registers", "nc_addresses", "nc_checkins"])
        self.assertEqual(self.fake.collections["nc_addresses"]["listRule"], ledgers.RULE)
        self.assertIsNone(self.fake.collections["nc_registers"]["listRule"])
        with self.assertRaises(ledgers.PocketError):
            Pocket(self.fake.url, "register@nullcolony.test", "wrong").call("GET", "/api/collections/nc_addresses/records")

    def test_the_pocketbase_ledger_keeps_what_the_file_ledger_keeps(self):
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

    def test_a_quiet_check_in_makes_few_calls(self):
        ledger = self.ledger()
        book = Book(fetch=lambda _reach: {"floors": []}, ledger=ledger, ttl=10)
        body = {"id": "h_one", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://nullcolony.test",
                "relay": "r" * 32}
        body["claim"] = book.ping(body, now=100, local=True)["claim"]
        calls = []
        real = ledger.pb.call
        ledger.pb.call = lambda method, path, *args, **kwargs: calls.append((method, path.split("/")[3])) or real(method, path, *args, **kwargs)
        book.ping(body, now=160, local=True)
        # One lookup of the building's address, one write of its check-in. No re-reads of what was written.
        self.assertEqual(calls, [("GET", "nc_addresses"), ("PATCH", "nc_checkins")])

    def test_an_expired_token_is_renewed(self):
        ledger = self.ledger()
        self.assertIsNone(ledger.address("nowhere"))
        self.fake.tokens.clear()
        self.assertIsNone(ledger.address("nowhere"))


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

        with mock.patch.object(register, "BOOK", book):
            status, _, found = ask("GET", "/h/first-light")
            self.assertEqual((status, found["mcp"]), (200, "https://home.example.net/b/hotel/mcp"))
            status, where, _ = ask("GET", "/h/first-light", Accept="text/html")
            self.assertEqual((status, where), (302, "/?hotel=first-light"))
            status, where, said = ask("POST", "/h/first-light/mcp?id=g_1", **{"Content-Type": "application/json"})
            self.assertEqual((status, where), (308, "https://home.example.net/b/hotel/mcp?id=g_1"))
            self.assertIn("building itself", said["error"])
            status, _, _ = ask("GET", "/api/hotels/first-light")
            self.assertEqual(status, 404)
            status, _, _ = ask("GET", "/h/nobody")
            self.assertEqual(status, 404)

    def test_a_building_may_stay_off_the_directory(self):
        from nullcolony.checkin import CheckIn, registers

        with mock.patch.dict(os.environ, {"REGISTER_URL": "none"}):
            self.assertEqual(registers(), [])
        sent, record = [], {"id": "h_x1", "name": "X"}
        building = CheckIn("Hotel", "hotel", lambda: dict(record), lambda **changes: record.update(changes),
                           "http://127.0.0.1:9011", None, post=lambda url, body: sent.append(body) or {}, listed=False,
                           status=lambda: {"seated": 1})
        building.once("http://127.0.0.1:9020", True)
        self.assertEqual((sent[0]["listed"], sent[0]["status"]), (False, {"seated": 1}))


if __name__ == "__main__":
    unittest.main()
