"""The watch: a place must fail every look to count, and one issue follows what is wrong."""

import importlib.util
import json
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location("watch", ROOT / "scripts" / "watch.py")
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)

NOW = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
OFFICE = watch.PLACES["The Office"]


class LookTest(unittest.TestCase):
    def trouble(self, answers):
        """What it finds when each address gives its answers in turn, the last one for good."""
        asked = []

        def ask(url):
            asked.append(url)
            left = answers.get(url, [b"{}"])
            answer = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(answer, Exception):
                raise answer
            return answer

        with mock.patch.object(watch, "ask", ask):
            return watch.trouble(sleep=lambda _seconds: None), asked

    def test_all_well_is_one_look(self):
        found, asked = self.trouble({watch.WEBSITE: [b"<html>"], OFFICE: [b'{"open": false}']})
        self.assertEqual((found, len(asked)), ({}, len(watch.PLACES) + 1))

    def test_a_slip_is_not_down_and_only_the_failing_are_asked_again(self):
        found, asked = self.trouble({OFFICE: [OSError("slow"), b"{}"]})
        self.assertEqual((found, asked.count(OFFICE), asked.count(watch.WEBSITE)), ({}, 2, 1))

    def test_what_fails_every_look_is_down_and_how(self):
        shut = urllib.error.HTTPError(OFFICE, 502, "Bad gateway", {}, None)
        self.addCleanup(shut.close)
        found, asked = self.trouble({OFFICE: [shut], watch.PLACES["First Light"]: [b"<html>@everyone</html>"]})
        self.assertEqual(found, {"First Light": "answers something other than JSON", "The Office": "answers 502"})
        self.assertEqual(asked.count(OFFICE), watch.LOOKS)
        self.assertNotIn("@everyone", watch.body(found))

    def test_an_old_backup_is_trouble_and_none_set_up_is_not(self):
        old = datetime.now(timezone.utc) - timedelta(days=3)
        found, _ = self.trouble({watch.PLACES[watch.BACKED_UP]: [json.dumps({"backed_up": old.isoformat()}).encode()]})
        self.assertEqual(list(found), ["Backups"])
        fresh = {"backed_up": (NOW - timedelta(hours=30)).isoformat()}
        for summary in (fresh, {}, {"backed_up": "@everyone"}, {"backed_up": 7}, {"backed_up": "2026-01-01T00:00:00"}):
            self.assertEqual(watch.backup_trouble(summary, NOW), "", summary)


class IssueTest(unittest.TestCase):
    def test_one_issue_follows_what_is_wrong(self):
        down = {"The Office": "answers 502"}
        opened = watch.steps(down, None)
        self.assertEqual([step[0] for step in opened], ["create"])
        issue = {"number": 9, "title": opened[0][2]}
        self.assertEqual(watch.steps(down, issue), [])
        self.assertEqual([step[:2] for step in watch.steps({**down, "NUMEN": "does not answer"}, issue)], [["edit", "9"], ["comment", "9"]])
        self.assertEqual([step[:2] for step in watch.steps({}, issue)], [["close", "9"]])
        self.assertEqual(watch.steps({}, None), [])


if __name__ == "__main__":
    unittest.main()
