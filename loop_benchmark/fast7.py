import sys,time,json,statistics
from pathlib import Path
from driver import orders
from loop7 import RadioLoop7
def check():
    t=time.monotonic()
    model=RadioLoop7()
    print('init',time.monotonic()-t,len(model.prefix),model.prefix_bytes,flush=True)
    rows=[]
    for label,group in enumerate(orders):
        for msg in group:
            t=time.monotonic()
            p=model.strategy(msg)
            elapsed=round(1000*(time.monotonic()-t),1)
            pred=int(p.argmax()) if max(p)>=1/3 else 5
            rows.append(dict(msg=msg,expected=label,predicted=pred,ms=elapsed))
            print(msg,pred,label,elapsed,flush=True)
    print('score',sum(r['expected']==r['predicted'] for r in rows),'median',statistics.median(r['ms'] for r in rows))
    Path(__file__).with_name('fast7.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':check()
