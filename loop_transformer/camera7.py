"""A short visual sequence for the two-pass 7B driver."""
import json
from pathlib import Path
import time
import mlx.core as mx
from PIL import Image
import numpy as np
from camera_encoder import Camera
from loop7 import ROOT, TARGET, RadioLoop7
from road_head import normalize, BENDS

def features(model,visual,step=None):
    # Keep the horizon and tarmac. Average neighboring columns into eight
    # visual tokens, then zero-extend each 2048-vector to the 7B width.
    x=visual.reshape(6,10,-1)[2:4,1:9].reshape(2,4,2,2048).mean(2).reshape(1,8,2048)
    base=mx.pad(x,[(0,0),(0,0),(0,1536)]).astype(model.head.dtype)
    base=.02*mx.fast.rms_norm(base,None,1e-6)
    ids=mx.zeros((1,8),mx.int32)
    h=model.stack(ids,input_embeddings=base)
    feedback=mx.fast.rms_norm(h,model.gate,1e-6)
    if step is not None:
        update=step.feedback(np.asarray(h.astype(mx.float32)))
        feedback=feedback+mx.array(update,feedback.dtype)
    h=model.stack(ids,input_embeddings=base+.02*feedback)
    return np.asarray(mx.concatenate([x.reshape(-1),h.reshape(-1)]).astype(mx.float32))

def combined(x):
    return np.concatenate((normalize(x[...,:16384]),normalize(x[...,16384:])),axis=-1)

def calibrate(model,camera,root):
    labels=np.array(json.loads((root/'keys.json').read_text()),np.float32)
    assert np.array_equal(labels,np.repeat(BENDS,4))
    x=np.stack([features(model,camera(Image.open(root/f'key{i}.jpg'))) for i in range(len(labels))])
    center=x.mean(0)
    projection=combined(x-center).reshape(5,4,-1).mean(1)
    projection[:,:16384]*=.75
    projection[:,16384:]*=.25
    np.savez(TARGET/'camera.npz',center=center,projection=projection)

class Racing7(RadioLoop7):
    def __init__(self):
        super().__init__()
        with np.load(TARGET/'camera.npz') as head:
            self.center=head['center']
            self.projection=head['projection']
    def road(self,visual,step=None):
        scores=self.projection@combined(features(self,visual,step)-self.center)
        logits=28*scores
        if step is not None:logits=logits+step.w.logits(step.x)
        probs=np.exp(logits-logits.max())
        return probs/probs.sum()

if __name__=='__main__':
    import sys,gc
    root=Path(sys.argv[1])
    camera=Camera(ROOT/'qwen35-2b/model.safetensors')
    calibrate(RadioLoop7(),camera,root)
    gc.collect()
    mx.clear_cache()
    driver=Racing7()
    rows=[]
    for i,k in enumerate(json.loads((root/'samples.json').read_text())):
        t=time.monotonic()
        road=driver.road(camera(Image.open(root/f'{i}.jpg')))
        ms=round((time.monotonic()-t)*1000,2)
        rows.append(dict(frame=i,expected=1 if abs(k)<.002 else int(k>0)*2,
                         predicted=int(np.sign(int(road.argmax())-2)+1),ms=ms))
    print('Camera',sum(r['expected']==r['predicted'] for r in rows),len(rows),np.median([r['ms'] for r in rows]))
    Path(__file__).resolve().parents[1].joinpath('loop_benchmark/camera7.json').write_text(json.dumps(rows,indent=2))
