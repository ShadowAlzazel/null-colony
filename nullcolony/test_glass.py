"""The glass library: what null-colony shares is what its MANIFEST says, so a copy elsewhere can tell it drifted."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

GLASS = Path(__file__).resolve().parent.parent / "glass"
spec = importlib.util.spec_from_file_location("glass_check", GLASS / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class GlassLibrary(unittest.TestCase):
    def test_the_manifest_is_current(self):
        self.assertEqual(check.drift(check.files(GLASS), check.recorded()), [],
                         "glass/ changed: run python glass/check.py --write")

    def test_a_changed_missing_or_extra_file_is_told(self):
        with tempfile.TemporaryDirectory() as copy:
            for name in check.recorded():
                (Path(copy) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(copy) / name).write_bytes((GLASS / name).read_bytes())
            self.assertEqual(check.drift(check.files(Path(copy)), check.recorded()), [])
            (Path(copy) / "faces.js").write_text("edited")
            (Path(copy) / "roman-glass.css").unlink()
            (Path(copy) / "mine.css").write_text("")
            self.assertEqual(sorted(check.drift(check.files(Path(copy)), check.recorded())),
                             ["changed: faces.js", "extra: mine.css", "missing: roman-glass.css"])


if __name__ == "__main__":
    unittest.main()
