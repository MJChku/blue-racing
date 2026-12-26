"""Frozen five-way visual steering readout for the two-pass cockpit model."""
from pathlib import Path
import numpy as np
import mlx.core as mx

ROOT = Path(__file__).parent / "weights"
BENDS = np.array([-.010,-.004,0,.004,.010],np.float32)

def features(driver, visual, passes):
    text = "<|vision_start|>"+"<|image_pad|>"*60+"<|vision_end|>Which way does the track bend?"
    ids,_=driver.encode([dict(role="user",content=text)])
    start=ids.index(driver.config['image_token_id'])
    h=driver.forward(ids, driver.make_cache(passes), visual)
    pair=mx.stack([visual,h[0,start:start+60]])
    return np.asarray(pair.astype(mx.float32)).reshape(2,6,10,-1)[:,2:4,1:9].reshape(2,-1)

def normalize(x):
    return x/np.maximum(1e-8,np.linalg.norm(x,axis=-1,keepdims=True))

def direction(driver,visual,passes):
    if not hasattr(driver,"heads"):
        driver.heads={}
    if passes not in driver.heads:
        with np.load(ROOT/f'road-{passes}.npz') as f:
            driver.heads[passes]=(f['center'],f['proj'])
    center,proj=driver.heads[passes]
    score=proj @ normalize(features(driver,visual,passes)-center).ravel()
    p=np.exp(28*(score-score.max()))
    return p/p.sum()

if __name__=="__main__":
    import sys,json
    from PIL import Image
    from camera_encoder import Camera
    from full_loop import FullLoop, WEIGHTS
    root=Path(sys.argv[1])
    labels=np.asarray(json.loads((root/"keys.json").read_text()),np.float32)
    assert np.array_equal(labels,np.repeat(BENDS,4))
    model=FullLoop()
    camera=Camera(WEIGHTS/'model.safetensors')
    for n in (1,2):
        # Mean normalized features for each reference curvature. No optimizer.
        x=np.stack([features(model,camera(Image.open(root/f'key{i}.jpg'),n),n)
                    for i in range(len(labels))])
        center=x.mean(0)
        proj=normalize(x-center).reshape(5,4,-1).mean(1)/2
        np.savez(ROOT/f'road-{n}.npz',center=center,proj=proj)
