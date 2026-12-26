"""Paired closed-loop replay. Only the model-side traffic policy changes."""
import sys,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,secret
from long_memory import Journal
from driver_policy import traffic
def drive(policy,mode,sample,db):
    r=Room(True,db)
    a=r.join('Driver',secret(),False)
    a.mode=mode
    r.start()
    a.last=1
    n=0
    temp=0
    while a.s<20832 and r.t<700:
        if n%sample==0:
            if policy:a.pace=traffic(r,a)
            temp+=a.pace<1
        r.t+=.025
        for b in r.cars:r.step(b,.025,1)
        n+=1
    return dict(policy=policy,mode=mode,step=sample*.025,lap=round(r.t,2),
                slowed=temp,contact=sum(x.startswith('Contact') for x in a.events),
                offtrack=sum(x.startswith('Off') for x in a.events))
if __name__=='__main__':
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        db=Journal(Path(tmp)/'run.sqlite')
        for mode in ['Balanced','Push','Save fuel']:
            for size in [6,12]:
                for guard in [False,True]:
                    row=drive(guard,mode,size,db)
                    print(row,flush=True)
                    rows.append(row)
    Path(__file__).with_name('traffic.json').write_text(json.dumps(rows,indent=2))
