"""Write the initial untrained linear output weights for byte generation."""
import mlx.core as mx
import numpy as np
from direct import SHAPES
from rebuild_chat import ROOT

if __name__ == '__main__':
    for size, cfg in SHAPES.items():
        path = ROOT / 'weights' / f'lm-{size}-byte-lm-v1.safetensors'
        if path.exists():
            continue
        rng = np.random.default_rng(731921)
        weights = rng.standard_normal((257, cfg.width)) / np.sqrt(cfg.width)
        mx.save_safetensors(str(path), {'output': mx.array(weights.astype(np.float16))})
