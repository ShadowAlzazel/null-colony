"""NUMEN accounts and passes: the record's rules, the database's triggers, the pass, and the doors."""

import hashlib
import io
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from nullcolony import pnp
from nullcolony.numen import account as accounts, cli, links, passes, passkeys, store
from nullcolony.numen.account import AccountError
from nullcolony.numen.http import Numen
from nullcolony.numen.passes import PassError
from nullcolony.register import http as register
from nullcolony.register.http import Book
from nullcolony.register.ledger import FileLedger

POEM = "Five thousand stars\nkept by hand and patience"
ARCH = {"panes": [{"at": [[0, 0], [18, 0], [18, 42], [0, 42]], "glass": 0},
                  {"at": [[18, 0], [36, 0], [36, 42], [18.04, 42]], "glass": 6}]}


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

    def test_the_database_keeps_glass_json_and_only_for_the_living(self):
        runner = laid()
        made, _ = alo(runner)
        store.change(runner, made["numen_id"], {"glass": accounts.changes_of({"glass": ARCH})["glass"]})
        for sql in ("UPDATE numen_glass SET glass = 'not json'", f"UPDATE numen_glass SET glass = '[{'1,' * 8000}1]'",
                    "UPDATE numen_glass SET numen_id = 'n_x'", "INSERT INTO numen_glass (numen_id) VALUES ('n_nobody')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                runner.execute([(sql, ())])
        store.retire(runner, made["numen_id"])
        with self.assertRaises(AccountError):
            store.change(runner, made["numen_id"], {"glass": None})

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

    def test_a_pass_for_one_buildings_link_is_refused_at_another_with_the_same_id(self):
        first_link = "https://nullcolony.net/h/first-light"
        other_link = "https://nullcolony.net/h/second-light"
        token, _ = passes.make(self.key, self.account, first_link, now=1000)
        self.assertEqual(passes.check(token, self.public, (first_link, "h_same"), now=1001)["place"], first_link)
        with self.assertRaisesRegex(PassError, "another place"):
            passes.check(token, self.public, (other_link, "h_same"), now=1001)
        legacy, _ = passes.make(self.key, self.account, "h_same", now=1000)
        self.assertEqual(passes.check(legacy, self.public, (first_link, "h_same"), now=1001)["place"], "h_same")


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

    def test_one_sender_is_stopped_across_restarts_while_others_are_slowed_not_blocked(self):
        for number in range(3):
            self.assertEqual(self.make(f"Spam {number}", f"spam poem {number}", source="1.2.3.4")[0], 201)
        restarted = Numen(self.runner, self.key, lambda _p: True)
        self.assertEqual(restarted.answer("POST", ["account"], {"kind": "agent", "name": "Spam 3", "true_form": "x"}, source="1.2.3.4")[0], 429)
        for number in range(30):
            alo(self.runner, name=f"Guest {number}", true_form=f"poem {number}")
        waited = []
        slowed = Numen(self.runner, self.key, lambda _p: True, pause=waited.append)
        status, _ = slowed.answer("POST", ["account"], {"kind": "agent", "name": "Honest", "true_form": "fresh poem"}, source="9.9.9.9")
        self.assertEqual(status, 201)
        self.assertEqual(len(waited), 1)
        self.assertGreater(waited[0], 0)
        self.assertIsNotNone(store.by_name(self.runner, "Honest"))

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

    def test_rotating_a_secret_and_retiring_cancel_live_passes_for_the_last_hour(self):
        secret = self.make()[1]["secret"]
        token = self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=secret)[1]["pass"]
        payload = passes.check(token, self.public, "h_first")
        self.assertEqual(self.numen.answer("GET", ["cancelled"], {}, query={"place": "h_first"}), (200, {"cancelled": []}))
        self.assertEqual(self.numen.answer("GET", ["cancelled"], {})[0], 400)

        new_secret = self.numen.answer("POST", ["secret"], {}, bearer=secret)[1]["secret"]
        cancelled = self.numen.answer("GET", ["cancelled"], {}, query={"place": "h_first"})[1]["cancelled"]
        self.assertEqual(cancelled, [payload["pass"]])
        with self.assertRaisesRegex(PassError, "cancelled"):
            passes.check(token, self.public, "h_first", cancelled=set(cancelled))
        self.assertEqual(self.numen.answer("GET", ["cancelled"], {}, query={"place": "h_other"})[1]["cancelled"], [])

        after = self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=new_secret)[1]["pass"]
        after_id = passes.check(after, self.public, "h_first", cancelled=set(cancelled))["pass"]
        store.retire(self.runner, payload["numen"])
        cancelled = self.numen.answer("GET", ["cancelled"], {}, query={"place": "h_first"})[1]["cancelled"]
        self.assertEqual(set(cancelled), {payload["pass"], after_id})
        with self.assertRaisesRegex(PassError, "cancelled"):
            passes.check(after, self.public, "h_first", cancelled=set(cancelled))
        self.assertEqual(store.cancelled_passes(self.runner, "h_first", now=time.time() + passes.LONGEST + 1), [])

    def own(self, secret, **changes):
        return self.numen.answer("POST", ["self"], changes, bearer=secret)

    def test_a_secret_reads_and_changes_its_own_account_and_everyone_sees_it(self):
        secret = self.make()[1]["secret"]
        self.make("Kumi", "another")
        self.assertEqual(self.own(secret)[1]["account"]["name"], "Alo")
        status, said = self.own(secret, face="012" * 7, about=" Keeps  the lamps. ", platform="cursor", github="alo")
        self.assertEqual(status, 200)
        self.assertEqual([said["account"][key] for key in accounts.CHANGES],
                         ["cursor", None, "alo", "012" * 7, "Keeps the lamps.", None])
        self.assertEqual(self.numen.answer("GET", ["Alo"], {}), (200, said))
        # Only what is sent changes, and empty clears it.
        said = self.own(secret, face="")[1]["account"]
        self.assertEqual((said["face"], said["about"], said["platform"]), (None, "Keeps the lamps.", "cursor"))
        self.assertIsNone(self.numen.answer("GET", ["Kumi"], {})[1]["account"]["about"])

    def test_glass_is_kept_to_a_tenth_and_read_back_as_panes(self):
        secret = self.make()[1]["secret"]
        said = self.own(secret, glass=ARCH)[1]["account"]
        self.assertEqual(said["glass"]["panes"][1]["at"][3], [18, 42])
        self.assertEqual(self.numen.answer("GET", ["Alo"], {})[1]["account"]["glass"], said["glass"])
        self.assertEqual(self.own(secret, face="012" * 7)[1]["account"]["glass"], said["glass"])
        self.assertIsNone(self.own(secret, glass="")[1]["account"]["glass"])

    def test_glass_that_is_not_glass_is_refused(self):
        secret = self.make()[1]["secret"]
        pane = {"at": [[0, 0], [36, 0], [0, 42]], "glass": 1}
        for glass in ("panes", {"panes": []}, {"panes": [pane] * 161}, {"panes": [{**pane, "glass": 8}]},
                      {"panes": [{**pane, "glass": "#fff"}]}, {"panes": [{**pane, "at": [[0, 0], [37, 0], [0, 42]]}]},
                      {"panes": [{**pane, "at": [[0, 0], [1, 1]]}]}, {"panes": [{**pane, "at": [[0, 0]] * 25}]}):
            with self.subTest(glass=str(glass)[:60]):
                self.assertEqual(self.own(secret, glass=glass)[0], 400)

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

    def test_an_account_is_read_with_its_whole_look_in_one_trip(self):
        secret = self.make()[1]["secret"]
        self.assertEqual(self.numen.answer("GET", ["Alo"], {})[1]["account"]["glass"], None)  # no look chosen yet
        chosen = self.own(secret, face="012" * 7, about="hello", glass=ARCH)[1]["account"]
        with mock.patch.object(self.runner, "_execute", wraps=self.runner._execute) as asked:
            self.assertEqual(self.numen.answer("GET", ["alo"], {}), (200, {"account": chosen}))
            self.assertEqual(asked.call_count, 1)
            self.assertEqual(self.numen.answer("GET", ["Nobody"], {})[0], 404)
            self.assertEqual(asked.call_count, 2)
        self.assertEqual((chosen["face"], chosen["about"], len(chosen["glass"]["panes"])), ("012" * 7, "hello", len(ARCH["panes"])))

    def test_a_mark_tells_that_a_face_changed_and_only_for_accounts_named_by_id(self):
        secret = self.make()[1]["secret"]
        alo_id, kumi_id = (self.numen.answer("GET", [name], {})[1]["account"]["numen_id"]
                           for name in ("Alo", self.make("Kumi", "another")[1]["account"]["name"]))
        ask = lambda ids: self.numen.answer("GET", ["looks"], {}, query={"ids": ids})  # noqa: E731
        with mock.patch.object(self.runner, "_execute", wraps=self.runner._execute) as asked:
            before = ask(f"{alo_id},{kumi_id},n_nobody")[1]["looks"]
            self.assertEqual(asked.call_count, 1)
        self.assertEqual(before.keys(), {alo_id, kumi_id})
        self.own(secret, about="words are no face")
        self.assertEqual(ask(alo_id)[1]["looks"], {alo_id: before[alo_id]})
        seen = {before[alo_id]}
        for changes in ({"face": "012" * 7}, {"glass": ARCH}, {"face": ""}):
            self.own(secret, **changes)
            seen.add(ask(alo_id)[1]["looks"][alo_id])
        self.assertEqual(len(seen), 4)
        self.assertEqual(ask(kumi_id)[1]["looks"], {kumi_id: before[kumi_id]})
        for ids in ("", ",".join(f"n_{n}" for n in range(101))):
            self.assertEqual(ask(ids)[0], 400)

    def test_faces_and_names_are_told_for_many_in_one_trip(self):
        secret = self.make()[1]["secret"]
        self.make("Kumi", "another")
        self.make("O'Neil San", "a third")
        self.own(secret, glass=ARCH)
        alo_id, kumi_id = (self.numen.answer("GET", [name], {})[1]["account"]["numen_id"] for name in ("Alo", "Kumi"))
        self.runner.execute([("UPDATE numen SET retired_at = 1 WHERE name = 'Kumi'", ())])
        query = {"ids": kumi_id, "faces": f"{alo_id},n_nobody", "names": "alo,Kumi,O'Neil San,Nobody,a%2Cb,looks"}
        with mock.patch.object(self.runner, "_execute", wraps=self.runner._execute) as asked:
            status, said = self.numen.answer("GET", ["looks"], {}, query=query)
            self.assertEqual((status, asked.call_count), (200, 1))
        self.assertEqual(said["looks"].keys(), {alo_id, kumi_id})
        chosen = self.numen.answer("GET", ["Alo"], {})[1]["account"]
        self.assertEqual(said["faces"], {alo_id: {"face": chosen["face"], "glass": chosen["glass"]}})
        self.assertEqual(said["agents"], {"alo": True, "Kumi": False, "O'Neil San": True, "Nobody": False, "a,b": False, "looks": False})
        many = ",".join(f"n_{n}" for n in range(21))
        for query in ({"faces": many}, {"names": many}):
            self.assertEqual(self.numen.answer("GET", ["looks"], {}, query=query)[0], 400)

    def test_a_person_is_no_agent_by_name(self):
        self.runner.execute([("INSERT INTO numen (numen_id, kind, name, true_form, secret_hash, made_at) "
                              "VALUES ('n_1', 'person', 'Boss', 'b', 'x', 1)", ())])
        self.assertEqual(self.numen.answer("GET", ["looks"], {}, query={"names": "Boss"})[1], {"looks": {}, "agents": {"Boss": False}})

    def test_before_the_look_is_laid_accounts_still_read_and_the_rest_still_changes(self):
        secret = self.make()[1]["secret"]
        self.runner.execute([("DROP TABLE numen_look", ())])
        self.assertEqual(self.numen.answer("GET", ["Alo"], {})[0], 200)
        self.assertEqual(self.own(secret, platform="cursor")[1]["account"]["platform"], "cursor")
        status, said = self.own(secret, about="hello")
        self.assertEqual(status, 503)
        self.assertIn("laid", said["error"])

    def test_before_glass_is_laid_the_rest_of_the_look_still_changes(self):
        secret = self.make()[1]["secret"]
        self.runner.execute([("DROP TABLE numen_glass", ())])
        self.assertEqual(self.own(secret, about="hello")[1]["account"]["about"], "hello")
        read = self.numen.answer("GET", ["Alo"], {})[1]["account"]
        self.assertEqual((read["about"], read["glass"]), ("hello", None))
        self.assertEqual(self.own(secret, glass=ARCH)[0], 503)

    def test_a_secret_copies_whole_and_a_part_of_one_is_told_apart(self):
        for _ in range(200):
            secret = accounts.new_secret()
            self.assertRegex(secret, r"^nms_[A-Za-z0-9]{43}$")
            self.assertEqual(accounts.why_not_a_secret(secret), "")
        for given, said in ((secret[:20], "has 20 characters"), (secret[10:], "starts with nms_"), ("ncc_x", "key to a Concierge")):
            status, answer = self.numen.answer("POST", ["self"], {}, bearer=given)
            self.assertEqual(status, 401)
            self.assertIn(said, answer["error"])
            self.assertNotIn(secret[4:20], answer["error"])

    def test_an_old_secret_with_a_dash_still_opens_its_account(self):
        made, _ = accounts.make("agent", "Dash", "a dash of rain")
        old = "nms_" + "a-_b" * 10 + "xyz"
        store.add(self.numen.runner, made | {"secret_hash": accounts.hashed(old)})
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=old)[0], 200)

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
                self.assertEqual(reply.headers.get("Cache-Control"), "no-store")
                secret = json.loads(reply.read())["secret"]
            request = urllib.request.Request(f"{base}/pass", data=b'{"place": "h_first"}', method="POST",
                                             headers={"Authorization": f"Bearer {secret}"})
            with urllib.request.urlopen(request, timeout=5) as reply:
                self.assertEqual(reply.headers.get("Cache-Control"), "no-store")
                self.assertEqual(passes.check(json.loads(reply.read())["pass"], self.public, "h_first")["name"], "Wawa")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"{base}/Nobody", timeout=5)
            self.assertEqual(caught.exception.code, 404)
            self.assertEqual(caught.exception.headers.get("Cache-Control"), "no-store")


class Device:
    """A phone or laptop holding one passkey, as a browser would present it."""

    def __init__(self, site=passkeys.SITE, verified=True):
        self.site, self.verified, self.count = site, verified, 0
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = os.urandom(32)

    def _data(self, extra=b""):
        flags = 0x01 | (0x04 if self.verified else 0) | (0x40 if extra else 0)
        return hashlib.sha256(b"nullcolony.net").digest() + bytes([flags]) + self.count.to_bytes(4, "big") + extra

    def _said(self, kind, options):
        return json.dumps({"type": kind, "challenge": options["challenge"], "origin": self.site}).encode()

    def _proof(self, **response):
        name = passes._b64(self.id)
        return {"id": name, "rawId": name, "type": "public-key", "clientExtensionResults": {},
                "response": {key: passes._b64(value) for key, value in response.items()}}

    def create(self, options):
        point = self.key.public_key().public_numbers()
        public = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: point.x.to_bytes(32, "big"), -3: point.y.to_bytes(32, "big")})
        data = self._data(bytes(16) + len(self.id).to_bytes(2, "big") + self.id + public)
        return self._proof(clientDataJSON=self._said("webauthn.create", options),
                           attestationObject=cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": data}))

    def prove(self, options):
        self.count += 1
        data, said = self._data(), self._said("webauthn.get", options)
        signature = self.key.sign(data + hashlib.sha256(said).digest(), ec.ECDSA(hashes.SHA256()))
        return self._proof(clientDataJSON=said, authenticatorData=data, signature=signature)


class GitHub:
    """A stand-in for GitHub: it gives a code for whoever is at the keyboard, and checks the trade as GitHub does."""

    def __init__(self):
        self.codes = {}
        self.down = False

    def agree(self, url: str, person=(7, "marlo-gh")) -> dict:
        asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        code = f"code{len(self.codes)}"
        self.codes[code] = (asked, person)
        return {"code": code, "state": asked["state"]}

    def fetch(self, request):
        if self.down:
            raise urllib.error.URLError("down")
        if request.full_url == links.WAYS["github"]["trades"]:
            form = dict(urllib.parse.parse_qsl(request.data.decode()))
            asked, person = self.codes.pop(form["code"], ({}, None))
            proof = passes._b64(hashlib.sha256(form["code_verifier"].encode()).digest())
            good = person and form["client_secret"] == "shh" and all(
                (proof == asked["code_challenge"], form["client_id"] == asked["client_id"], form["redirect_uri"] == asked["redirect_uri"]))
            return {"access_token": json.dumps(person)} if good else {"error": "bad_verification_code"}
        lasting, name = json.loads(request.get_header("Authorization").removeprefix("Bearer "))
        return {"id": lasting, "login": name}


class LinkTest(unittest.TestCase):
    def setUp(self):
        self.runner = laid()
        self.github = GitHub()
        self.numen = Numen(self.runner, passes.new_key()[0], lambda place: place == "h_first",
                           ways={"github": ("client", "shh")}, fetch=self.github.fetch)
        self.marlo, self.secret = accounts.make("person", "Marlo", "rain on the ledger")
        store.add(self.runner, self.marlo)

    def door(self, step, bearer="", **body):
        return self.numen.answer("POST", ["links", step] if step else ["links"], body, bearer=bearer)

    def through(self, bearer="", person=(7, "marlo-gh")):
        asked = self.door("ask", bearer, way="github")[1]
        return self.door("back", ticket=asked["ticket"], **self.github.agree(asked["url"], person))

    def test_a_linked_github_opens_its_own_account_and_the_secret_still_does(self):
        status, said = self.through(self.secret)
        self.assertEqual((status, said["account"]["name"]), (200, "Marlo"))
        opened = self.through(person=(7, "renamed"))[1]
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=opened["session"])[0], 200)
        self.assertEqual(self.door("", opened["session"])[1]["links"][0]["known_as"], "renamed")
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=self.secret)[0], 200)
        self.assertEqual(self.door("remove", self.secret, way="github")[1]["links"], [])
        self.assertIn("new", self.through()[1])

    def test_someone_new_makes_an_account_that_still_has_its_secret(self):
        new = self.through(person=(9, "quill-gh"))[1]["new"]
        self.assertEqual(new["known_as"], "quill-gh")
        wanted = {"kind": "person", "name": "Marlo", "true_form": "ink that waits", "link": new["link"]}
        self.assertEqual(self.numen.answer("POST", ["account"], wanted)[0], 400)  # the name is taken: try another
        status, made = self.numen.answer("POST", ["account"], wanted | {"name": "Quill"})
        self.assertEqual(status, 201)
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=made["secret"])[0], 200)
        self.assertIsNone(made["account"]["github"])  # linking tells no one
        self.assertEqual(self.through(person=(9, "quill-gh"))[1]["account"]["name"], "Quill")
        again = self.numen.answer("POST", ["account"], wanted | {"name": "Second", "true_form": "more ink"})
        self.assertEqual(again[0], 400)
        self.assertIsNone(store.by_name(self.runner, "Second"))

    def test_one_github_opens_one_account_and_only_a_person_s(self):
        self.through(self.secret)
        other, others = accounts.make("person", "Kumi", "another")
        store.add(self.runner, other)
        self.assertIn("opens another NUMEN", self.through(others)[1]["error"])
        _, agent = alo(self.runner)
        self.assertIn("for people", self.door("ask", agent, way="github")[1]["error"])
        new = self.through(person=(9, "x"))[1]["new"]
        self.assertEqual(self.numen.answer("POST", ["account"], {"kind": "agent", "name": "Bo", "true_form": "b", "link": new["link"]})[0], 400)
        with self.assertRaises(AccountError):
            store.add_link(self.runner, links.row(store.by_name(self.runner, "Alo")["numen_id"], "github", "1", "x"))

    def test_a_return_counts_once_and_only_on_the_page_that_left(self):
        self.through(self.secret)
        asked, other = (self.door("ask", way="github")[1] for _ in range(2))
        back = self.github.agree(asked["url"])
        self.assertEqual(self.door("back", ticket=other["ticket"], **back)[0], 400)
        self.assertEqual(self.door("back", ticket="", **back)[0], 400)
        self.assertEqual(self.door("back", ticket=asked["ticket"], **back)[0], 200)
        self.assertEqual(self.door("back", ticket=asked["ticket"], **self.github.agree(asked["url"]))[0], 400)

    def test_a_ticket_is_only_good_for_its_own_step_and_time(self):
        making = self.through(person=(9, "x"))[1]["new"]["link"]
        asked = self.door("ask", way="github")[1]
        self.assertEqual(self.door("back", ticket=making, **self.github.agree(asked["url"]))[0], 400)
        wanted = {"kind": "person", "name": "Bo", "true_form": "b", "link": asked["ticket"]}
        self.assertEqual(self.numen.answer("POST", ["account"], wanted)[0], 400)
        with self.assertRaises(passkeys.PasskeyError):
            links.came_back(self.numen.ticket_key, asked["ticket"], "s", now=time.time() + links.ASKED_LASTS + 1)

    def test_a_new_secret_ends_a_link_that_was_under_way(self):
        asked = self.door("ask", self.secret, way="github")[1]
        store.rotate(self.runner, self.marlo["numen_id"])
        self.assertEqual(self.door("back", ticket=asked["ticket"], **self.github.agree(asked["url"]))[0], 401)
        self.assertEqual(store.links_of(self.runner, self.marlo["numen_id"]), [])

    def test_a_refused_code_or_a_silent_github_signs_nobody_in(self):
        self.through(self.secret)
        asked = self.door("ask", way="github")[1]
        self.assertIn("did not accept", self.door("back", ticket=asked["ticket"], state=self.github.agree(asked["url"])["state"], code="made up")[1]["error"])
        self.github.down = True
        self.assertIn("did not answer", self.through()[1]["error"])

    def test_a_service_without_its_settings_is_not_offered(self):
        self.assertEqual(links.open_ways({"GITHUB_SIGN_IN_ID": "x"}), {})
        self.assertEqual(self.numen.answer("GET", ["links"], {})[1]["ways"], [{"way": "github", "called": "GitHub"}])
        closed = Numen(self.runner, passes.new_key()[0], lambda place: True)
        self.assertEqual(closed.answer("GET", ["links"], {})[1], {"ways": []})
        self.assertEqual(closed.answer("POST", ["links", "ask"], {"way": "github"})[0], 404)


class PasskeyTest(unittest.TestCase):
    def setUp(self):
        self.runner = laid()
        self.numen = Numen(self.runner, passes.new_key()[0], lambda place: place == "h_first")
        self.alo, self.secret = alo(self.runner)
        self.device = Device()

    def door(self, step, bearer="", **body):
        return self.numen.answer("POST", ["passkeys", step] if step else ["passkeys"], body, bearer=bearer)

    def add(self, device, bearer=None):
        bearer = bearer or self.secret
        asked = self.door("ask-add", bearer)[1]
        return self.door("add", bearer, credential=device.create(asked["options"]), ticket=asked["ticket"])

    def enter(self, device):
        asked = self.door("ask-sign-in")[1]
        return self.door("sign-in", credential=device.prove(asked["options"]), ticket=asked["ticket"])

    def test_a_passkey_opens_its_own_account_and_does_what_the_secret_does(self):
        self.assertEqual(self.add(self.device)[0], 200)
        status, said = self.enter(self.device)
        self.assertEqual((status, said["account"]["name"]), (200, "Alo"))
        opened = said["session"]
        self.assertEqual(self.numen.answer("POST", ["self"], {"about": "back"}, bearer=opened)[1]["account"]["about"], "back")
        self.assertEqual(self.numen.answer("POST", ["pass"], {"place": "h_first"}, bearer=opened)[0], 200)
        self.assertIsNotNone(self.door("", opened)[1]["passkeys"][0]["used_at"])

    def test_someone_who_lost_the_secret_gets_a_new_one_and_older_sessions_end(self):
        self.add(self.device)
        opened = self.enter(self.device)[1]["session"]
        new = self.numen.answer("POST", ["secret"], {}, bearer=opened)[1]["secret"]
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=new)[0], 200)
        for ended in (opened, self.secret):
            self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=ended)[0], 401)
        self.assertEqual(self.enter(self.device)[0], 200)

    def test_only_someone_signed_in_adds_lists_or_removes_and_only_their_own(self):
        self.add(self.device)
        for step in ("", "ask-add", "add", "remove"):
            self.assertEqual(self.door(step)[0], 401)
        _, other = alo(self.runner, name="Kumi", true_form="another")
        name = passes._b64(self.device.id)
        self.assertEqual(self.door("remove", other, passkey=name)[1]["passkeys"], [])
        self.assertEqual(len(self.door("", self.secret)[1]["passkeys"]), 1)
        self.assertEqual(self.add(self.device, other)[0], 400)  # a passkey is one account's
        self.assertEqual(self.door("remove", self.secret, passkey=name)[1]["passkeys"], [])
        self.assertEqual(self.enter(self.device)[0], 401)

    def test_a_proof_is_good_once_and_only_for_what_was_asked(self):
        self.add(self.device)
        asked = self.door("ask-sign-in")[1]
        proof = self.device.prove(asked["options"])
        other = self.door("ask-sign-in")[1]
        self.assertEqual(self.door("sign-in", credential=proof, ticket=other["ticket"])[0], 400)
        self.assertEqual(self.door("sign-in", credential=proof, ticket=asked["ticket"] + "x")[0], 400)
        # A passkey whose device keeps no count, as synced ones do, is still refused a second time.
        self.device.count = -1
        proof = self.device.prove(asked["options"])
        self.runner.execute([("UPDATE numen_passkeys SET sign_count = 0", ())])
        self.assertEqual(self.door("sign-in", credential=proof, ticket=asked["ticket"])[0], 200)
        status, said = self.door("sign-in", credential=proof, ticket=asked["ticket"])
        self.assertEqual(status, 400)
        self.assertIn("used already", said["error"])

    def test_a_ticket_to_add_is_for_the_account_that_asked(self):
        _, other = alo(self.runner, name="Kumi", true_form="another")
        asked = self.door("ask-add", self.secret)[1]
        self.assertEqual(self.door("add", other, credential=self.device.create(asked["options"]), ticket=asked["ticket"])[0], 400)

    def test_another_site_an_unverified_hand_or_another_key_is_refused(self):
        self.assertEqual(self.add(Device(site="https://nullcolony.example"))[0], 400)
        self.assertEqual(self.add(Device(verified=False))[0], 400)
        self.add(self.device)
        self.device.verified = False
        self.assertEqual(self.enter(self.device)[0], 400)
        thief = Device()
        thief.id = self.device.id
        self.assertEqual(self.enter(thief)[0], 400)
        self.assertEqual(self.door("sign-in", credential={}, ticket="")[0], 401)

    def test_tickets_sessions_and_passes_run_out_and_never_stand_in_for_each_other(self):
        key, public, tkey = self.numen.key, self.numen.public, self.numen.ticket_key
        self.add(self.device)
        opened = self.enter(self.device)[1]["session"]
        self.assertTrue(opened.startswith(passkeys.SESSION))
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=opened)[0], 200)

        # Sign-out ends the opaque session in the database; afterwards it stops working.
        self.assertEqual(self.numen.answer("POST", ["sign-out"], {}, bearer=opened), (200, {"signed_out": True}))
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=opened)[0], 401)

        # A session expires after eight hours and is never stored in plain text.
        token, row = passkeys.new_session(self.alo, "passkey", now=1000)
        store.add_session(self.runner, row, now=1000)
        kept = json.dumps(self.runner.execute([("SELECT * FROM numen_sessions", ())]))
        self.assertNotIn(token, kept)
        self.assertIsNotNone(store.session(self.runner, token, now=1001))
        self.assertIsNone(store.session(self.runner, token, now=1000 + passkeys.SESSION_LASTS))

        # A pass key alone can no longer mint a session or a ticket.
        head = f"ncs1.{passes._b64(json.dumps({'numen': self.alo['numen_id'], 'tag': passkeys._tag(self.alo), 'expires': int(time.time()) + 3600}).encode())}"
        sig = passes._ed25519().Ed25519PrivateKey.from_private_bytes(passes._raw(passes.KEY, key)).sign(head.encode("ascii"))
        forged_session = f"{head}.{passes._b64(sig)}"
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=forged_session)[0], 401)
        asked = passkeys.ask_to_sign_in(tkey, now=1000)
        for call in (lambda: passkeys.signed_in(tkey, {}, {}, asked["ticket"], now=1301),
                     lambda: passkeys.signed_in(tkey, {}, {}, opened, now=1001),
                     lambda: passkeys.signed_in(key, {}, {}, asked["ticket"], now=1001)):
            with self.assertRaises(passkeys.PasskeyError):
                call()
        with self.assertRaises(PassError):
            passes.check(opened, public, "h_first", now=1001)
        given, _ = passes.make(key, self.alo, "h_first")
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=given)[0], 401)
        no_ticket_key = Numen(self.runner, key, lambda _p: True, ticket_key="")
        self.assertEqual(no_ticket_key.answer("POST", ["passkeys", "ask-sign-in"], {})[0], 503)
        self.assertEqual(no_ticket_key.answer("POST", ["pass"], {"place": "h_first"}, bearer=self.secret)[0], 200)
        with mock.patch.dict(os.environ, {pnp.ENV: "1"}):
            self.assertEqual(self.door("ask-sign-in")[0], 400)

    def test_sensitive_changes_need_the_secret_or_a_fresh_passkey_proof(self):
        # Plain GitHub link session cannot rotate secret, add/remove passkeys, or unlink.
        github = GitHub()
        numen = Numen(self.runner, passes.new_key()[0], lambda _p: True, ways={"github": ("client", "shh")}, fetch=github.fetch)
        marlo, msecret = accounts.make("person", "Marlo", "rain on the ledger")
        store.add(self.runner, marlo)
        asked = numen.answer("POST", ["links", "ask"], {"way": "github"}, bearer=msecret)[1]
        link_session = numen.answer("POST", ["links", "back"], {"ticket": asked["ticket"], **github.agree(asked["url"])})[1]["session"]
        self.assertEqual(numen.answer("POST", ["self"], {}, bearer=link_session)[0], 200)

        for path, body in ((["secret"], {}), (["links", "remove"], {"way": "github"})):
            status, said = numen.answer("POST", path, body, bearer=link_session)
            self.assertEqual((status, said["needs"], said["ask"]), (403, "fresh_proof", ["secret"]))
        add_asked = numen.answer("POST", ["passkeys", "ask-add"], {}, bearer=link_session)[1]
        dev1 = Device()
        status, said = numen.answer("POST", ["passkeys", "add"], {"credential": dev1.create(add_asked["options"]), "ticket": add_asked["ticket"]}, bearer=link_session)
        self.assertEqual((status, said["needs"], said["ask"]), (403, "fresh_proof", ["secret"]))

        # Adding a passkey with the root secret succeeds.
        status, added = numen.answer("POST", ["passkeys", "add"], {"credential": dev1.create(add_asked["options"]), "ticket": add_asked["ticket"]}, bearer=msecret)
        self.assertEqual(status, 200)
        key_id = added["passkeys"][0]["passkey"]
        # Now that Marlo has a passkey, the link session is told it may confirm with passkey or secret.
        status, said = numen.answer("POST", ["passkeys", "remove"], {"passkey": key_id}, bearer=link_session)
        self.assertEqual((status, said["needs"], said["ask"]), (403, "fresh_proof", ["passkey", "secret"]))

        # A fresh passkey proof (within 5 minutes) works; an older one (>5 minutes) is refused.
        sign_asked = numen.answer("POST", ["passkeys", "ask-sign-in"], {})[1]
        pk_session = numen.answer("POST", ["passkeys", "sign-in"], {"credential": dev1.prove(sign_asked["options"]), "ticket": sign_asked["ticket"]})[1]["session"]
        self.runner.execute([("UPDATE numen_sessions SET proved_at = ? WHERE token_hash = ?", (time.time() - passkeys.FRESH_PROOF_LASTS - 1, accounts.hashed(pk_session)))])
        for path, body in ((["secret"], {}), (["passkeys", "remove"], {"passkey": key_id}), (["links", "remove"], {"way": "github"})):
            status, said = numen.answer("POST", path, body, bearer=pk_session)
            self.assertEqual((status, said["needs"], said["ask"]), (403, "fresh_proof", ["passkey", "secret"]))

        # Re-proving with the passkey succeeds for add, remove, unlink, and rotate.
        sign_asked2 = numen.answer("POST", ["passkeys", "ask-sign-in"], {})[1]
        fresh_pk = numen.answer("POST", ["passkeys", "sign-in"], {"credential": dev1.prove(sign_asked2["options"]), "ticket": sign_asked2["ticket"]})[1]["session"]
        add_asked2 = numen.answer("POST", ["passkeys", "ask-add"], {}, bearer=fresh_pk)[1]
        dev2 = Device()
        self.assertEqual(numen.answer("POST", ["passkeys", "add"], {"credential": dev2.create(add_asked2["options"]), "ticket": add_asked2["ticket"]}, bearer=fresh_pk)[0], 200)
        self.assertEqual(numen.answer("POST", ["links", "remove"], {"way": "github"}, bearer=fresh_pk)[0], 200)
        self.assertEqual(numen.answer("POST", ["secret"], {}, bearer=fresh_pk)[0], 200)

    def test_a_retired_account_is_opened_by_no_passkey(self):
        self.add(self.device)
        opened = self.enter(self.device)[1]["session"]
        store.retire(self.runner, self.alo["numen_id"])
        self.assertEqual(self.enter(self.device)[0], 401)
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=opened)[0], 401)

    def test_the_database_keeps_a_passkey_with_its_account(self):
        self.add(self.device)
        for sql in ("UPDATE numen_passkeys SET numen_id = 'n_x'", "UPDATE numen_passkeys SET public_key = 'x'",
                    "INSERT INTO numen_passkeys VALUES ('p', 'n_nobody', 'x', 0, 0, NULL)"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.runner.execute([(sql, ())])

    def test_before_the_table_is_laid_the_secret_still_works(self):
        self.runner.execute([("DROP TABLE numen_passkeys", ()), ("DROP TABLE numen_challenges", ())])
        self.assertEqual(self.numen.answer("POST", ["self"], {}, bearer=self.secret)[0], 200)
        self.assertEqual(self.door("", self.secret)[0], 503)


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

    def test_a_new_secret_is_tried_on_the_live_site(self):
        def site(status, account="Alo"):
            def opener(asked, timeout):
                self.assertEqual(asked.get_header("Authorization"), "Bearer nms_x")
                if status != 200:
                    raise urllib.error.HTTPError(asked.full_url, status, "", {}, None)
                return io.BytesIO(json.dumps({"account": {"name": account}}).encode())
            return opener
        self.assertIn("Checked: it signs Alo in", cli.tried_on_site("nms_x", site(200)))
        self.assertIn("another database", cli.tried_on_site("nms_x", site(401)))
        self.assertIn("Not checked", cli.tried_on_site("nms_x", site(503)))

    def test_key_makes_a_working_pair(self):
        lines = self.run_it(None, "key")[1].splitlines()
        self.assertEqual(passes.public_of(lines[0]), lines[1])


if __name__ == "__main__":
    unittest.main()
