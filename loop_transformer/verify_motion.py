"""Measure the paths of user-specified colors in decoded experiment videos."""
from pathlib import Path
import json
import imageio_ffmpeg as ffmpeg
import numpy as np


def track(path, target, split=False):
    frames=ffmpeg.read_frames(str(path))
    meta=next(frames)
    w,h=meta["size"]
    positions=[]
    for data in frames:
        im=np.frombuffer(data,dtype=np.uint8).reshape(h,w,3)
        # A 1/3 resolution sample suffices for the center of these uniform parts.
        small=im[::3,::3].astype(np.int16)
        mask=np.all(np.abs(small-target)<25,axis=2)
        rows=[]
        for region in np.array_split(mask,2 if split else 1,axis=1):
            y,x=np.nonzero(region)
            if len(x)<12:
                raise RuntimeError("Lost a tracked object")
            rows.append([float(3*x.mean()),float(3*y.mean())])
        positions.append(rows)
    return np.asarray(positions)


if __name__=='__main__':
    root=Path(__file__).parent
    paths={}
    for directory, target, axis, sign, split in [
        ('rover',[135,206,235],0,1,False),
        ('liftoff',[64,224,208],1,-1,True),
    ]:
        points=track(root/directory/'video.mp4',target,split)
        delta=points[-1,:,axis]-points[0,:,axis]
        if len(points)!=120 or np.any(sign*delta<280):
            raise RuntimeError(f'Wrong motion for {directory}: {delta}')
        paths[directory]=dict(frames=len(points),axis='xy'[axis],displacement_px=delta.tolist())
    print(paths)
    (root/'audit'/'motion.json').write_text(json.dumps(paths,indent=2)+'\n')
