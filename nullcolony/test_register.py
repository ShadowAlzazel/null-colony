"""The register remembers hotels that ping, and reads their lobbies live."""

import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from nullcolony.register.http import Book, RegisterError, mcp_target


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
            now=100,
        )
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
            }
        )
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
            }
        )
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
            given = book.ping(first)
            self.assertEqual(given["address"], "first-light")
            self.assertEqual(given["mcp"], "https://nullcolony.net/h/first-light/mcp")

            # Another hotel with the same name gets its own address.
            other = book.ping({**first, "id": "h_two", "reach": "http://10.0.0.9:9011"})
            self.assertEqual(other["address"], "first-light-2")

            # A rename keeps the address. So does a register restart.
            book.ping({**first, "name": "Dawn"})
            again = Book(fetch=lambda _reach: {"floors": []}, path=kept)
            self.assertEqual(again.ping({**first, "name": "Dawn"})["address"], "first-light")

            # A hotel that lost its id, answering from the same place, keeps its address.
            reborn = again.ping({**first, "id": "h_new"})
            self.assertEqual(reborn["address"], "first-light")
            self.assertEqual(again.find("first-light")["id"], "h_new")
            self.assertEqual(again.read("first-light")["hotel"]["id"], "h_new")
            self.assertIsNone(again.find("h_one"))

    def test_missing_hotel(self):
        book = Book()
        with self.assertRaises(RegisterError) as caught:
            book.read("h_missing")
        self.assertEqual(caught.exception.status, 404)


if __name__ == "__main__":
    unittest.main()
