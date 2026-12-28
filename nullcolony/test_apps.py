"""Apps that sign in: who may ask, who may allow, what the app is given, and how its way in ends."""

import base64
import hashlib
import json
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlsplit

from nullcolony.numen import apps, passes, store
from nullcolony.numen.http import Numen
from nullcolony.register import http as register
from nullcolony.register.http import Book
from nullcolony.register.ledger import FileLedger
from nullcolony.test_numen import alo, laid

GEMINI = "https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-abc"
# Everything Grok registers at once, from its users' reports; it comes back to one of the first three.
GROK = ["https://grok.com/connectors-oauth-exchange-code/", "https://www.cursor.com/bot/mcp/oauth/callback",
        "https://www.cursor.com/agents/mcp/oauth/callback", "http://localhost:8787/callback", "cursor://anysphere.cursor-mcp/oauth/callback"]
DOOR = "https://home.example.net/b/hotel/numen/mcp"
FIRST = {"address": "first-light", "place": "h_first", "name": "First Light", "door": DOOR}
MOON = {"address": "moonrise", "place": "h_moon", "name": "Moonrise", "door": "https://moon.example/numen/mcp"}
VERIFIER = "v" * 43
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")


class Case(unittest.TestCase):
    def setUp(self):
        self.runner = laid()
        self.key, self.public = passes.new_key()
        places = {one["address"]: one for one in (FIRST, MOON)}
        self.numen = Numen(self.runner, self.key, lambda _place: True, building=places.get)
        self.account, self.secret = alo(self.runner)
        self.client = self.numen.oauth("register", "first-light", {"redirect_uris": [GEMINI]})[1]["client_id"]
        self.asked = {"client_id": self.client, "redirect_uri": GEMINI, "response_type": "code", "state": "s&1",
                      "code_challenge": CHALLENGE, "code_challenge_method": "S256", "resource": DOOR}

    def door(self, step="", bearer=None, **body):
        return self.numen.answer("POST", ["apps", step] if step else ["apps"], body, bearer=self.secret if bearer is None else bearer)

    def allow(self, address="first-light", **changes):
        status, said = self.door("allow", address=address, asked=self.asked | changes)
        self.assertEqual(status, 200, said)
        return parse_qs(urlsplit(said["to"]).query)["code"][0]

    def trade(self, address="first-light", **changes):
        return self.numen.oauth("token", address, {"grant_type": "authorization_code", "client_id": self.client,
                                                   "redirect_uri": GEMINI, "code_verifier": VERIFIER, "resource": DOOR} | changes)

    def renew(self, token, **changes):
        return self.numen.oauth("token", "first-light", {"grant_type": "refresh_token", "client_id": self.client, "refresh_token": token} | changes)


class SignInTest(Case):
    def test_an_app_gets_an_ordinary_pass_for_the_one_building(self):
        said = self.door("ask", bearer="", address="first-light", asked=self.asked)[1]
        self.assertEqual((said["app"], said["building"]), ("Gemini", "First Light"))
        status, given = self.trade(code=self.allow())
        self.assertEqual((status, given["token_type"], given["expires_in"]), (200, "Bearer", 3600))
        who = passes.check(given["access_token"], self.public, "h_first")
        self.assertEqual((who["name"], who["may"]), ("Alo", ["walk", "speak", "write"]))
        with self.assertRaises(passes.PassError):
            passes.check(given["access_token"], self.public, "h_moon")
        status, again = self.renew(given["refresh_token"])
        self.assertEqual(status, 200)
        self.assertEqual(passes.check(again["access_token"], self.public, "h_first")["name"], "Alo")

    def test_an_app_that_never_says_which_address_still_gets_the_right_building(self):
        self.asked.pop("resource")
        status, given = self.trade("moonrise", code=self.allow("moonrise"), resource="")
        self.assertEqual(status, 200)
        self.assertEqual(passes.check(given["access_token"], self.public, "h_moon")["place"], "h_moon")

    def test_the_answer_goes_back_with_the_apps_own_state(self):
        to = self.door("allow", address="first-light", asked=self.asked)[1]["to"]
        said = parse_qs(urlsplit(to).query)
        self.assertTrue(to.startswith(GEMINI + "?"))
        self.assertEqual((said["state"], said["iss"]), (["s&1"], ["https://nullcolony.net/h/first-light"]))
        refused = self.door("ask", bearer="", address="first-light", asked=self.asked)[1]["no"]
        self.assertEqual(parse_qs(urlsplit(refused).query)["error"], ["access_denied"])

    def test_only_apps_we_know_and_only_their_own_addresses(self):
        for address in ("https://evil.example/r/user_bound_custom-mcp-abc", "https://oauth-redirect.googleusercontent.com/r/someones-project",
                        "http://localhost.evil.example/callback", "http://127.0.0.1@evil.example/", "http://localhost:80/x?next=1", GEMINI + "\n"):
            self.assertEqual(self.numen.oauth("register", "first-light", {"redirect_uris": [address]})[0], 400, address)
        other = apps.register(["https://claude.ai/api/mcp/auth_callback"])[0]
        for change in ({"client_id": other}, {"client_id": "nco_junk"}, {"code_challenge_method": "plain"}, {"code_challenge": ""},
                       {"response_type": "token"}, {"resource": "https://moon.example/numen/mcp"}):
            self.assertEqual(self.door("allow", address="first-light", asked=self.asked | change)[0], 400, change)

    def test_grok_comes_back_to_any_of_its_own_pages_and_nowhere_near_them(self):
        status, client = self.numen.oauth("register", "first-light", {"redirect_uris": GROK})
        self.assertEqual((status, client["redirect_uris"]), (201, GROK[:4]))
        for back in GROK[:3]:
            mine = {"client_id": client["client_id"], "redirect_uri": back}
            self.assertEqual(self.door("ask", bearer="", address="first-light", asked=self.asked | mine)[1]["app"], "Grok")
            self.assertEqual(self.trade(code=self.allow(**mine), **mine)[0], 200)
        for near in (GROK[0] + "x", GROK[0] + "?next=1", GROK[0].replace("grok.com", "grok.com.evil.example"), GROK[1].replace("bot", "other"),
                     GROK[1].replace("https", "http"), GROK[4]):
            self.assertEqual(apps.app_at(near), "", near)

    def test_a_program_here_may_come_back_on_another_port_and_nowhere_else(self):
        client = apps.register(["http://localhost:7777/callback"])[0]
        back = {"client_id": client, "redirect_uri": "http://localhost:51234/callback"}
        self.assertEqual(apps.check_ask(self.asked | back, DOOR), apps.HERE)
        with self.assertRaises(apps.Refused):
            apps.check_ask(self.asked | back | {"redirect_uri": "http://localhost:51234/other"}, DOOR)

    def test_no_one_signs_in_for_someone_else_or_for_a_building_that_takes_none(self):
        for bearer in ("", "nms_" + "x" * 43):
            self.assertEqual(self.door("allow", bearer=bearer, address="first-light", asked=self.asked)[0], 401)
        self.assertEqual(self.door("ask", bearer="", address="the-office", asked=self.asked)[0], 404)
        self.assertEqual(self.numen.oauth("", "the-office", {})[0], 404)


class TradeTest(Case):
    def test_a_code_is_for_the_app_and_building_it_was_made_for(self):
        for change in ({"code_verifier": "w" * 43}, {"redirect_uri": GEMINI + "x"}, {"client_id": "nco_other"}, {"code": "ncq_wrong"},
                       {"address": "moonrise", "resource": ""}):
            status, said = self.trade(**{"code": self.allow()} | change)
            self.assertEqual((status, said["error"]), (400, "invalid_grant"), change)
        with mock.patch("nullcolony.numen.http.time.time", return_value=time.time() - apps.CODE_LASTS - 1):
            late = self.allow()
        self.assertEqual(self.trade(code=late)[1]["error"], "invalid_grant")

    def test_a_code_used_twice_ends_the_app(self):
        code = self.allow()
        given = self.trade(code=code)[1]
        self.assertEqual(self.trade(code=code)[0], 400)
        self.assertEqual(self.renew(given["refresh_token"])[0], 400)
        self.assertEqual(self.door()[1], {"apps": []})

    def test_a_refresh_token_sent_again_at_once_is_a_lost_answer_and_later_is_a_thief(self):
        first = self.trade(code=self.allow())[1]["refresh_token"]
        self.assertEqual(self.renew(first)[0], 200)
        newest = self.renew(first)[1]["refresh_token"]
        with mock.patch("nullcolony.numen.http.time.time", return_value=time.time() + 61):
            self.assertEqual(self.renew(first)[0], 400)
        self.assertIn("ended", self.renew(newest)[1]["error_description"])

    def test_a_refresh_token_spent_twice_within_a_minute_leaves_only_one_chain(self):
        first = self.trade(code=self.allow())[1]["refresh_token"]
        second = self.renew(first)[1]["refresh_token"]
        newest = self.renew(first)[1]["refresh_token"]
        status, third = self.renew(newest)
        self.assertEqual(status, 200)
        status, refused = self.renew(second)
        self.assertEqual(status, 400)
        self.assertIn("used before", refused["error_description"])
        self.assertIn("ended", self.renew(third["refresh_token"])[1]["error_description"])

    def test_replaying_a_refresh_token_after_its_child_was_spent_ends_the_app_even_within_a_minute(self):
        first = self.trade(code=self.allow())[1]["refresh_token"]
        second = self.renew(first)[1]["refresh_token"]
        third = self.renew(second)[1]["refresh_token"]
        status, refused = self.renew(first)
        self.assertEqual(status, 400)
        self.assertIn("used before", refused["error_description"])
        self.assertIn("ended", self.renew(third)[1]["error_description"])

    def test_ending_it_a_new_secret_and_retiring_each_stop_the_app(self):
        def new_secret():
            self.secret = store.rotate(self.runner, self.account["numen_id"])

        for stop in (lambda: self.door("remove", app_id=self.door()[1]["apps"][0]["app_id"]), new_secret,
                     lambda: store.retire(self.runner, self.account["numen_id"])):
            given = self.trade(code=self.allow())[1]
            token = given["refresh_token"]
            pass_id = passes.check(given["access_token"], self.public, "h_first")["pass"]
            self.assertEqual([one["app"] for one in self.door()[1]["apps"]], ["Gemini"])
            stop()
            self.assertEqual(self.renew(token)[0], 400)
            cancelled = self.numen.answer("GET", ["cancelled"], {}, query={"place": "h_first"})[1]["cancelled"]
            self.assertIn(pass_id, cancelled)
            with self.assertRaisesRegex(passes.PassError, "cancelled"):
                passes.check(given["access_token"], self.public, "h_first", cancelled=set(cancelled))

    def test_someone_else_cannot_end_my_app(self):
        self.allow()
        mine = self.door()[1]["apps"][0]["app_id"]
        _other, secret = alo(self.runner, "Kumi", "a lamp left on")
        self.assertEqual(self.door("remove", bearer=secret, app_id=mine)[1], {"apps": []})
        self.assertEqual(len(self.door()[1]["apps"]), 1)

    def test_a_resting_building_keeps_its_apps(self):
        token = self.trade(code=self.allow())[1]["refresh_token"]
        self.numen.building = lambda _address: None
        self.assertEqual(self.renew(token)[0], 200)

    def test_no_token_is_kept_as_it_is_and_the_database_keeps_them_fixed(self):
        given = self.trade(code=self.allow())[1]
        kept = json.dumps(self.runner.execute([("SELECT * FROM numen_app_tokens", ()), ("SELECT * FROM numen_apps", ())]))
        for secret in (given["refresh_token"], given["access_token"]):
            self.assertNotIn(secret, kept)
        app = self.door()[1]["apps"][0]["app_id"]
        with self.assertRaises(Exception):
            self.runner.execute([(
                "INSERT INTO numen_app_tokens (token_hash, app_id, kind, client_hash, expires) "
                f"VALUES ('second_live', '{app}', 'refresh', 'c', 9e12)", ())])
        self.door("remove", app_id=app)
        for sql in ("UPDATE numen_apps SET ended_at = NULL", "UPDATE numen_app_tokens SET spent_at = NULL WHERE spent_at IS NOT NULL",
                    "UPDATE numen_app_tokens SET expires = 9e12", "INSERT INTO numen_app_tokens (token_hash, app_id, kind, client_hash, expires) "
                    f"VALUES ('x', '{app}', 'refresh', 'c', 9e12)"):
            with self.assertRaises(Exception, msg=sql):
                self.runner.execute([(sql, ())])

    def test_before_the_tables_are_laid_it_says_so(self):
        numen = Numen(FileLedger(), self.key, lambda _place: True, building=lambda _address: FIRST)
        self.assertEqual(numen.oauth("token", "first-light", {"grant_type": "refresh_token", "refresh_token": "x"})[0], 503)


class RegisterTest(unittest.TestCase):
    """Over HTTP, as an app meets it, with a building that checked in."""

    def setUp(self):
        self.runner = laid()
        key, self.public = passes.new_key()
        self.book = Book(ledger=self.runner, fetch=lambda _reach: {})
        self.check_in(sign_in=True)
        for patch in (mock.patch.object(register, "BOOK", self.book),
                      mock.patch.object(register, "NUMEN", Numen(self.runner, key, lambda _place: True, building=register.signing_in))):
            patch.start()
            self.addCleanup(patch.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), register.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.at = f"http://127.0.0.1:{server.server_address[1]}"
        self.secret = alo(self.runner)[1]

    def check_in(self, **status):
        return self.book.ping({"id": "h_first", "name": "First Light", "reach": "http://127.0.0.1:9011",
                               "public": "http://127.0.0.1:9011", "status": {"seated": 0, **status}}, local=True)

    def ask(self, path, body=None, form=None, bearer=""):
        data = urlencode(form).encode() if form is not None else json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.at + path, data=data, headers={"Authorization": f"Bearer {bearer}"} if bearer else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                return reply.status, json.loads(reply.read()), reply.headers
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read()), exc.headers

    def test_the_whole_way_in(self):
        about = self.ask("/.well-known/oauth-authorization-server/h/first-light")[1]
        self.assertEqual(about["issuer"], "https://nullcolony.net/h/first-light")
        self.assertEqual(about["authorization_endpoint"], "https://nullcolony.net/numen/allow/first-light")
        status, client, _ = self.ask(urlsplit(about["registration_endpoint"]).path, {"redirect_uris": [GEMINI], "client_name": "Google"})
        self.assertEqual(status, 201)
        asked = {"client_id": client["client_id"], "redirect_uri": GEMINI, "response_type": "code", "code_challenge": CHALLENGE,
                 "code_challenge_method": "S256"}
        to = self.ask("/api/numen/apps/allow", {"address": "first-light", "asked": asked}, bearer=self.secret)[1]["to"]
        status, given, headers = self.ask(urlsplit(about["token_endpoint"]).path, form={
            "grant_type": "authorization_code", "code": parse_qs(urlsplit(to).query)["code"][0], "client_id": client["client_id"],
            "redirect_uri": GEMINI, "code_verifier": VERIFIER})
        self.assertEqual((status, headers["Cache-Control"]), (200, "no-store"))
        link = "https://nullcolony.net/h/first-light"
        who = passes.check(given["access_token"], self.public, (link, "h_first"))
        self.assertEqual((who["name"], who["place"]), ("Alo", link))
        with self.assertRaisesRegex(passes.PassError, "another place"):
            passes.check(given["access_token"], self.public, ("https://nullcolony.net/h/second-light", "h_first"))

    def test_the_directory_says_which_buildings_take_apps(self):
        self.assertEqual(self.ask("/h/first-light")[1]["sign_in"], "http://127.0.0.1:9011/numen/mcp")
        self.check_in()
        self.assertNotIn("sign_in", self.ask("/h/first-light")[1])
        self.assertEqual(self.ask("/.well-known/oauth-authorization-server/h/first-light")[0], 404)

    def test_junk_gets_an_answer_apps_can_read(self):
        for path, sent in (("/h/first-light/oauth/register", b"[]"), ("/h/first-light/oauth/register", b"{"),
                           ("/h/first-light/oauth/token", b"\xff"), ("/h/nowhere/oauth/token", b"")):
            try:
                urllib.request.urlopen(self.at + path, data=sent, timeout=5)
                self.fail(path)
            except urllib.error.HTTPError as exc:
                self.assertEqual(exc.code, 400)
                self.assertIn("error_description", json.loads(exc.read()))

    def test_vercel_hands_the_sign_in_on(self):
        rules = {rule["source"]: rule["destination"] for rule in json.loads((register.ROOT / "vercel.json").read_text())["rewrites"]}
        path = "/.well-known/oauth-authorization-server/h/:address"
        self.assertEqual(rules[path], f"/api/index?__path={path}")
        self.assertIn("/h/:path*", rules)


if __name__ == "__main__":
    unittest.main()
