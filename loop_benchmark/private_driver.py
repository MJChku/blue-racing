"""Replay a chronological drive in a temporary profile. No live user data."""
import sys,time,tempfile,statistics,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import numpy as np
import mlx.core as mx
from camera_encoder import Camera
from full_loop import WEIGHTS
from camera7 import Racing7
from circuit import bend,index
from road_head import BENDS
from private_weights import PrivateStore, BYTES
from PIL import Image
from audit7 import verify

def observed(s):
    return int(np.argmin(abs(BENDS-bend[index(s)])))

def run(frames,tmp):
    mx.set_cache_limit(64*1024*1024)
    racer=Racing7()
    trace=verify(racer)
    assert not hasattr(racer,'cache') and racer.prefix_bytes==0
    print('fixed passes',len(trace['block_visits']),flush=True)
    camera=Camera(WEIGHTS/'model.safetensors')
    db=tmp/'test.sqlite3'
    store=PrivateStore(db)
    rows=[]
    frames_seen=0
    cls=type(racer.stack.layers[0])
    original=cls.__call__
    def inspect(layer,x,*args,**kwargs):
        nonlocal frames_seen
        assert kwargs.get('cache') is None and (len(args)<2 or args[1] is None)
        frames_seen+=1
        return original(layer,x,*args,**kwargs)
    with patch.object(cls,'__call__',inspect):
        for i in range(48):
            s=95+i*20
            t=time.monotonic()
            with Image.open(frames/f'{i}.jpg') as image:visual=camera(image)
            step=store.begin('one','session',s,.5*i)
            p=racer.road(visual,step)
            step.finish(p,observed)
            elapsed=1000*(time.monotonic()-t)
            frozen=racer.road(visual)
            rows.append(dict(frame=i,target=observed(s+26),frozen=frozen.tolist(),
                             online=p.tolist(),ms=round(elapsed,1)))
            if i%12==11:print('replayed',i+1,'updates',step.w.version,flush=True)
    assert frames_seen==48*2*56
    fresh=PrivateStore(db)
    learned=fresh.begin('one','new',0,0)
    other=fresh.begin('two','new',0,0)
    assert learned.w.version==47 and other.w.version==0
    after=racer.road(visual,learned)
    clean=racer.road(visual,other)
    assert np.allclose(clean,frozen,atol=1e-5)
    assert not np.allclose(clean,after)
    def report(kind):
        preds=np.array([r[kind] for r in rows])
        y=np.array([r['target'] for r in rows])
        return dict(correct=int((np.sign(preds.argmax(1)-2)==np.sign(y-2)).sum()),
                    mae=float(abs(preds@BENDS-BENDS[y]).mean()))
    info=dict(step_bytes=BYTES,version=learned.w.version,model_kv_bytes=racer.prefix_bytes,
              frozen=report('frozen'),online=report('online'),median_ms=statistics.median(x['ms'] for x in rows),
              reload_delta=float(np.max(abs(clean-after))))
    print(info,flush=True)
    Path(__file__).with_suffix('.json').write_text(json.dumps(dict(summary=info,frames=rows),indent=2))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:run(Path(sys.argv[1]),Path(tmp))
