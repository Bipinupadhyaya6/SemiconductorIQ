import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'phase31b'))
import release
import agent

class Tests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p = Path(d.name)
        self.key = self.p / 'key'
        self.pub = self.p / 'verify.pem'
        subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',self.key],check=True)
        subprocess.run(['openssl','pkey','-in',self.key,'-pubout','-out',self.pub],check=True)
        self.enterContext(patch.multiple(agent, STATE=self.p, KEY=self.pub, HOME=self.p))
        (self.p/'cursor').write_text('[0,0]')
        (self.p/'armed-at').write_text('0')
        (self.p/'release.py').write_text("import sys\nfrom pathlib import Path\nPath(__file__).with_name('called').write_text(sys.argv[1])")
        self.called = self.p/'called'
        self.commit = 'a'*40
        for path in release.FILES:
            file = self.p/path
            file.parent.mkdir(exist_ok=True,parents=True)
            file.write_bytes(b'')
        archive = self.p/'fixture.zip'
        release.build(self.p, archive, self.commit)
        self.data = archive.read_bytes()
        self.digest = hashlib.sha256(self.data).hexdigest()

    def sign(self, mode='plan', n=1, age=0):
        msg = f'siq33 1503569354 Production main {mode} {n} 1 42 {int(time.time())-age} {self.commit} {self.digest}'.encode()
        path = self.p/'msg'
        path.write_bytes(msg)
        return subprocess.check_output(['openssl','pkeyutl','-sign','-rawin','-inkey',self.key,'-in',path])+msg

    def consume(self, raw, armed=False):
        agent.process(raw, lambda name,limit:self.data, release, self.p, armed)

    def test_plan_deploy_replay(self):
        plan = self.sign()
        self.consume(plan)
        self.assertEqual(self.called.read_text(),'plan')
        deploy = self.sign('deploy',2)
        self.consume(deploy,True)
        self.assertEqual(self.called.read_text(),'deploy')
        self.called.unlink()
        self.consume(deploy,True)
        self.consume(plan,True)
        self.assertFalse(self.called.exists())

    def test_bad_signature(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.consume(self.sign()+b'x')
    def test_time(self):
        for age in [1900,-300]:
            with self.assertRaises(ValueError): self.consume(self.sign(age=age))
    def test_gate(self):
        for armed in [True,False]:
            with self.assertRaises(ValueError): self.consume(self.sign('deploy'),armed)
        self.consume(self.sign())
        (self.p/'armed-at').write_text(str(int(time.time())+60))
        with self.assertRaises(ValueError): self.consume(self.sign('deploy',2),True)
    def test_digest(self):
        self.data+=b'x'
        with self.assertRaises(RuntimeError): self.consume(self.sign())
    def test_commit(self):
        self.commit='b'*40
        with self.assertRaises(ValueError): self.consume(self.sign())
    def test_failure_claimed(self):
        (self.p/'release.py').write_text('raise SystemExit(1)')
        raw=self.sign()
        with self.assertRaises(subprocess.CalledProcessError): self.consume(raw)
        self.consume(raw)
        self.assertIn('FAILED', (self.p/'history.log').read_text())
        self.assertFalse((self.p/'plan-ok').exists())

    def test_health_rollback(self):
        old,new=self.p/'old',self.p/'new'
        old.mkdir()
        new.mkdir()
        link=self.p/'current'
        with patch.multiple(release,POOL=self.p,LINK=link),patch.object(release,'restart') as restart,patch.object(release,'live',side_effect=[RuntimeError('unhealthy'),None]):
            release.point(old)
            with self.assertRaises(RuntimeError): release.switch(old,new)
            self.assertEqual(link.resolve(),old)
            self.assertEqual(restart.call_count,2)

if __name__=='__main__':
    unittest.main()
