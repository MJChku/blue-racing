"""The rolling start with two player cars and five rivals, on simulated time.
(a) silent drivers, (b) one at pace .65 and one at 1, (c) a car that stops on the racing line at 10 s."""
import argparse,random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Journal,secret,TICK

def begin(case):
    kind,seed=case;random.seed(seed)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(False,Journal(Path(tmp)/'race.db'));a,b=(room.join(n,secret(),True) for n in 'AB');room.start()
        room.wall=100.;a.last=b.last=0;notes=[];hardest={};rear=None;closest=99.
        while room.t<(30 if kind!='c' else 60):
            # Commands reach the cars from .4 s on, twice a second.
            if kind!='a' and room.t>.4:
                for c in (a,b):c.last=room.wall
                if kind=='b':a.pace,a.mode,a.line,b.mode,b.line=.65,'Save fuel',-2.,'Push',2.
                if kind=='c' and room.t>10:a.pace=a.easy=0.      # brakes to a stop on the line
            room.step();room.wall+=TICK
            for c in room.cars:
                if room.t<9.9 or kind!='c' or c is not a:hardest[c.name]=max(hardest.get(c.name,0),c.brake if room.t<8 else 0)
                for e in c.events:
                    if e.startswith(('Contact','Hit','Off','Heavy','Car failure')):notes.append(f'{room.t:.1f} s {c.name}: {e}')
                c.events.clear()
            o=sorted((c for c in room.cars if not c.gone),key=lambda c:c.s);closest=min([closest]+[y.s-x.s for x,y in zip(o,o[1:]) if abs(x.y-y.y)<2])
        contacts=[n for n in notes if 'Contact' in n or 'Hit' in n];past=sum(c.s>a.s+20 for c in room.cars if c is not a)
        text=f"({kind}) seed {seed}: {len(contacts)} contacts, closest {closest:.1f} m in one lane, hardest brake in 8 s A {hardest['A']:.2f} B {hardest['B']:.2f}, speeds {[round(c.v*3.6) for c in room.cars]}"
        if kind=='c':text+=f', stopped at s {a.s:.0f} y {a.y:.1f}, {past} of {len(room.cars)-1} got past'
        return kind,len(contacts),past,len(room.cars)-1,text+(' | '+'; '.join(notes[:4]) if notes else '')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=list('abc'))
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=7)
    args=parser.parse_args()
    bad=0
    with Pool(args.jobs) as pool:
        for kind,hits,past,field,text in pool.imap(begin,[(k,s) for k in (args.scenario or 'abc') for s in range(1,7)]):
            print(text,flush=True);bad+=hits>0 or kind=='c' and past<field
    sys.exit(bad>0)
