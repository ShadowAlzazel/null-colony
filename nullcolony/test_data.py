"""Kept files: where they live."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from nullcolony import data


class DataTest(unittest.TestCase):
    def test_kept_files_live_in_the_chosen_folder(self):
        with TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"NULLCOLONY_DATA": tmp}):
            self.assertEqual(data.path("register.db"), Path(tmp).resolve() / "register.db")
        with mock.patch.dict(os.environ):
            os.environ.pop("NULLCOLONY_DATA", None)
            self.assertEqual(data.folder(), data.PACKAGE)


if __name__ == "__main__":
    unittest.main()
