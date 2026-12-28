"""Changing gear: the hand, the paddle, the gearbox and the push of the seat happen in this order, and all of it comes from the engine."""
import json,math,random,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
import numpy as np
import arena
from arena import Journal,Room,TICK,secret
HERE=Path(__file__).resolve().parent
KEYS=('gear','shift','due','push','steering','v','brake','gas')

def drive(seconds,hand=None,setup=lambda a:None):
    """States of a car alone on the course, one per tick. `hand(t)` is the gear a person asks for."""
    with tempfile.TemporaryDirectory() as tmp:
        random.seed(4);room=Room(True,Journal(Path(tmp)/'t.db'),'Dry',alone=True);room.seed='4';a=room.join('Test',secret(),False);room.log=lambda *_:None;room.laps=1;setup(a);room.place(a);room.run='racing';out=[];decide=room.decide
        if hand:room.decide=lambda a:(decide(a),setattr(a.driver,'gear',hand(room.t)))[0]
        while room.t<seconds:
            room.step();t=a.telemetry();out.append(dict(clock=room.t,raw=[float(a.raw['velocity'][2]),float(a.raw['acceleration'][2])],**{k:t[k] for k in KEYS}))
        return out
def changes(states):return [(a,b) for a,b in zip(states,states[1:]) if a['gear']!=b['gear']]

class Shift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.tape=drive(27)[20:]      # it is put on the road at speed, and finds its gear in the first half second
    def test_the_engine_says_when_and_which(self):
        seen=changes(self.tape);self.assertGreaterEqual(len([1 for a,b in seen if b['gear']>a['gear']]),4);self.assertGreaterEqual(len([1 for a,b in seen if b['gear']<a['gear']]),4)
        for a,b in seen:
            was,to,at,cut=b['shift'];self.assertEqual((was,to),(a['gear'],b['gear']));self.assertLess(at,b['clock']+1e-6);self.assertGreater(at,a['clock']-.02);self.assertTrue(.04<cut<.2,cut)
    def test_the_change_is_foreseen(self):
        """A driver who watches the revs knows a tenth of a second before which gear comes, and about when."""
        off=[]
        for a,b in changes(self.tape):
            at=b['shift'][2];near=[s for s in self.tape if .07<at-s['clock']<.13];self.assertTrue(near)
            off+=[s['due'][0]-at if s['due'] and s['due'][1]==b['gear'] else math.inf for s in near]
        self.assertLess(np.median(np.abs(off)),.06);self.assertLess(np.mean(np.isinf(off)),.2)        # on a bumpy road the revs jump
    def test_the_seat_adds_up_to_the_speed(self):
        """Nothing falls between two states: on a straight the sum of the push is the change of speed, with gravity on the slope and the turning of the car left over."""
        a,b=self.tape[40],self.tape[400];self.assertAlmostEqual(b['push'][1]-a['push'][1],b['raw'][0]-a['raw'][0],delta=.35*(b['clock']-a['clock']))
        cut=[(b['push'][1]-a['push'][1])/TICK for a,b in zip(self.tape,self.tape[1:])]
        for a,b in changes(self.tape)[:2]:                                                        # the drive goes for a moment and comes back
            i=self.tape.index(b);before=np.mean(cut[i-9:i-4]);self.assertLess(min(cut[i-2:i+4]),before-2);self.assertGreater(max(cut[i+3:i+16]),.5*before)
    def test_a_person_asks(self):
        s=drive(2.5,hand=lambda t:3 if t<1 else 4);(a,b),=[x for x in changes(s) if x[1]['gear']==4];self.assertLess(b['shift'][2],1+TICK*1.5);self.assertTrue(all(x['due'] is None for x in s))      # nobody foresees what a person wants
    @unittest.skipUnless(shutil.which('node'),'needs Node.js')
    def test_hand_before_paddle_before_gear(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'tape.json';f.write_text(json.dumps(self.tape));r=subprocess.run(['node','test_shift.mjs',str(f)],cwd=HERE,capture_output=True,text=True,timeout=120);self.assertEqual(r.returncode,0,r.stdout+r.stderr);print(r.stdout.strip())
if __name__=='__main__':unittest.main(verbosity=2)
