"""One lap alone at a steady depth of water, on dry and on wet tyres: planned and driven lap time, times off the road, aquaplaning. About a minute.
The driven times are the table PACE of weather.py. Usage: rain.py [mode]."""
import random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Journal,secret
from circuit import LENGTH
from weather import MEAN,PACE
def lap(case):
    mode,kind,mm=case;random.seed(3)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'r.db'),'Rain');w=room.weather;w.rain=min(1.,mm/1.2);w.water=mm;w.step=lambda *_:None;w.kind='Test'
        a=room.join('Player',secret(),False);a.mode=mode
        if kind=='wet':w.kind='Rain';w.shoe([a]);w.kind='Test';room.place(a)
        a.study();room.run='racing';off=[];afloat=0
        while a.s<LENGTH+400 and room.t<1200 and a.finish is None:
            room.step()
            for e in a.events:off+=[e] if not e.startswith(('Aqua','Rain','Pit wall')) else [];afloat+=e.startswith('Aqua')
            a.events.clear()
        return kind,mm,sum(4/v for v in a.driver.limit(mode)),room.t if a.s>=LENGTH+400 else None,afloat,off,a.note
if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'Balanced';base={}
    with Pool(14) as p:
        for kind,mm,plan,time,wet,off,note in p.imap(lap,[(mode,k,m) for k in ('dry','wet') for m in MEAN]):
            base.setdefault('p',time)
            print(f"{kind} tyres, {mm:.1f} mm: planned {plan:.0f} s, driven {f"{time:.0f} s ({time/base['p']:.2f}, table {PACE[kind][MEAN.index(mm)]:.2f})" if time else 'not finished: '+note}, aquaplaning {wet}, incidents {len(off)} {' | '.join(off[:6])}",flush=True)
