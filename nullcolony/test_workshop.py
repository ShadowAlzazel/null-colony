"""The workshop docs on the site: each file is a page, so each needs a number and a title, and their links must land."""

import re
import unittest
from pathlib import Path

WORKSHOP = Path(__file__).resolve().parent.parent / "docs" / "workshop"


class WorkshopDocsTest(unittest.TestCase):
    def test_every_doc_is_numbered_titled_and_links_only_to_docs_that_exist(self):
        files = sorted(WORKSHOP.glob("*.md"))
        self.assertTrue(files)
        names = {path.name for path in files}
        for path in files:
            text = path.read_text(encoding="utf-8")
            self.assertRegex(path.name, r"^\d+-[A-Z0-9-]+\.md$")
            self.assertRegex(text, r"^# \S", path.name)
            for target in re.findall(r"\]\(([^)\s#]+\.md)", text):
                if "://" not in target and "/" not in target:
                    self.assertIn(target, names, f"{path.name} links to {target}")


if __name__ == "__main__":
    unittest.main()
