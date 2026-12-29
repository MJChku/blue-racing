"""Tables that are read from a file (kept.py) are those that are worked out, bit for bit, and no wrong or half file is ever believed."""
import json,subprocess,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import engine,garage,kept,masses,mechanic
from assembly import Assembly
from parts import holding
HERE=Path(__file__).resolve().parent
def same(x,y):x,y=np.asarray(x),np.asarray(y);return x.dtype==y.dtype and x.shape==y.shape and x.tobytes()==y.tobytes() and x.flags.c_contiguous and x.flags.aligned
SOME=dict(a=np.array([[.1,-0.,np.nan],[1e-320,np.inf,3.]]),n=np.arange(5),none=np.zeros((0,19)),text=b'\x00\xffwords')
# Every table is worked out in an empty folder; what is opened on the way has to be in the fingerprint.
OPENED="""
import sys;sys.path.insert(0,'.');import kept
from pathlib import Path
kept.FOLDER=Path(sys.argv[1]);seen=set()
sys.addaudithook(lambda e,a:seen.add(str(a[0])) if e=='open' and isinstance(a[0],(str,Path)) else None)
import garage,mechanic;garage.page();mechanic.ready()
here=kept.HERE;l=[Path(p).resolve() for p in seen];known={p.resolve() for p in kept.sources()}
print([str(p.relative_to(here)) for p in l if p.is_relative_to(here) and '.cache' not in p.parts and p.suffix not in ('.hpp','.cpp','.def','.h','.pyc') and p not in known and p.name!='game'])
print(sorted(p.name.split('-')[0] for p in kept.FOLDER.glob('*.table')))
"""
class Kept(unittest.TestCase):
    def setUp(self):t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.folder=Path(t.name)/'tables';p=patch.object(kept,'FOLDER',self.folder);p.start();self.addCleanup(p.stop)
    def test_the_file_is_what_is_worked_out(self):
        self.assertEqual(garage.page(),garage.written())
        a,b=mechanic.drawings(),mechanic.drawn_up();self.assertEqual(list(a),list(b))
        for i in b:self.assertTrue(all(map(same,a[i],b[i])),i)
        self.assertGreater(len(masses.spreads()),1000)
        for k,v in masses.spreads().items():self.assertEqual(v,masses.weighed(*k),k)
        glb=(HERE/'race/assets/car.glb').read_bytes();shown={x.get('extras',{}).get('part') for x in json.loads(glb[20:20+int.from_bytes(glb[12:16],'little')])['nodes'] if 'mesh' in x}
        self.assertTrue(same(holding.SHAPES,holding.hulls([i for i in holding.PARTS if i in shown])));self.assertTrue(same(mechanic.standard(),engine.pack(Assembly().spec())))
    def test_a_wrong_file_is_worked_out_anew(self):
        made=[]
        def make():made.append(1);return SOME
        def ask():out=kept.table('some',make);self.assertEqual(list(out),list(SOME));self.assertTrue(all(out[k]==v if type(v) is bytes else same(out[k],v) for k,v in SOME.items()));return len(made)
        self.assertEqual((ask(),ask()),(1,1));f,=self.folder.iterdir();good=f.read_bytes();n=1
        for bad in (b'',good[:30],good[:-1],good+b'x',good[:-70]+bytes([good[-70]^1])+good[-69:],good[:len(kept.MAGIC)]+b'?'+good[len(kept.MAGIC)+1:],good.replace(b'tables 1',b'tables 0'),good[:200]+b'\xff'*8+good[208:]):
            f.write_bytes(bad);n+=1;self.assertEqual((ask(),ask()),(n,n));self.assertEqual(f.read_bytes(),good)
        with patch.object(kept,'fingerprint',lambda:b'another version.'):self.assertEqual((ask(),ask()),(n+1,n+1))
        self.assertEqual(ask(),n+1);self.assertRaises(ValueError,kept.table('some',make)['a'].__setitem__,0,1.)
    def test_any_numpy(self):
        self.assertGreater(len(kept.instructions()),2)
        with patch.object(kept.importlib,'import_module',side_effect=ImportError):self.assertEqual(kept.instructions(),[])
    def test_a_folder_that_cannot_be_written(self):
        self.folder.parent.joinpath('file').write_text('');kept.FOLDER=self.folder.parent/'file'/'tables'
        for _ in range(2):self.assertEqual(kept.table('some',lambda:SOME)['text'],SOME['text'])
    def test_many_at_once(self):
        """Some write, some read, some are stopped in the middle: whoever gets a table gets a whole one."""
        big=dict(x=np.arange(200000.));bad=[];path=self.folder/'big.table';end=threading.Event()
        def write():
            for _ in range(25):kept.write(path,b'm'*16,big)
        def look():
            while not end.is_set():
                t=kept.read(path,b'm'*16)
                if t is None and seen or t and not same(t['x'],big['x']):bad.append(1)
                if t:seen.append(1)
        seen=[];w=[threading.Thread(target=write) for _ in range(3)];r=[threading.Thread(target=look) for _ in range(3)];[t.start() for t in w+r]
        for _ in range(4):
            p=subprocess.Popen([sys.executable,'-B','-c',f"import sys;sys.path.insert(0,'.');import kept,numpy as np\nfrom pathlib import Path\nprint(flush=True)\nwhile 1:kept.write(Path({str(path)!r}),b'm'*16,dict(x=np.arange(200000.)))"],cwd=HERE,stdout=subprocess.PIPE);p.stdout.readline();p.kill();p.communicate()
        [t.join() for t in w];end.set();[t.join() for t in r];self.assertEqual(bad,[]);self.assertGreater(len(seen),3);self.assertTrue(same(kept.read(path,b'm'*16)['x'],big['x']))
    def test_the_fingerprint_knows_all_that_is_read(self):
        out=subprocess.run([sys.executable,'-B','-c',OPENED,str(self.folder)],cwd=HERE,capture_output=True,text=True,timeout=600);self.assertEqual(out.returncode,0,out.stderr[-2000:])
        self.assertEqual(out.stdout.splitlines(),['[]',"['drawings', 'page', 'shapes', 'spreads', 'standard']"])
if __name__=='__main__':unittest.main()
