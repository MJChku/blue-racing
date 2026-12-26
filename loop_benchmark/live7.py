"""Measure HTTP latency including body parsing and all camera processing."""
import json,base64,time,sys,statistics
from urllib.request import urlopen
from pathlib import Path
base='http://127.0.0.1:8081'
def post(path,d):
    return json.load(urlopen(base+path,json.dumps(d).encode(),timeout=90))
root=Path(sys.argv[1])
print(json.load(urlopen(base+'/driver')))
session=post('/arena',dict(op='practice',name='Bench'))
key=session['manager']
def drive(i,message=''):
    image=base64.b64encode((root/f'{i}.jpg').read_bytes()).decode()
    start=time.monotonic()
    d=post('/drive',dict(key=key,image=image,radio=bool(message),message=message))
    d['roundtrip_ms']=round(1000*(time.monotonic()-start),1)
    return d
try:
    first=drive(0)
    rows=[drive(i) for i in range(1,13)]
    print('cold_ms',first['roundtrip_ms'],'warm_ms',[x['roundtrip_ms'] for x in rows],
          'median',statistics.median(x['roundtrip_ms'] for x in rows),flush=True)
    radio=[]
    for i,msg in enumerate(['Save fuel','Stress check','Slow down','Push']):
        d=drive(i,msg)
        print(msg,d['strategy_ms'],d['mode'],d['roundtrip_ms'],d['reply'])
        radio.append(dict(msg=msg,result=d))
    Path(__file__).with_name('live7.json').write_text(json.dumps(dict(first=first,frames=rows,radio=radio),indent=2))
finally:
    post('/arena',dict(op='leave',key=key))
