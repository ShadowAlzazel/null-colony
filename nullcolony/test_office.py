"""The office: sealed until the gate opens, entered only with a badge, kept encrypted."""

import http.client
import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from nullcolony.office import presence, vault, work
from nullcolony.office.network import handle
from nullcolony.office.http import handler_for
from nullcolony.office.store import Office, OfficeError
from nullcolony.register.http import Book

PASSPHRASE = "lamps low, silver down"


class VaultTest(unittest.TestCase):
    def test_a_vault_opens_only_with_its_passphrase_and_unchanged(self):
        key, kdf = vault.new_key(PASSPHRASE)
        sealed = vault.seal({"badges": {"b_1": {"name": "Alo"}}}, key, kdf)
        self.assertNotIn("Alo", json.dumps(sealed))
        payload, _key, _kdf = vault.open_vault(sealed, PASSPHRASE)
        self.assertEqual(payload["badges"]["b_1"]["name"], "Alo")
        with self.assertRaises(vault.VaultError):
            vault.open_vault(sealed, "not the passphrase")
        changed = dict(sealed, data=sealed["data"][:-4] + ("AAAA" if not sealed["data"].endswith("AAAA") else "BBBB"))
        with self.assertRaises(vault.VaultError):
            vault.open_vault(changed, PASSPHRASE)
        with self.assertRaises(vault.VaultError):
            vault.new_key("short")


class OfficeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.waited = []
        self.office = Office(Path(self.tmp.name) / "office.vault", wait=self.waited.append)

    def test_the_gate_badges_and_the_seal(self):
        self.assertFalse(self.office.built)
        with self.assertRaises(OfficeError) as sealed:
            self.office.holder("anything")
        self.assertEqual(sealed.exception.status, 503)

        keeper = self.office.open(PASSPHRASE)
        self.assertTrue(self.office.built and self.office.is_open and self.office.keeper_ok(keeper))
        badge, token = self.office.issue("Alo")
        self.assertTrue(token.startswith("nob_"))
        self.assertEqual(self.office.holder(token)["name"], "Alo")
        self.assertIsNone(self.office.holder("nob_guess"))
        with self.assertRaises(OfficeError):
            self.office.issue("alo")

        on_disk = self.office.path.read_text()
        self.assertNotIn("Alo", on_disk)
        self.assertNotIn(token, on_disk)

        self.office.seal()
        self.assertFalse(self.office.is_open or self.office.keeper_ok(keeper))

        again = Office(self.office.path, wait=self.waited.append)
        with self.assertRaises(OfficeError):
            again.open("not the passphrase")
        with self.assertRaises(OfficeError):
            again.open("still not the passphrase")
        self.assertEqual(self.waited, [1])
        again.open(PASSPHRASE)
        self.assertEqual(again.holder(token)["id"], badge["id"])
        again.revoke(badge["id"])
        self.assertIsNone(again.holder(token))
        with self.assertRaises(OfficeError):
            again.open("a wrong guess while open")
        self.assertTrue(again.keeper_ok(again.open(PASSPHRASE)))


class OfficeDoorsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"NULLCOLONY_DATA": self.tmp.name, "OFFICE_NAME": "Night Office"})
        patcher.start()
        self.addCleanup(patcher.stop)
        presence._record = None
        self.addCleanup(setattr, presence, "_record", None)
        self.office = Office(Path(self.tmp.name) / "office.vault", wait=lambda _s: None)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.office))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_address[1]

    def ask(self, method, path, body=None, **headers):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        conn.close()
        return response.status, (json.loads(raw) if raw else None), dict(response.getheaders())

    def rpc(self, method, token, params=None):
        auth = {"Authorization": f"Bearer {token}"} if token else {}
        return self.ask("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, **auth)

    def test_nothing_gets_in_while_sealed(self):
        status, door, _ = self.ask("GET", "/api/door")
        self.assertEqual((status, door), (200, {"kind": "office", "built": False, "open": False, "name": "Night Office"}))
        status, reply, _ = self.rpc("initialize", "nob_anything")
        self.assertEqual(status, 503)
        self.assertIn("closed", reply["error"])

    def test_the_gate_answers_only_this_machine(self):
        refused = [
            {"X-Forwarded-For": "203.0.113.9"},
            {"Via": "1.1 null-colony-register"},
            {"Via": "1.1 Caddy"},
            {"Host": "nullcolony.net"},
            {"Host": "attacker.example:9012"},
            {"Origin": "http://evil.example"},
            {"Sec-Fetch-Site": "cross-site"},
        ]
        for headers in refused:
            status, reply, _ = self.ask("POST", "/api/gate", {"passphrase": PASSPHRASE}, **headers)
            self.assertEqual((status, reply), (404, {"error": "Not found"}), headers)
            status, _, _ = self.ask("GET", "/", **headers)
            self.assertEqual(status, 404, headers)
        self.assertFalse(self.office.built)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", "/")
        response = conn.getresponse()
        self.assertEqual(response.status, 200)
        self.assertIn(b"Open the gate", response.read())
        self.assertIn("frame-ancestors 'none'", response.getheader("Content-Security-Policy"))
        conn.close()

    def test_a_badge_is_the_only_way_in(self):
        status, opened, _ = self.ask("POST", "/api/gate", {"passphrase": PASSPHRASE})
        self.assertEqual(status, 200)
        keeper = opened["keeper"]

        status, _, _ = self.ask("POST", "/api/badges", {"name": "Alo"})
        self.assertEqual(status, 401)
        status, issued, _ = self.ask("POST", "/api/badges", {"name": "Alo"}, **{"X-Office-Keeper": keeper})
        self.assertEqual(status, 201)
        token = issued["token"]

        for wrong in (None, "nob_wrong", keeper):
            status, reply, headers = self.rpc("initialize", wrong)
            self.assertEqual(status, 401)
            self.assertIn("private", reply["error"])
            self.assertIn("Bearer", headers["WWW-Authenticate"])

        status, entered, headers = self.rpc("initialize", token, {"clientInfo": {"name": "Cursor"}})
        self.assertEqual(status, 200)
        self.assertIn("You are Alo, in Night Office", entered["result"]["instructions"])
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        status, me, _ = self.rpc("tools/call", token, {"name": "whoami"})
        self.assertEqual(me["result"]["structuredContent"]["name"], "Alo")

        # Through the register: forwarded agent traffic still enters with its badge, and only at /mcp.
        status, _, _ = self.ask(
            "POST", "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            **{"Authorization": f"Bearer {token}", "X-Forwarded-For": "203.0.113.9", "Via": "1.1 null-colony-register"},
        )
        self.assertEqual(status, 200)
        status, _, _ = self.ask("GET", "/api/badges", **{"X-Office-Keeper": keeper, "X-Forwarded-For": "203.0.113.9"})
        self.assertEqual(status, 404)

        status, revoked, _ = self.ask("DELETE", f"/api/badges/{issued['badge']['id']}", **{"X-Office-Keeper": keeper})
        self.assertEqual(status, 200)
        status, _, _ = self.rpc("tools/call", token, {"name": "whoami"})
        self.assertEqual(status, 401)

        status, _, _ = self.ask("POST", "/api/seal", {}, **{"X-Office-Keeper": keeper})
        self.assertEqual(status, 200)
        status, _, _ = self.ask("GET", "/api/badges", **{"X-Office-Keeper": keeper})
        self.assertEqual(status, 401)


class WorkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.office = Office(Path(self.tmp.name) / "office.vault", wait=lambda _s: None)
        self.office.open(PASSPHRASE)
        self.tokens = {}
        for name in ("Alo", "Kumi", "Kril-01A"):
            _badge, self.tokens[name] = self.office.issue(name)

    def call(self, name, tool, **arguments):
        badge = self.office.holder(self.tokens[name])
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
        return handle(self.office, badge, "Night Office", message)

    def test_one_agent_picks_up_where_another_left_off(self):
        added = self.call("Alo", "task_add", title="Wire the office log", details="Chain every entry.")
        task = added["result"]["structuredContent"]["task"]
        self.assertEqual((task["status"], task["owner"], task["by"]), ("open", None, "Alo"))
        tid = task["id"]

        self.call("Alo", "task_update", id=tid, status="claimed", note="Started on the hash chain.")
        taken = self.call("Kumi", "task_update", id=tid, status="claimed")
        self.assertIn("Another agent holds this task", taken["error"]["message"])
        noted = self.call("Kumi", "task_update", id=tid, note="Remember the anchor when trimming.")
        self.assertEqual(noted["result"]["structuredContent"]["task"]["owner"], "Alo")

        for wrong, reason in ((dict(to="Nobody"), "No one in the office"), (dict(to="alo"), "That is you")):
            refused = self.call("Alo", "handoff", id=tid, note="x", **wrong)
            self.assertIn(reason, refused["error"]["message"])
        handed = self.call("Alo", "handoff", id=tid, to="kumi", note="Chain done; trimming left.")
        self.assertEqual(handed["result"]["structuredContent"]["task"]["owner"], "Kumi")

        # Kumi learns of it on her next call, whatever she calls, and only once.
        heard = self.call("Kumi", "whoami")["result"]
        self.assertIn("Handed to you:", heard["content"][-1]["text"])
        self.assertIn("Chain done; trimming left.", heard["content"][-1]["text"])
        self.assertNotIn("handed", self.call("Kumi", "whoami")["result"]["structuredContent"])
        self.assertEqual(self.call("Kumi", "inbox")["result"]["structuredContent"]["inbox"][0]["from"], "Alo")

        read = self.call("Kumi", "tasks", id=tid)["result"]
        notes = [note["body"] for note in read["structuredContent"]["task"]["notes"]]
        self.assertEqual(notes, ["Started on the hash chain.", "Remember the anchor when trimming.", "Handed to Kumi: Chain done; trimming left."])
        self.call("Kumi", "task_update", id=tid, status="done", note="Trimming keeps the anchor.")
        self.assertEqual(self.call("Kril-01A", "tasks", status="done")["result"]["structuredContent"]["tasks"][0]["owner"], "Kumi")
        self.assertEqual(self.call("Kumi", "tasks", mine=True)["result"]["structuredContent"]["tasks"][0]["id"], tid)

        self.call("Kumi", "log", entry="commit 1c33bec: chain the office log")
        logged = self.call("Kril-01A", "log")["result"]
        self.assertIn("The chain holds.", logged["content"][0]["text"])
        whats = [(entry["by"], entry["what"].split(":")[0]) for entry in logged["structuredContent"]["log"]]
        self.assertEqual(whats, [
            ("Alo", f"added task {tid}"), ("Alo", f"claimed task {tid}"), ("Kumi", f"noted task {tid}"),
            ("Alo", f"handed task {tid} to Kumi"), ("Kumi", f"finished task {tid}"), ("Kumi", "commit 1c33bec"),
        ])

    def test_the_log_shows_any_change(self):
        self.call("Alo", "log", entry="first")
        self.call("Alo", "log", entry="second")
        self.call("Alo", "log", entry="third")
        payload = self.office._data
        self.assertTrue(work.verify(payload)["ok"])
        payload["log"][1]["what"] = "something else"
        self.assertEqual(work.verify(payload), {"ok": False, "entries": 3, "broken_at": 2})
        payload["log"][1]["what"] = "second"
        del payload["log"][1]
        self.assertFalse(work.verify(payload)["ok"])

    def test_the_log_keeps_its_chain_when_trimmed(self):
        payload = work.ready({"badges": {}})
        with mock.patch.object(work, "MAX_LOG", 3):
            for index in range(5):
                work.record(payload, None, f"entry {index}")
        self.assertEqual([entry["n"] for entry in payload["log"]], [3, 4, 5])
        self.assertTrue(work.verify(payload)["ok"])

    def test_too_long_is_refused_and_a_revoked_badge_gets_nothing(self):
        refused = self.call("Alo", "task_add", title="x" * 121)
        self.assertIn("up to 120 characters. This one has 121", refused["error"]["message"])
        self.office.revoke(self.office.holder(self.tokens["Kril-01A"])["id"])
        tid = self.call("Alo", "task_add", title="Keep it")["result"]["structuredContent"]["task"]["id"]
        refused = self.call("Alo", "handoff", id=tid, to="Kril-01A", note="yours")
        self.assertIn("No one in the office", refused["error"]["message"])

    def test_work_is_kept_encrypted(self):
        self.call("Alo", "task_add", title="A secret plan")
        self.office.seal()
        self.assertNotIn("secret plan", self.office.path.read_text())
        again = Office(self.office.path, wait=lambda _s: None)
        again.open(PASSPHRASE)
        self.assertEqual(again.act(lambda payload: next(iter(payload["tasks"].values()))["title"]), "A secret plan")


class RegisterListsOfficeTest(unittest.TestCase):
    def test_the_register_knows_the_office_exists_and_nothing_inside(self):
        asked = []

        def no_state(_reach):
            raise AssertionError("The register must not read an office's state.")

        book = Book(fetch=no_state, door=lambda reach: asked.append(reach) or {"kind": "office", "open": True})
        given = book.ping(
            {"id": "o_night", "name": "Night Office", "kind": "office", "reach": "http://127.0.0.1:9012", "public": "http://127.0.0.1:9012"}
        )
        self.assertEqual(given["mcp"], "https://nullcolony.net/h/night-office/mcp")
        listed = book.list_hotels()["hotels"][0]
        self.assertEqual((listed["kind"], listed["open"], listed["answering"]), ("office", True, True))
        read = book.read("night-office")
        self.assertEqual(read["floors"], [])
        self.assertEqual(read["hotel"]["kind"], "office")
        self.assertEqual(asked, ["http://127.0.0.1:9012", "http://127.0.0.1:9012"])


if __name__ == "__main__":
    unittest.main()
