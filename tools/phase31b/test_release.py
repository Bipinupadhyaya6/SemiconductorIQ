import os, tempfile, unittest, zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch, call
import release as r

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.archive=self.base/'release.zip'
        r.build(Path(__file__).resolve().parents[2],self.archive,'a'*40)
        self.sha=r.digest(self.archive.read_bytes())

    def test_excludes_private_paths(self):
        _,files=r.read(self.archive,self.sha)
        for name in files:
            self.assertNotIn('/local/',name)
            self.assertNotIn('/evaluation/',name)
            self.assertNotIn(Path(name).suffix,{'.pem','.key','.gpg','.env','.sqlite3','.joblib','.json','.data','.csv'})
        self.assertIn('backend/online.py',files)
        self.assertIn('frontend/quality-console/src/main.js',files)

    def test_reject_modified_digest(self):
        with self.assertRaisesRegex(RuntimeError,'SHA-256'):
            r.read(self.archive,'f'*64)

    def test_bad_archive(self):
        with zipfile.ZipFile(self.archive,'a') as z:
            z.writestr('../private.env','dummy')
        with self.assertRaisesRegex(RuntimeError,'Unexpected archive'):
            r.read(self.archive,r.digest(self.archive.read_bytes()))

    def test_compare(self):
        (self.base/'a.py').write_bytes(b'v=1\r\n')
        self.assertEqual(r.compare(self.base,{'a.py':b'v=1\n','b.py':b'new'}),['b.py'])

    def test_failed_health_rolls_back(self):
        # Exercise the real switch logic without requiring Windows symlink privileges.
        old, new = self.base / "old", self.base / "new"
        with (patch.object(r, "point") as point,
              patch.object(r, "restart") as restart,
              patch.object(r, "live", side_effect=[RuntimeError("failed"), None]) as live,
              redirect_stdout(StringIO())):
            with self.assertRaisesRegex(RuntimeError, "failed"):
                r.switch(old, new)
            self.assertEqual(point.call_args_list, [call(new), call(old)])
            self.assertEqual(restart.call_count, 2)
            self.assertEqual(live.call_args_list, [call(new), call(old)])

    @unittest.skipUnless(os.name == "posix", "Real symlink rollback runs on Linux CI")
    def test_real_link_rollback(self):
        old, new = self.base / "old", self.base / "new"
        old.mkdir()
        new.mkdir()
        def check_live(target):
            self.assertTrue(r.LINK.is_symlink())
            self.assertEqual(r.LINK.resolve(), target.resolve())
            if target == new:
                raise RuntimeError("failed")
        with (patch.object(r, "POOL", self.base),
              patch.object(r, "LINK", self.base / "current"),
              patch.object(r, "restart") as restart,
              patch.object(r, "live", side_effect=check_live) as live,
              redirect_stdout(StringIO())):
            r.point(old)
            with self.assertRaisesRegex(RuntimeError, "failed"):
                r.switch(old, new)
            self.assertEqual(r.LINK.resolve(), old.resolve())
            self.assertEqual(restart.call_count, 2)
            self.assertEqual(live.call_args_list, [call(new), call(old)])

if __name__ == "__main__":
    unittest.main()
