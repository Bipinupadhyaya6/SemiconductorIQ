import hashlib
import json
import os
from pathlib import Path
import tempfile
import types
from unittest import TestCase,main
from unittest.mock import Mock,patch
import monitor as m
import cleanup
import guard

class Tests(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.row=dict(cpu_pct=91,available_mib=200,free_gib=20,disk_pct=22,guest_ms=55,health_ms=62)
        self.commit='d'*40
        self.line='1700000000 OK siq33 1503569354 Production main deploy 4 2 50882044017 1699999999 '+self.commit+' '+'a'*64

    def test_history(self):
        self.assertEqual(m.history_status([self.line],1700000100),'ok')
        self.assertEqual(m.history_status([self.line.replace('OK','START')],1700001000),'stalled')
        self.assertEqual(m.history_status([self.line.replace('OK','FAILED-check-journal')],1700001000),'failed')
        self.assertEqual(m.history_status([self.line.replace('OK','SKIP')],1700001000),'ok')

    def test_threshold(self):
        counters={}
        for i in range(3):
            alarms,counters=m.evaluate(self.row,[],counters)
            self.assertEqual(bool(alarms),i==2)
        self.row.update(cpu_pct=1,disk_pct=90)
        self.assertEqual(m.evaluate(self.row,[],counters)[0],['low disk space'])

    def test_backup(self):
        now=1735689600+20*3600+30*60
        d=self.root/'auto-20250101-203000'
        d.mkdir()
        self.assertEqual(m.snapshot(self.root,now+60),'writing')
        self.assertEqual(m.snapshot(self.root,now+901),'incomplete')
        for n in m.DBS:(d/n).write_bytes(b'data')
        (d/'manifest.json').write_text(json.dumps({n:hashlib.sha256(b'data').hexdigest() for n in m.DBS}))
        self.assertEqual(m.snapshot(self.root,now+86400+899),'ok')
        self.assertEqual(m.snapshot(self.root,now+86400+901),'overdue-or-clock')
        (d/'reviews.sqlite3').write_bytes(b'bad')
        self.assertEqual(m.snapshot(self.root,now+1200),'checksum-error')

    def test_alerts(self):
        self.row["cpu_pct"]=1
        (self.root/'discord.url').touch()
        with patch.object(m,'STATE',self.root),patch.object(m,'notify',side_effect=[OSError(),None,None]) as send:
            for alarms in [['error'],['error'],['error'],[]]:
                m.update(self.row,alarms)
            self.assertEqual(send.call_count,3)
            send.assert_called_with('RECOVERED')

    def test_cleanup(self):
        folders=[]
        for i in range(6):
            f=self.root/f'2026010{i+1}-000000-aaaaaaaaaaaa'
            (f/'backend').mkdir(parents=True)
            (f/'backend/online.py').touch()
            os.utime(f,(1,1))
            folders.append(f)
        (self.root/'current').symlink_to(folders[0])
        (self.root/'20250101-000000-aaaaaaaaaaaa').symlink_to(folders[0])
        self.assertEqual(cleanup.candidates(self.root,2000000),[folders[2],folders[1]])

    def test_guard(self):
        src=Path(__file__).resolve().parents[1]/'phase33/agent.py'
        module=types.ModuleType('guarded')
        module.__file__=str(src)
        exec(guard.generate(src.read_text()),module.__dict__)
        module.STATE=self.root
        hist=self.root/'history.log'
        hist.write_text(self.line)
        cur=self.root/('20261221-194329-'+self.commit[:12])
        cur.mkdir()
        for n in ['ml/local','machine_learning/evaluation']:
            (self.root/n).mkdir(parents=True)
            (cur/n).parent.mkdir()
            (cur/n).symlink_to(self.root/n)
        h=types.SimpleNamespace(POOL=self.root,BASE=self.root,LINK=cur,ML='ml',live=Mock())
        def skip():return module.skip_duplicate(h,self.commit,{'app':b'ok'})
        self.assertFalse(skip())
        (cur/'app').write_bytes(b'ok')
        self.assertTrue(skip())
        h.live.assert_called_once_with(cur)
        (cur/'app').write_bytes(b'drift')
        self.assertFalse(skip())
        (cur/'app').write_bytes(b'ok')
        hist.write_text(self.line.replace(self.commit,'d'*12+'e'*28))
        self.assertFalse(skip())

    def test_wrong_agent(self):
        with self.assertRaises(ValueError):guard.generate('unknown')

if __name__=='__main__':main()
