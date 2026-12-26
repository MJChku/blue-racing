"""Illustrated video with hand-set recurrent spatial attention and optional tint."""
import argparse
import json
from pathlib import Path
import time
import sys
from collections import Counter

import mlx.core as mx

from direct import Direct, interpolate, projection, SHAPES
from concepts import ConceptHead, VOCAB
from inheritance import ALIASES, PARTS
from definitions import SHAPES as PRIMITIVES
from media import save_frames


def lighting(model, prompt, seed, loops, count):
    h = model.predict(prompt, loops, seed)[..., :64]
    rgb = projection(mx.tanh(h*2).astype(mx.float16), model.to_rgb)
    return interpolate(rgb,0,count)


def describe(plan):
    counts=Counter(item["kind"] for item in plan["items"])
    subjects=", ".join(f"{n} × {kind}" for kind,n in counts.items()) or "scenery only"
    print(f"Planned illustration — {subjects} · {plan['place']} · {plan['hour']}", flush=True)
    if plan["unmapped"]:
        print("The renderer will omit these words — " + ", ".join(dict.fromkeys(plan["unmapped"])),
              file=sys.stderr, flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('prompt',nargs='?')
    ap.add_argument('--vocab',action='store_true')
    ap.add_argument('--plan',action='store_true',help='Show attributes and omitted words without rendering')
    ap.add_argument('--out',type=Path,default=Path('outputs/composed'))
    ap.add_argument('--height',type=int,choices=[360,540,720,1080],default=720)
    ap.add_argument('--size',choices=['handset',*SHAPES],default='handset')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--seconds',type=float,default=6)
    ap.add_argument('--fps',type=int,default=24)
    ap.add_argument('--loops',type=int,default=2)
    a=ap.parse_args()
    if a.vocab:
        print(json.dumps(dict(VOCAB, primitives=sorted(PRIMITIVES), animals=sorted(set(ALIASES.values())), transferable_traits=sorted(PARTS)), indent=2))
        return
    if not a.prompt or not 1<=a.seconds<=60 or not 2<=a.fps<=60 or a.seed<0:
        ap.error('Supply a scene, 1 to 60 seconds, 2 to 60 fps, and a nonnegative seed')
    start=time.perf_counter()
    mx.set_default_device(mx.gpu)
    try:
        head=ConceptHead(a.prompt,a.seed,a.seconds)
        describe(head.plan)
        if a.plan:
            print(json.dumps(head.plan, indent=2))
            return
        count=round(a.seconds*a.fps)
        m=None if a.size=='handset' else Direct(a.size)
        light=mx.zeros((count,6,10,3)) if m is None else lighting(m,a.prompt,a.seed,a.loops,count)
        mx.eval(light)
    except ValueError as e:
        ap.error(str(e))
    frames=(head.frame(i/a.fps,light[i],a.height*16//9,a.height) for i in range(count))
    stats=save_frames(frames,a.out,a.fps)
    result=dict(prompt=a.prompt,device=mx.device_info()['device_name'],plan=head.plan,**stats,
                seconds_total=time.perf_counter()-start,peak_mlx_bytes=mx.get_peak_memory(),
                seed=a.seed,loops=a.loops,size=a.size,tint_parameters=m.values if m else 0,
                spatial_attention_values=68,
                method="Explicit shape and motion rules with hand-set spatial attention" + (" and untrained transformer tint" if m else ""))
    (a.out/'report.json').write_text(json.dumps(result,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    main()
