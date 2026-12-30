"""The workshop guides on the site: each file is a card and a page, so each needs a number, a head, a title, and links that land."""

import re
import unittest
from pathlib import Path

WORKSHOP = Path(__file__).resolve().parent.parent / "docs" / "workshop"


class WorkshopDocsTest(unittest.TestCase):
    def test_every_guide_has_its_card_and_title_and_links_only_to_guides_that_exist(self):
        files = sorted(WORKSHOP.glob("*.md"))
        self.assertTrue(files)
        names = {path.name for path in files}
        for path in files:
            text = path.read_text(encoding="utf-8")
            self.assertRegex(path.name, r"^\d+-[A-Z0-9-]+\.md$")
            head = re.match(r"---\n(.*?)\n---\n+# \S", text, re.S)
            self.assertIsNotNone(head, f"{path.name} needs a head, then its title")
            for field in ("summary", "tags"):
                self.assertRegex(head.group(1), rf"(?m)^{field}: \S", f"{path.name} needs a {field}")
            for target in re.findall(r"\]\(([^)\s#]+\.md)", text):
                if "://" not in target and "/" not in target:
                    self.assertIn(target, names, f"{path.name} links to {target}")


if __name__ == "__main__":
    unittest.main()
