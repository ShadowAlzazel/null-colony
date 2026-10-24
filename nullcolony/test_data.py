"""Kept files: where they live, and that the hotel never loses its identity to a half-written file."""

import json
import os
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from nullcolony import data
from nullcolony.hotel import presence


class DataTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"NULLCOLONY_DATA": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        presence._record = None
        self.addCleanup(setattr, presence, "_record", None)

    def test_the_hotel_keeps_one_identity_under_load(self):
        first = presence.identity()
        seen = set()
        stop = threading.Event()

        def hammer():
            while not stop.is_set():
                seen.add(presence.identity()["id"])
                presence.rename(first["name"])

        threads = [threading.Thread(target=hammer) for _ in range(4)]
        for thread in threads:
            thread.start()
        stop.wait(1)
        stop.set()
        for thread in threads:
            thread.join()
        self.assertEqual(seen, {first["id"]})
        on_disk = json.loads((Path(self.tmp.name) / "hotel.json").read_text())
        self.assertEqual((on_disk["id"], on_disk["keeper"]), (first["id"], first["keeper"]))

    def test_an_unreadable_identity_is_not_replaced(self):
        (Path(self.tmp.name) / "hotel.json").write_text("{not json")
        with self.assertRaises(RuntimeError):
            presence.identity()
        self.assertEqual((Path(self.tmp.name) / "hotel.json").read_text(), "{not json")

    def test_a_new_folder_takes_the_old_files(self):
        with TemporaryDirectory() as old:
            with mock.patch.object(data, "PACKAGE", Path(old)):
                (Path(old) / "state.json").write_text('{"floors": []}')
                moved = data.path("state.json")
                self.assertEqual(moved, Path(self.tmp.name).resolve() / "state.json")
                self.assertEqual(moved.read_text(), '{"floors": []}')
                self.assertTrue((Path(old) / "state.json").exists())
                # Once. A file removed from the new folder is not brought back.
                moved.unlink()
                self.assertFalse(data.path("state.json").exists())


if __name__ == "__main__":
    unittest.main()
