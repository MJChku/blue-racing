"""Exercise the localhost API on an isolated new team without printing credentials."""
import json,base64,sys,time,statistics
from pathlib import Path
from urllib.request import Request,urlopen
host='http://127.0.0.1:8081'
def post(url,**payload):
    with urlopen(Request(host+url,json.dumps(payload).encode(),{'Content-Type':'application/json'}),timeout=120) as r:
        return json.load(r)
def frame(k,i,msg=''):
    image=base64.b64encode((Path(sys.argv[1])/f'{i}.jpg').read_bytes()).decode()
    return post('/drive',key=k,message=msg,radio=bool(msg),image=image)
config=json.load(urlopen(host+'/driver',timeout=10))
assert config['prefix_bytes']==0 and not config['attention_cache']
print(config)
a=post('/arena',op='practice',name='Private test')
try:
    k=a['manager']
    scores=[]
    for i in range(8):
        p=frame(k,i)
        assert p['kv_bytes']==0
        scores.append(p['camera_ms'])
        print(i,p['weight_updates'],p['camera_ms'],flush=True)
    assert p['weight_updates']>0
    result={'warm_median':statistics.median(scores[1:]),'camera_ms':scores,'updates':p['weight_updates']}
    for i,msg in enumerate(('Save fuel','Stress check')):
        p=frame(k,i+8,msg)
        print(msg,p['mode'],p['strategy_ms'],p['ms'],p['reply'],flush=True)
        result[msg]=dict(mode=p['mode'],strategy_ms=p['strategy_ms'],total_ms=p['ms'],reply=p['reply'])
        assert p['mode']=='Save fuel' and p['reply']
    Path(__file__).with_suffix('.json').write_text(json.dumps(result,indent=2))
finally:
    post('/arena',key=a['manager'],op='leave')
