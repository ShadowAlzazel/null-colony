"""The branch rules: main is the root; prod is released from it; the building branches are frozen."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location("branches", ROOT / "scripts" / "branches.py")
branches = importlib.util.module_from_spec(spec)
spec.loader.exec_module(branches)


class RulesTest(unittest.TestCase):
    def test_the_flow(self):
        allowed = [("main", "dev"), ("dev", "a-fix"), ("main", "a-fix"), ("prod", "main")]
        refused = [("prod", "dev"), ("prod", "a-fix"), ("main", "prod"), ("dev", "prod"), ("main", "main")]
        for base, source in allowed:
            self.assertTrue(branches.check(base, source)[0], (source, base))
        for base, source in refused:
            self.assertFalse(branches.check(base, source)[0], (source, base))

    def test_a_frozen_branch_takes_nothing_and_gives_nothing(self):
        for frozen in ("colony", "fang-and-fox"):
            for other in ("main", "dev", "prod", "a-fix", "colony", "fang-and-fox"):
                for base, source in ((frozen, other), (other, frozen)):
                    ok, said = branches.check(base, source)
                    self.assertFalse(ok, (source, base))
                    self.assertIn("null-campus", said)

    def test_a_release_can_only_go_to_prod(self):
        release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"TARGET: (.+)", release), ["prod"])
        self.assertNotIn("inputs", release)
        self.assertEqual(branches.FLOWS, (("dev", "main"), ("main", "prod")))

    def test_a_refusal_says_what_to_do(self):
        self.assertIn("Merge dev into main, then release main to prod", branches.check("prod", "dev")[1])
        self.assertIn("only ever receives main", branches.check("main", "prod")[1])


if __name__ == "__main__":
    unittest.main()
