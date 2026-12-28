"""The P = NP switch: ownership by presence and one-time pads, and nothing believed that crossed a network."""

import contextlib
import io
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from nullcolony import pnp, relay
from nullcolony.register import http as register
from nullcolony.register.http import Book, RegisterError

SWITCH = {pnp.ENV: "1"}


def resolves_to(*addresses):
    return lambda host, port, proto=0: [(2, 1, 6, "", (address, port)) for address in addresses]


PUBLIC = mock.patch.object(register.socket, "getaddrinfo", resolves_to("93.184.216.34"))


class MacTest(unittest.TestCase):
    def test_a_one_time_mac_tells_every_change(self):
        key = os.urandom(32)
        message = b'{"id":"h_far","reach":"https://far.example.com"}'
        given = pnp.tag(key, message)
        self.assertTrue(pnp.check(key, message, given))
        for changed in (message[:-1], message + b" ", message.replace(b"far", b"fax", 1), b"", b"\x00" * 15, b"\x00" * 16):
            self.assertFalse(pnp.check(key, changed, given), changed)
        self.assertFalse(pnp.check(os.urandom(32), message, given))
        # Blocks of zeros of different lengths are different messages.
        self.assertNotEqual(pnp.tag(key, b"\x00" * 15), pnp.tag(key, b"\x00" * 30))
        self.assertNotEqual(pnp.tag(key, b""), pnp.tag(key, b"\x00"))
        with self.assertRaises(ValueError):
            pnp.tag(b"short", message)

    def test_a_pad_is_used_once_on_each_side(self):
        with TemporaryDirectory() as tmp:
            made = pnp.make(Path(tmp) / "here.pad", 128)
            with self.assertRaises(FileExistsError):
                pnp.make(made, 128)
            there = Path(tmp) / "there.pad"
            there.write_bytes(made.read_bytes())
            sender, receiver = pnp.Pad(made), pnp.Pad(there)

            first = sender.sign({"id": "h_far", "name": "Far"})
            self.assertTrue(receiver.accept(first))
            self.assertFalse(receiver.accept(first), "heard again")
            self.assertFalse(receiver.accept({**first, "name": "Near"}), "changed on the way")

            # A message lost on the way does not stop the next: the receiver moves past it.
            sender.sign({"id": "h_far", "n": 2})
            third = sender.sign({"id": "h_far", "n": 3})
            self.assertTrue(receiver.accept(third))
            self.assertEqual(pnp.Pad(there).used(), 96)

            fourth = sender.sign({"id": "h_far", "n": 4})
            with self.assertRaises(ValueError):
                sender.sign({"id": "h_far", "n": 5})
            self.assertTrue(receiver.accept(fourth))
            self.assertEqual(receiver.left(), 0)

            # From a hardware source: exactly the bytes it gave, and never short.
            source = Path(tmp) / "dice.bin"
            source.write_bytes(bytes(range(64)))
            self.assertEqual(pnp.make(Path(tmp) / "dice.pad", 64, source).read_bytes(), bytes(range(64)))
            with self.assertRaises(ValueError):
                pnp.make(Path(tmp) / "short.pad", 65, source)


class SwitchedRegisterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pads = Path(self.tmp.name) / "pads" / "register"
        self.far = {}
        self.body = {"id": "h_far", "name": "Far Light", "reach": "https://far.example.com", "public": "https://far.example.com"}

    def book(self, **kwargs):
        fetch = lambda reach: {"floors": [], "id": self.far.get(reach)}  # noqa: E731
        return Book(fetch=fetch, pads=self.pads, **kwargs)

    def building_pad(self):
        made = pnp.make(self.pads / "far-light.pad", 4096)
        copy = Path(self.tmp.name) / "building" / "pads" / "home.example.net.pad"
        copy.parent.mkdir(parents=True)
        copy.write_bytes(made.read_bytes())
        return pnp.Pad(copy)

    def test_the_cloud_freezes_and_keeps_routing(self):
        self.far["https://far.example.com"] = "h_far"
        cloud = self.book(cloud=True, assume_p_eq_np=False)
        with PUBLIC:
            claim = cloud.ping(self.body)["claim"]
            cloud._assume = True
            # Nothing changed: the listing is kept fresh, and nothing else.
            again = cloud.ping({**self.body, "claim": claim, "relay": "r" * 32})
            self.assertEqual(again["address"], "far-light")
            self.assertNotIn("claim", again)
            self.assertIsNone(cloud.relay_for("far-light"))
            # Its claim, which crossed a network, moves nothing now. Nor does a new name.
            self.far["https://moved.example.com"] = "h_far"
            for change in ({"reach": "https://moved.example.com"}, {"name": "Impostor"}):
                with self.assertRaises(RegisterError) as frozen:
                    cloud.ping({**self.body, "claim": claim, **change})
                self.assertEqual(frozen.exception.status, 403)
                self.assertIn("cloud", str(frozen.exception))
            with self.assertRaises(RegisterError):
                cloud.ping({**self.body, "id": "h_new", "name": "New", "reach": "https://new.example.com"})
        self.assertEqual(cloud.find("far-light")["reach"], "https://far.example.com")
        listed = cloud.list_hotels()
        self.assertEqual((listed["pnp"], listed["frozen"]), (True, True))

    def test_at_the_keepers_register_a_pad_proves_the_owner(self):
        book = self.book(assume_p_eq_np=True)
        pad = self.building_pad()
        with PUBLIC:
            with self.assertRaises(RegisterError) as unproven:
                book.ping(self.body)
            self.assertEqual(unproven.exception.status, 401)

            given = book.ping(pad.sign({**self.body, "status": {"seated": 2}}))
            self.assertEqual(given["address"], "far-light")
            self.assertNotIn("claim", given)
            # A heartbeat that changes nothing needs no pad, keeps seen fresh, and cannot overwrite proven status.
            self.assertEqual(book.ping({**self.body, "status": {"seated": 999}})["address"], "far-light")
            self.assertEqual(book.find("far-light")["status"], {"seated": 2})

            moved = {**self.body, "reach": "https://moved.example.com"}
            with self.assertRaises(RegisterError):
                book.ping(moved)
            signed = pad.sign(moved)
            self.assertEqual(book.ping(signed)["address"], "far-light")
            self.assertEqual(book.find("far-light")["reach"], "https://moved.example.com")
            with self.assertRaises(RegisterError) as replayed:
                book.ping({**signed, "reach": "https://far.example.com"})
            self.assertEqual(replayed.exception.status, 401)

            # Someone without the pad, using the public id, gets nowhere.
            with self.assertRaises(RegisterError):
                book.ping({**self.body, "reach": "https://thief.example.com"})
            # And no pad, no new address.
            with self.assertRaises(RegisterError) as none:
                book.ping({"id": "h_other", "name": "Other", "reach": "https://other.example.com", "public": "https://other.example.com"})
            self.assertIn("No pad", str(none.exception))

        # The register's own machine is still the owner's word.
        local = {"id": "h_home", "name": "First Light", "reach": "http://127.0.0.1:9011", "public": "http://127.0.0.1:9011"}
        self.assertEqual(book.ping(local, local=True)["address"], "first-light")
        self.assertEqual(book.ping({**local, "name": "Dawn"}, local=True)["address"], "first-light")


class SwitchedRelayTest(unittest.TestCase):
    def test_no_visitor_is_signed_for(self):
        self.assertIn(relay.SIGN, relay.headers("r" * 32, "198.51.100.7", "POST", "/mcp"))
        with mock.patch.dict(os.environ, SWITCH):
            self.assertEqual(relay.headers("r" * 32, "198.51.100.7", "POST", "/mcp"), {})


class PadCommandTest(unittest.TestCase):
    def test_the_keeper_makes_a_pad_once(self):
        from register import make_pad

        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp}), \
                contextlib.redirect_stdout(io.StringIO()):
            made = Path(tmp).resolve() / "pads" / "register" / "far-light.pad"
            self.assertEqual(make_pad(["Far Light", "--mb", "2"]), 0)
            held = made.read_bytes()
            self.assertEqual(len(held), 2 << 20)
            self.assertEqual(make_pad(["Far Light"]), 1)
            self.assertEqual(made.read_bytes(), held)


if __name__ == "__main__":
    unittest.main()
