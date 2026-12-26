"""Check whether a change in the request affects geometry, apart from transformer tint."""
import argparse
import json
from pathlib import Path

import mlx.core as mx
import numpy as np
from PIL import Image

from concepts import ConceptHead
from direct import Direct

# The models never read this list. Change just one request attribute in each pair.
PAIRS = {
    "subject": ("a bicycle on a beach", "a violin on a beach"),
    "action": ("a woman jumping in a meadow", "a woman kneeling in a meadow"),
    "relation": ("a boat above a bird at sea", "a boat below a bird at sea"),
    "count": ("two birds near a lake", "seven birds near a lake"),
    "setting": ("a man in a library", "a man in a bakery"),
    "clothes_control": ("a woman in a red dress", "a woman in a blue dress"),
    "motion_control": ("a woman walking on a beach", "a woman standing on a beach"),
}


def compare(prompts, seed):
    zero = mx.zeros((6, 10, 3))
    heads = [ConceptHead(p, seed) for p in prompts]
    frames = [np.stack([head.frame(t, zero, 320, 180) for t in (0., .3, .75, 1.4)])
              for head in heads]
    mask = np.any(frames[0] != frames[1], axis=-1)
    return dict(prompts=prompts, changed_pixels=int(mask.sum()),
                identical=not bool(mask.any()), unmapped=[h.plan['unmapped'] for h in heads])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=Path('audit'))
    ap.add_argument('--size', default='small', choices=['small','3b','7b'])
    a = ap.parse_args()
    mx.set_default_device(mx.gpu)
    a.out.mkdir(exist_ok=True, parents=True)
    results = {k: compare(pair, 42) for k,pair in PAIRS.items()}
    model = Direct(a.size)
    # Save independent RGB predictions without a scene renderer for visual inspection.
    for i,prompt in enumerate(PAIRS['subject']):
        features = model.predict(prompt, loops=2, seed=42)
        frame = next(model.frames(features, 2))
        Image.fromarray(frame).save(a.out / f'direct-{i}.png')
    report = dict(model_size=a.size, seed=42, geometry_tests=results,
                  note="Identical frames disprove control. Different frames alone do not prove comprehension.")
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
