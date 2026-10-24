"""Process rules, without the socket."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from nullcolony.mcp import handle
from nullcolony.store import Store


class ColonyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "state.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_unique_endpoint_and_doors(self):
        first = self.store.found("First Light", "A room for arrivals")
        second = self.store.found("First Light", "Another room")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first.public()["endpoint"], second.public()["endpoint"])
        self.store.set_door(first.id, "note", False)
        listed, _session = handle(self.store, first.id, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, None)
        names = [tool["name"] for tool in listed["result"]["tools"]]
        self.assertNotIn("board", names)
        self.assertIn("who", names)
        self.assertIn("room", names)
        denied, _session = handle(
            self.store,
            first.id,
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "colony.note", "arguments": {"body": "hello"}},
            },
            None,
        )
        self.assertIn("error", denied)

    def test_initialize_takes_a_seat_and_can_handoff(self):
        colony = self.store.found("Alo's door", "She connects. We do not start her.")
        response, session = handle(
            self.store,
            colony.id,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"clientInfo": {"name": "Alo"}},
            },
            None,
        )
        self.assertIsNotNone(session)
        self.assertEqual(response["result"]["serverInfo"]["name"], "NullColony")
        self.assertEqual(self.store.get(colony.id).seats[0].name, "Alo")
        self.assertEqual(self.store.get(colony.id).seats[0].via, "endpoint")
        called, _session = handle(
            self.store,
            colony.id,
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "colony.handoff",
                    "arguments": {"title": "Night watch", "body": "The floor is yours."},
                },
            },
            session,
        )
        self.assertEqual(called["result"]["structuredContent"]["handoff"]["by"], "Alo")
        who, _session = handle(
            self.store,
            colony.id,
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "colony.who"}},
            session,
        )
        self.assertEqual(who["result"]["structuredContent"]["seats"][0]["name"], "Alo")

    def test_reload_keeps_the_board(self):
        colony = self.store.found("Kept", "Still here")
        self.store.leave_note(colony.id, "Left on the board", "keeper", guest=False)
        again = Store(self.store.path)
        self.assertEqual(again.get(colony.id).notes[0].body, "Left on the board")

    def test_a_bot_can_read_the_room_and_speak(self):
        colony = self.store.found("Front", "Talk here")
        self.store.set_door(colony.id, "chat", False)
        listed, _session = handle(self.store, colony.id, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, None)
        names = [tool["name"] for tool in listed["result"]["tools"]]
        self.assertNotIn("chat", names)
        room, _session = handle(
            self.store,
            colony.id,
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "room"}},
            None,
        )
        text = room["result"]["content"][0]["text"]
        self.assertIn("Chat: shut", text)
        self.assertIn("Board: open", text)
        self.store.set_door(colony.id, "chat", True)
        _init, session = handle(
            self.store,
            colony.id,
            {"jsonrpc": "2.0", "id": 3, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "Alo"}}},
            None,
        )
        sent, _session = handle(
            self.store,
            colony.id,
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "chat", "arguments": {"body": "Evening."}}},
            session,
        )
        self.assertIn("Sent.", sent["result"]["content"][0]["text"])
        self.assertEqual(self.store.get(colony.id).chat[0].by, "Alo")


if __name__ == "__main__":
    unittest.main()
