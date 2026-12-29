"""Paired closed-loop replay: the same race with and without the traffic forecast. The pair shares every random choice, so both races are equal until the forecast first acts."""
import os,random,sys,json,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,secret,LENGTH
from long_memory import Journal
from driver_policy import traffic
FAR=float(os.environ.get('RACE_METRES','9000'))     # length of each replay
def case(args):
    policy,mode,seed=args;sample=6;random.seed(seed)
    with tempfile.TemporaryDirectory() as tmp:
        r=Room(True,Journal(Path(tmp)/'run.sqlite'));a=r.join('Driver',secret(),False)
        a.mode=mode;a.driver.seed=7.;r.start()
        n=slowed=0;news=[]
        while a.s<min(LENGTH,FAR) and r.t<700 and a.finish is None:
            if n%sample==0:
                if policy:a.pace=traffic(r,a)
                slowed+=a.pace<1
            r.step();n+=1;news+=a.events;a.events.clear()
        return dict(policy=policy,mode=mode,seed=seed,distance=round(a.s),time=round(r.t,2),slowed=slowed,note=a.note,
                    damage=round(max(*a.many('damage'),*a.scars,a.engine),2),rivals_out=sum(b.wrecked for b in r.cars if b is not a),
                    contact=sum(x.startswith('Contact') for x in news),offtrack=sum(x.startswith('Off') for x in news))
if __name__=='__main__':
    # Each case is an independent race, so run them side by side.
    jobs=[(guard,mode,size) for mode in ['Balanced','Push','Save fuel'] for size in [1,2,3] for guard in [False,True]]
    rows=[]
    with Pool(min(12,max(1,(os.cpu_count() or 2)-1))) as pool:
        for row in pool.imap(case,jobs):
            print(row,flush=True)
            rows.append(row)
    Path(__file__).with_name('traffic.json').write_text(json.dumps(rows,indent=2))
