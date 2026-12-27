import tempfile
import unittest
from pathlib import Path
import numpy as np
from private_weights import PrivateStore, BYTES

class TestPrivate(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite3'
        self.store=PrivateStore(self.path)
        self.frame=np.random.default_rng(8).standard_normal((1,8,3584)).astype('f')
        self.prob=np.ones(5,'f')/5
    def test_causal(self):
        for i,d in enumerate((0,15,25,30)):
            t=self.store.begin('a','r',d,i)
            t.feedback(self.frame)
            seen=[]
            t.finish(self.prob,lambda point:seen.append(point) or 4)
            self.assertEqual(seen,[26] if i==3 else [])
            self.assertEqual(len(t.w.dump()),BYTES)
        self.assertTrue(t.w.logits(t.x)[4]>0)
        self.assertEqual(t.w.version,3)
        before=t.w.dump()
        reload=PrivateStore(self.path)
        b=reload.begin('b','r',1,1)
        self.assertFalse(b.feedback(self.frame).any())
        self.assertFalse(b.w.readout.any())
        t=reload.begin('a','new',1,1)
        self.assertEqual(before,t.w.dump())
        self.assertTrue(t.feedback(self.frame).any())
        self.assertIsNone(t.previous)
        self.assertEqual(self.path.stat().st_mode&0o777,0o600)
    def test_no_replay(self):
        for i in range(2):
            t=self.store.begin('a','r',20*i,i)
            t.feedback(self.frame)
            t.finish(self.prob,lambda _:3)
        old=t.w.dump()
        for d,clock in [(20,1),(10,.1),(20,3)]:
            t=self.store.begin('a','r',d,clock)
            t.feedback(self.frame)
            t.finish(self.prob,lambda _:4)
            self.assertEqual(old,t.w.dump())
    def test_bounds(self):
        for i in range(120):
            t=self.store.begin('a','r',i*10,i)
            t.feedback(self.frame)
            t.finish(self.prob,lambda _:3)
        self.assertLessEqual(np.linalg.norm(t.w.transition),6.001)
        self.assertLessEqual(np.linalg.norm(t.w.readout),8.001)
        self.assertLessEqual(np.linalg.norm(t.w.logits(t.x)),1.501)
        self.assertEqual(len(t.w.dump()),BYTES)
if __name__=='__main__':unittest.main()
