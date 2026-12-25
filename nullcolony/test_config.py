"""colony.toml: settings in one file, the environment still winning."""

import builtins
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from nullcolony import config

SAMPLE = '''
# The colony's settings.
[colony]
only = ["hotel", "exchange"]   # read by null-campus
data = "kept"

[register]
url = "https://nullcolony.net"
port = 9020

[hotel]
public_url = "https://home.example.net/b/hotel"
listed = false
'''


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "colony.toml"
        self.file.write_text(SAMPLE, encoding="utf-8")

    def test_settings_become_environment_variables(self):
        found = config.settings(self.file)
        self.assertEqual(found["REGISTER_URL"], "https://nullcolony.net")
        self.assertEqual(found["REGISTER_PORT"], "9020")
        # A building's settings are null-campus's to read.
        self.assertFalse([name for name in found if name.startswith("HOTEL")])
        # A relative data folder is beside the file.
        self.assertEqual(found["NULLCOLONY_DATA"], str((Path(self.tmp.name) / "kept").resolve()))

    def test_the_environment_wins(self):
        with mock.patch.dict(os.environ, {"REGISTER_URL": "none"}, clear=False):
            for name in ("REGISTER_PORT", "NULLCOLONY_DATA"):
                os.environ.pop(name, None)
            taken = config.apply(self.file)
            self.assertEqual(os.environ["REGISTER_URL"], "none")
            self.assertNotIn("REGISTER_URL", taken)
            self.assertEqual(os.environ["REGISTER_PORT"], "9020")

    def test_python_3_10_reads_it_too(self):
        real = builtins.__import__

        def without_tomllib(name, *args, **kwargs):
            if name == "tomllib":
                raise ImportError(name)
            return real(name, *args, **kwargs)

        with_tomllib = config._parse(SAMPLE)
        with mock.patch.object(builtins, "__import__", without_tomllib):
            parsed = config._parse(SAMPLE)
        self.assertEqual(parsed, with_tomllib)
        self.assertEqual(parsed, {"colony": {"only": ["hotel", "exchange"], "data": "kept"},
                                  "register": {"url": "https://nullcolony.net", "port": 9020},
                                  "hotel": {"public_url": "https://home.example.net/b/hotel", "listed": False}})

    def test_a_mistake_is_named(self):
        self.file.write_text("[register]\npubilc = \"https://x\"\n", encoding="utf-8")
        with self.assertRaises(config.ConfigError) as caught:
            config.settings(self.file)
        self.assertIn("pubilc", str(caught.exception))
        self.file.write_text("[hotels]\n", encoding="utf-8")
        with self.assertRaises(config.ConfigError):
            config.settings(self.file)

    def test_no_file_changes_nothing(self):
        self.assertEqual(config.settings(Path(self.tmp.name) / "missing.toml"), {})


if __name__ == "__main__":
    unittest.main()
