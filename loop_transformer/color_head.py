"""An explicit attention head for a small, measurable subset of text meaning."""
import re

import mlx.core as mx
from PIL import ImageColor


# Text value channels encode x, y, vx, vy and a background indicator.
ATTR = {
    "left": (-.58, 0, 0, 0, 0), "right": (.58, 0, 0, 0, 0),
    "top": (0, -.58, 0, 0, 0), "bottom": (0, .58, 0, 0, 0),
    "leftward": (0, 0, -.60, 0, 0), "rightward": (0, 0, .60, 0, 0),
    "up": (0, 0, 0, -.60, 0), "down": (0, 0, 0, .60, 0),
    "background": (0, 0, 0, 0, 1),
}
MOTION = {"moving", "moves", "goes", "drifting", "drifts", "travels", "sliding", "slides"}


def bind(prompt):
    """Bind modifiers by token distance, favoring the preceding color."""
    words = re.findall(r"#[a-f0-9]{6}\b|[a-z]+", prompt.lower())
    colors, modifiers = [], []
    for i, word in enumerate(words):
        if word in ImageColor.colormap or word.startswith("#"):
            colors.append((i, ImageColor.getrgb(word)))
        if word in ("left", "right") and i and words[i-1] in MOTION:
            word += "ward"
        if word in ATTR:
            modifiers.append((i, ATTR[word]))
    if not colors:
        return None
    rgb = mx.array([v for _, v in colors], dtype=mx.float32) / 255
    if not modifiers:
        return rgb, mx.zeros((len(colors), 5))
    cpos = mx.array([i for i, _ in colors])
    mpos = mx.array([i for i, _ in modifiers])
    delta = mpos[:, None] - cpos[None, :]
    attn = mx.softmax(-8 * mx.abs(delta) + 4 * (delta > 0), axis=1)
    attrs = attn.T @ mx.array([v for _, v in modifiers], dtype=mx.float32)
    return rgb, attrs


def palette(prompt, grid):
    """Attend from space-time to RGB words using quadratic positional features.

    The dot product is a negative squared distance to a moving point. A
    background token competes uniformly across all queries.
    """
    bound = bind(prompt)
    if bound is None:
        return None
    values, attrs = bound
    a, b, u, v, bg = [attrs[:, j] for j in range(5)]
    moving = mx.stack([3.5 - 11*(a*a + b*b), 22*a, 22*b, -11*mx.ones_like(a),
                       -22*(a*u + b*v), 22*u, 22*v, -11*(u*u + v*v)], axis=1)
    keys = moving * (1 - mx.clip(bg, 0, 1))[:, None]
    t, y, x = mx.meshgrid(*(mx.linspace(-1, 1, n) for n in grid), indexing="ij")
    query = mx.stack([mx.ones_like(t), x, y, x*x + y*y, t, x*t, y*t, t*t], axis=-1)
    # Use the color attention as a bounded logit bias so the main model still
    # affects the output. Keep the entire path on MLX.
    prior = mx.softmax(query.reshape(-1, 8) @ keys.T, axis=-1) @ values
    prior = .04 + .92 * prior
    return mx.log(prior / (1-prior)).reshape(*grid, 3)
