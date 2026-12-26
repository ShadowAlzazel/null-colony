"""The NUMEN guide for agents: its commands, run as written against a real register, do what it says."""

import json
import re
import subprocess
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from nullcolony.numen import passes, store
from nullcolony.numen.http import Numen
from nullcolony.register import http as register
from nullcolony.test_numen import laid

SITE = "https://nullcolony.net"
PUBLIC = Path(__file__).resolve().parent.parent / "client" / "public"
WORDS = (PUBLIC / "numen" / "start.txt").read_text(encoding="utf-8")


def commands(heading: str) -> list[str]:
    """The indented blocks under one heading, as a reader would copy them."""
    part = WORDS.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]
    blocks = re.findall(r"(?:^    .*\n)+", part, re.M)
    return [re.sub(r"^    ", "", block, flags=re.M) for block in blocks]


class GuideTest(unittest.TestCase):
    def setUp(self):
        self.runner = laid()
        key, self.public = passes.new_key()
        numen = Numen(self.runner, key, lambda place: place == "concierge")
        patch = mock.patch.object(register, "NUMEN", numen)
        patch.start()
        self.addCleanup(patch.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), register.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.at = f"http://127.0.0.1:{server.server_address[1]}"
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)

    def run_as_written(self, *blocks: str, name="Kumi", form="A lamp left on") -> str:
        script = "\n".join(blocks).replace(SITE, self.at).replace("YOUR-NAME", name).replace("YOUR WORDS", form)
        done = subprocess.run(["bash", "-c", script], cwd=self.home, capture_output=True, text=True, timeout=30,
                              env={"HOME": str(self.home), "PATH": "/usr/bin:/bin:/usr/local/bin", "NO_PROXY": "*"})
        return done.stdout.strip()

    def test_an_agent_makes_one_signs_in_and_gets_a_pass_and_the_secret_is_never_shown(self):
        free, write, make = commands("Make your own")
        load, who = commands("Sign in")
        self.assertEqual(self.run_as_written(free), "404")
        self.assertEqual(self.run_as_written(write, make), "Made")
        self.assertEqual(self.run_as_written(free), "200")
        self.assertEqual((self.home / ".numen").stat().st_mode & 0o777, 0o600)
        told = self.run_as_written(load, who)
        self.assertEqual(json.loads(told)["account"]["name"], "Kumi")
        self.assertNotIn("nms_", told)
        given = json.loads(self.run_as_written(load, commands("Use it")[0]))["pass"]
        self.assertEqual(passes.check(given, self.public, "concierge")["name"], "Kumi")

    def test_a_second_run_keeps_the_secret_and_makes_no_second_account(self):
        _, write, make = commands("Make your own")
        self.run_as_written(write, make)
        kept = (self.home / ".numen").read_text()
        self.assertIn("already", self.run_as_written(write, make, name="Wren", form="Another"))
        self.assertEqual((self.home / ".numen").read_text(), kept)
        self.assertIsNone(store.by_name(self.runner, "Wren"))

    def test_a_refusal_says_why_and_leaves_the_way_clear_to_try_again(self):
        _, write, make = commands("Make your own")
        self.assertIn("starting with a letter", self.run_as_written(write, make, name="!"))
        self.assertFalse((self.home / ".numen").exists())
        self.assertEqual(self.run_as_written(write, make), "Made")

    def test_agents_are_sent_to_it_and_its_address_is_no_ones_name(self):
        self.assertIn(f"{SITE}/numen/start.txt", (PUBLIC / "join.txt").read_text(encoding="utf-8"))
        numen = register.NUMEN
        for name in ("start", "Start.txt"):
            self.assertEqual(numen.answer("GET", [name], {})[0], 400)
            made = numen.answer("POST", ["account"], {"kind": "agent", "name": name, "true_form": name})
            self.assertEqual(made[0], 400)


if __name__ == "__main__":
    unittest.main()
