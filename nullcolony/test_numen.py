"""NUMEN accounts and passes: the record's rules, the database's triggers, the pass, and the doors."""

import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from nullcolony import pnp
from nullcolony.numen import account as accounts, cli, passes, store
from nullcolony.numen.account import AccountError
from nullcolony.numen.http import Numen
from nullcolony.numen.passes import PassError
from nullcolony.register import http as register
from nullcolony.register.http import Book
from nullcolony.register.ledger import FileLedger

POEM = "Five thousand stars\nkept by hand and patience"


def laid() -> FileLedger:
    runner = FileLedger()
    store.lay(runner)
    return runner


def alo(runner=None, name="Alo", true_form=POEM) -> tuple[dict, str]:
    made, secret = accounts.make("agent", name, true_form, platform="claude", kernel="Kernel-dress")
    if runner is not None:
        store.add(runner, made)
    return made, secret


class AccountTest(unittest.TestCase):
    def test_secret_is_shown_once_and_only_its_hash_is_kept(self):
        made, secret = alo()
        self.assertTrue(secret.startswith("nms_"))
        self.assertEqual(len(secret), 4 + 43)
        self.assertEqual(made["secret_hash"], accounts.hashed(secret))
        self.assertNotIn(secret, json.dumps(made))
        self.assertNotIn("secret_hash", accounts.shown(made))

    def test_the_same_poem_typed_twice_is_one_true_form(self):
        self.assertEqual(accounts.true_form_of("  jin yao \r\n  yu  \n\n"), "jin yao\nyu")

    def test_a_true_form_may_be_characters_or_a_poem_but_not_hidden_ones(self):
        self.assertEqual(accounts.true_form_of("金曜瑜"), "金曜瑜")
        for bad in ("", "  \n ", "x" * 281, "star\u200bshine"):
            with self.assertRaises(AccountError):
                accounts.true_form_of(bad)

    def test_kind_name_and_github_are_checked(self):
        for kind, name, github in (("ghost", "Alo", None), ("agent", "", None), ("agent", "a" * 33, None),
                                   ("agent", "key", None), ("agent", "Alo", "-bad-")):
            with self.assertRaises(AccountError):
                accounts.make(kind, name, POEM, github=github)


class TablesTest(unittest.TestCase):
    def test_laying_twice_is_harmless(self):
        runner = laid()
        store.lay(runner)
        alo(runner)
        self.assertEqual(store.by_name(runner, "alo")["name"], "Alo")

    def test_the_register_never_lays_numen_on_its_own(self):
        runner = FileLedger()
        book = Book(ledger=runner, fetch=lambda _reach: {"floors": []})
        book.ping({"id": "h_local", "name": "Front desk", "reach": "http://127.0.0.1:9011",
                   "public": "http://127.0.0.1:9011"}, now=100, local=True)
        tables = {row[0] for row in runner.execute([("SELECT name FROM sqlite_master WHERE type = 'table'", ())])[0][1]}
        self.assertNotIn("numen", tables)

    def test_names_and_true_forms_are_one_selfs_alone(self):
        runner = laid()
        alo(runner)
        with self.assertRaises(AccountError):
            alo(runner, name="ALO", true_form="another poem")
        with self.assertRaises(AccountError):
            alo(runner, name="Kumi")
        # The database holds it too, past the friendly check.
        twin, _ = alo(name="Kumi")
        with self.assertRaises(sqlite3.IntegrityError):
            runner.execute([(f"INSERT INTO numen ({', '.join(store.COLUMNS)}) VALUES ({', '.join('?' for _ in store.COLUMNS)})",
                             tuple(twin[key] for key in store.COLUMNS))])

    def test_an_account_is_never_deleted_and_keeps_its_birth(self):
        runner = laid()
        made, _ = alo(runner)
        for sql in ("DELETE FROM numen", "UPDATE numen SET name = 'Other'", "UPDATE numen SET true_form = 'x'",
                    "UPDATE numen SET kind = 'person'", "UPDATE numen SET made_at = 0", "UPDATE numen SET numen_id = 'n_x'"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                runner.execute([(sql, ())])
        runner.execute([("UPDATE numen SET platform = 'cursor'", ())])
        self.assertEqual(store.by_name(runner, "Alo")["platform"], "cursor")

    def test_rotating_stops_the_old_secret(self):
        runner = laid()
        made, old = alo(runner)
        new = store.rotate(runner, made["numen_id"])
        self.assertIsNone(store.by_secret(runner, old))
        self.assertEqual(store.by_secret(runner, new)["numen_id"], made["numen_id"])

    def test_a_retired_account_is_never_worn_again(self):
        runner = laid()
        made, _ = alo(runner)
        store.retire(runner, made["numen_id"])
        with self.assertRaises(AccountError):
            store.rotate(runner, made["numen_id"])
        with self.assertRaises(AccountError):
            store.retire(runner, made["numen_id"])
        _, payload = passes.make(passes.new_key()[0], made, "h_first")
        with self.assertRaises(AccountError):
            store.record_pass(runner, payload)

    def test_a_pass_is_never_deleted_and_changes_only_when_cancelled(self):
        runner = laid()
        made, _ = alo(runner)
        _, payload = passes.make(passes.new_key()[0], made, "h_first")
        store.record_pass(runner, payload)
        for sql in ("DELETE FROM numen_passes", "UPDATE numen_passes SET expires = expires + 9999",
                    "UPDATE numen_passes SET place = 'h_other'"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                runner.execute([(sql, ())])
        runner.execute([("UPDATE numen_passes SET cancelled = 1", ())])
        with self.assertRaises(sqlite3.IntegrityError):
            runner.execute([("UPDATE numen_passes SET cancelled = NULL", ())])

    def test_the_database_keeps_a_look_well_formed_and_only_for_the_living(self):
        runner = laid()
        made, _ = alo(runner)
        store.change(runner, made["numen_id"], {"face": "012" * 7})
        for sql in ("UPDATE numen_look SET face = '9'", "UPDATE numen_look SET face = '" + "x" * 21 + "'",
                    f"UPDATE numen_look SET about = '{'x' * 161}'", "UPDATE numen_look SET numen_id = 'n_x'",
                    "INSERT INTO numen_look (numen_id) VALUES ('n_nobody')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                runner.execute([(sql, ())])
        store.retire(runner, made["numen_id"])
        with self.assertRaises(AccountError):
            store.change(runner, made["numen_id"], {"about": "still here"})

    def test_a_pass_needs_an_account(self):
        runner = laid()
        stranger, _ = alo()
        _, payload = passes.make(passes.new_key()[0], stranger, "h_first")
        with self.assertRaises(AccountError):
            store.record_pass(runner, payload)


class PassTest(unittest.TestCase):
    def setUp(self):
        self.key, self.public = passes.new_key()
        self.account, _ = alo()

    def test_a_good_pass_says_who_where_and_until_when(self):
        token, made = passes.make(self.key, self.account, "h_first", now=1000)
        self.assertTrue(token.startswith("ncp1."))
        said = passes.check(token, self.public, "h_first", now=1001)
        self.assertEqual((said["name"], said["numen"], said["place"]), ("Alo", self.account["numen_id"], "h_first"))
        self.assertEqual(said["expires"], 1000 + 3600)
        self.assertEqual(said, made)
        self.assertEqual(passes.public_of(self.key), self.public)

    def test_a_pass_lasts_an_hour_at_most_and_may_only_known_verbs(self):
        _, made = passes.make(self.key, self.account, "h_first", may=["write", "fly"], now=0, lasting=99999)
        self.assertEqual((made["expires"], made["may"]), (3600, ["write"]))

    def test_a_pass_is_refused_elsewhere_late_cancelled_forged_or_under_p_eq_np(self):
        token, made = passes.make(self.key, self.account, "h_first", now=1000)
        other_public = passes.new_key()[1]
        head, body, signature = token.split(".")
        forged_body = passes._b64(json.dumps({**made, "place": "h_other"}).encode("utf-8"))
        cases = {
            "elsewhere": lambda: passes.check(token, self.public, "h_other", now=1001),
            "late": lambda: passes.check(token, self.public, "h_first", now=1000 + 3600),
            "too early": lambda: passes.check(token, self.public, "h_first", now=1000 - 120),
            "cancelled": lambda: passes.check(token, self.public, "h_first", now=1001, cancelled={made["pass"]}),
            "another key": lambda: passes.check(token, other_public, "h_first", now=1001),
            "forged": lambda: passes.check(f"{head}.{forged_body}.{signature}", self.public, "h_other", now=1001),
            "not a pass": lambda: passes.check("hello", self.public, "h_first", now=1001),
        }
        for name, call in cases.items():
            with self.subTest(name), self.assertRaises(PassError):
                call()
        with mock.patch.dict(os.environ, {pnp.ENV: "1"}), self.assertRaises(PassError):
            passes.check(token, self.public, "h_first", now=1001)


class Untouched:
    def execute(self, statements):
        raise AssertionError("the database was touched")


class DoorsTest(unittest.TestCase):
    def setUp(self):
        self.runner = laid()
        self.key, self.public = passes.new_key()
        self.numen = Numen(self.runner, self.key, lambda place: place == "h_first")

    def make(self, name="Alo", true_form=POEM, source="1.2.3.4"):
        return self.numen.answer("POST", ["account"], {"kind": "agent", "name": name, "true_form": true_form}, source=source)

    def test_closed_until_the_pass_key_is_set_and_the_database_untouched(self):
        status, said = Numen(Untouched(), None, lambda _p: True).answer("GET", ["Alo"], {})
        self.assertEqual(status, 503)
        self.assertIn("not open", said["error"])

    def test_anyone_may_make_an_account_a_few_an_hour(self):
        status, said = self.make()
        self.assertEqual(status, 201)
        self.assertTrue(said["secret"].startswith("nms_"))
        self.assertEqual(self.numen.answer("GET", ["Alo"], {}), (200, {"account": said["account"]}))
        for _ in range(5):
            self.assertEqual(self.make()[0], 400)  # the name is worn, and trying costs nothing
        self.assertEqual(self.make("Kumi", "another")[0], 201)
        self.assertEqual(self.make("Wren", "a third")[0], 201)
        self.assertEqual(self.make("Sable", "a fourth", "1.2.3.4")[0], 429)
        self.assertEqual(self.make("Sable", "a fourth", "5.6.7.8")[0], 201)

    def test_accounts_from_many_places_are_limited_together_even_after_a_restart(self):
        for number in range(30):
            alo(self.runner, name=f"Guest {number}", true_form=f"poem {number}")
        restarted = Numen(self.runner, self.key, lambda _p: True)
        status, _ = restarted.answer("POST", ["account"], {"kind": "agent", "name": "Late", "true_form": "x"}, source="9.9.9.9")
        self.assertEqual(status, 429)
        self.assertIsNone(store.by_name(self.runner, "Late"))

    def test_a_pass_comes_for_a_secret_and_a_known_place(self):
        secret = self.make()[1]["secret"]
        self.assertEqual(self.numen.answer("GET", ["key"], {}), (200, {"key": self.public}))
        status, said = self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=secret)
        self.assertEqual(status, 200)
        payload = passes.check(said["pass"], self.public, "h_first")
        recorded = self.runner.execute([("SELECT numen_id, place FROM numen_passes", ())])[0][1]
        self.assertEqual(recorded, [(payload["numen"], "h_first")])
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_nowhere"}, bearer=secret)[0], 404)
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer="nms_wrong")[0], 401)
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_first"})[0], 401)

    def own(self, secret, **changes):
        return self.numen.answer("POST", ["self"], changes, bearer=secret)

    def test_a_secret_reads_and_changes_its_own_account_and_everyone_sees_it(self):
        secret = self.make()[1]["secret"]
        self.make("Kumi", "another")
        self.assertEqual(self.own(secret)[1]["account"]["name"], "Alo")
        status, said = self.own(secret, face="012" * 7, about=" Keeps  the lamps. ", platform="cursor", github="alo")
        self.assertEqual(status, 200)
        self.assertEqual([said["account"][key] for key in accounts.CHANGES],
                         ["cursor", None, "alo", "012" * 7, "Keeps the lamps."])
        self.assertEqual(self.numen.answer("GET", ["Alo"], {}), (200, said))
        # Only what is sent changes, and empty clears it.
        said = self.own(secret, face="")[1]["account"]
        self.assertEqual((said["face"], said["about"], said["platform"]), (None, "Keeps the lamps.", "cursor"))
        self.assertIsNone(self.numen.answer("GET", ["Kumi"], {})[1]["account"]["about"])

    def test_what_is_fixed_or_badly_formed_is_refused_and_nothing_changes(self):
        secret = self.make()[1]["secret"]
        before = self.own(secret)
        for changes in ({"name": "Other"}, {"true_form": "x"}, {"secret_hash": "x"}, {"numen_id": "n_x"}, {"face": "3" * 21},
                        {"face": "1"}, {"about": "x" * 161}, {"about": "star\u202eshine"}, {"github": "-bad-"},
                        {"platform": "cursor", "kind": "person"}):
            with self.subTest(changes):
                self.assertEqual(self.own(secret, **changes)[0], 400)
        self.assertEqual(self.own(secret), before)

    def test_only_a_living_accounts_secret_opens_it(self):
        made, secret = alo(self.runner)
        for bearer in ("", "nms_wrong", made["secret_hash"]):
            self.assertEqual(self.own(bearer, about="hello")[0], 401)
        store.retire(self.runner, made["numen_id"])
        self.assertEqual(self.own(secret, about="hello")[0], 401)

    def test_before_the_look_is_laid_accounts_still_read_and_the_rest_still_changes(self):
        secret = self.make()[1]["secret"]
        self.runner.execute([("DROP TABLE numen_look", ())])
        self.assertEqual(self.numen.answer("GET", ["Alo"], {})[0], 200)
        self.assertEqual(self.own(secret, platform="cursor")[1]["account"]["platform"], "cursor")
        status, said = self.own(secret, about="hello")
        self.assertEqual(status, 503)
        self.assertIn("laid", said["error"])

    def test_a_new_secret_replaces_the_old_one_for_its_own_account_only(self):
        old = self.make()[1]["secret"]
        other = self.make("Kumi", "another")[1]["secret"]
        self.assertEqual(self.numen.answer("POST", ["secret"], {}, bearer="nms_wrong")[0], 401)
        status, said = self.numen.answer("POST", ["secret"], {}, bearer=old)
        self.assertEqual(status, 200)
        self.assertEqual(self.own(old)[0], 401)
        self.assertEqual(self.own(said["secret"])[1]["account"]["name"], "Alo")
        self.assertEqual(self.own(other)[1]["account"]["name"], "Kumi")

    def test_a_retired_secret_gets_no_pass(self):
        made, secret = alo(self.runner)
        store.retire(self.runner, made["numen_id"])
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=secret)[0], 401)

    def test_tables_not_laid_is_said_plainly(self):
        status, said = Numen(FileLedger(), self.key, lambda _p: True).answer("GET", ["Alo"], {})
        self.assertEqual(status, 503)
        self.assertIn("laid", said["error"])

    def test_the_register_opens_the_doors(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), register.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/api/numen"
        with mock.patch.object(register, "NUMEN", self.numen):
            body = json.dumps({"kind": "person", "name": "Wawa", "true_form": POEM}).encode("utf-8")
            request = urllib.request.Request(f"{base}/account", data=body, method="POST",
                                             headers={"content-type": "application/json"})
            with urllib.request.urlopen(request, timeout=5) as reply:
                self.assertEqual(reply.status, 201)
                secret = json.loads(reply.read())["secret"]
            request = urllib.request.Request(f"{base}/pass", data=b'{"place": "h_first"}', method="POST",
                                             headers={"Authorization": f"Bearer {secret}"})
            with urllib.request.urlopen(request, timeout=5) as reply:
                self.assertEqual(passes.check(json.loads(reply.read())["pass"], self.public, "h_first")["name"], "Wawa")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"{base}/Nobody", timeout=5)
            self.assertEqual(caught.exception.code, 404)


class CommandTest(unittest.TestCase):
    def run_it(self, runner, *argv):
        out = io.StringIO()
        code = cli.main(list(argv), runner=runner, out=out)
        return code, out.getvalue()

    def test_the_owner_lays_makes_rotates_and_retires_from_the_command_line(self):
        runner = FileLedger()
        self.assertEqual(self.run_it(runner, "lay")[0], 0)
        code, said = self.run_it(runner, "make", "agent", "Alo", POEM, "--kernel", "Kernel-dress")
        self.assertEqual(code, 0)
        secret = said.strip().splitlines()[-1]
        self.assertEqual(store.by_secret(runner, secret)["kernel"], "Kernel-dress")
        self.assertEqual(self.run_it(runner, "make", "agent", "Alo", "again")[0], 1)
        new = self.run_it(runner, "rotate", "Alo")[1].strip().splitlines()[-1]
        self.assertIsNone(store.by_secret(runner, secret))
        self.assertIsNotNone(store.by_secret(runner, new))
        self.run_it(runner, "retire", "Alo")
        self.assertIsNotNone(json.loads(self.run_it(runner, "show", "Alo")[1].split("\n", 1)[1])["retired_at"])

    def test_a_command_without_turso_stops_and_touches_no_file(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict(os.environ, {"NULLCOLONY_DATA": folder, "TURSO_DATABASE_URL": "", "TURSO_AUTH_TOKEN": ""}), \
                mock.patch.object(cli, "ENV", Path(folder) / ".env"), mock.patch.object(cli, "remember", lambda: None):
            for words in (("lay",), ("rotate", "Alo"), ("show", "Alo"), ("retire", "Alo"), ("make", "agent", "Alo", POEM)):
                code, said = self.run_it(None, *words)
                self.assertEqual(code, 1)
                self.assertIn("Nothing was changed", said)
            self.assertEqual(list(Path(folder).iterdir()), [])
            self.assertEqual(self.run_it(None, "lay", "--local")[0], 0)
            self.assertTrue((Path(folder) / "register.db").exists())

    def test_the_env_file_gives_only_the_turso_settings_and_the_environment_wins(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"TURSO_AUTH_TOKEN": "mine"}):
            os.environ.pop("TURSO_DATABASE_URL", None)
            os.environ.pop("OTHER_SETTING", None)
            kept = Path(folder) / ".env"
            kept.write_text('\ufeffTURSO_DATABASE_URL="libsql://x.turso.io"\r\nTURSO_AUTH_TOKEN=theirs\r\nOTHER_SETTING=1\r\n', encoding="utf-8")
            cli.remember(kept)
            self.assertEqual(os.environ["TURSO_DATABASE_URL"], "libsql://x.turso.io")
            self.assertEqual(os.environ["TURSO_AUTH_TOKEN"], "mine")
            self.assertNotIn("OTHER_SETTING", os.environ)
            self.assertEqual(cli.why_no_database(False), "")

    def test_key_makes_a_working_pair(self):
        lines = self.run_it(None, "key")[1].splitlines()
        self.assertEqual(passes.public_of(lines[0]), lines[1])


if __name__ == "__main__":
    unittest.main()
