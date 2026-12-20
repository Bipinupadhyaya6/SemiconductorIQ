"""Run with python infrastructure/phase16/test_packaging.py inside the Phase 15 repo."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run


class PackagingTests(unittest.TestCase):
    def test_each_context(self):
        meta = {"software": {"numpy":"2.3.5","pandas":"2.2.3","sklearn":"1.8.0","joblib":"1.5.3"}}
        for offline in (True, False):
            with self.subTest(offline=offline), TemporaryDirectory() as root:
                path = Path(root)
                with patch.object(run.metadata, "version", return_value="1.0.0"):
                    run.stage(path, meta, offline)
                files = [f for f in path.rglob("*") if f.is_file()]
                self.assertFalse(any(f.suffix in {".joblib", ".csv", ".data", ".json", ".env"} for f in files))
                self.assertTrue((path / "source" / run.UI / "processor.webp").is_file())
                self.assertEqual((path / "source/reports.py").exists(), offline)
                self.assertEqual((path / "source/backend/quality_console.py").exists(), not offline)
                index = (path / "source" / run.UI / "index.html").read_text(encoding="utf-8")
                self.assertEqual("Inference disabled" in index, offline)
                req = (path / "requirements.txt").read_text(encoding="utf-8")
                self.assertEqual("scikit-learn==1.8.0" in req, not offline)

    def test_bad_source_fails(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(RuntimeError):
                run.copy(Path(temp) / "missing", Path(temp) / "output")


if __name__ == "__main__":
    unittest.main()
