"""The branch rules: main is the root; prod and colony are released from it, and nothing leaves them."""

import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("branches", Path(__file__).resolve().parents[1] / "scripts" / "branches.py")
branches = importlib.util.module_from_spec(spec)
spec.loader.exec_module(branches)


class RulesTest(unittest.TestCase):
    def test_the_flow(self):
        allowed = [("main", "dev"), ("dev", "a-fix"), ("main", "a-fix"), ("prod", "main"), ("colony", "main")]
        refused = [("prod", "dev"), ("colony", "dev"), ("prod", "a-fix"), ("main", "prod"), ("dev", "colony"),
                   ("colony", "prod"), ("main", "main")]
        for base, source in allowed:
            self.assertTrue(branches.check(base, source)[0], (source, base))
        for base, source in refused:
            self.assertFalse(branches.check(base, source)[0], (source, base))

    def test_a_refusal_says_what_to_do(self):
        self.assertIn("Merge dev into main, then release main to prod", branches.check("prod", "dev")[1])
        self.assertIn("only ever receives main", branches.check("main", "prod")[1])


if __name__ == "__main__":
    unittest.main()
