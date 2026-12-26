"""Experimental 2-bit loop transformer from UTF-8 bytes to RGB video.

Analytic initialization only. This is a test of an architecture, not a
trained text-to-video generator. No keyword matching or scene renderer.
"""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime
from time import perf_counter

import mlx.core as mx
import numpy as np
from PIL import Image

from media import save_frames
from tokenizer import BYTES_PER_PIECE, tokenize


@dataclass(frozen=True)
class Shape:
    width: int
    ffn: int
    layers: int
    kv_heads: int
    head: int = 128

    def projections(self):
        kv = self.kv_heads * self.head
        return [(self.width + 2 * kv, self.width), (self.width, self.width),
                (2 * self.ffn, self.width), (self.width, self.ffn)]


SHAPES = {"small": Shape(512, 1280, 4, 2), "3b": Shape(3072, 8192, 30, 8),
          "7b": Shape(4096, 14336, 32, 8)}
GRID = (4, 6, 10)  # time, height, width


def packed_matrix(rows, cols, phase, gain):
    """Make four symmetric weight levels directly in packed, row-major form."""
    if cols % 64:
        raise ValueError("Group size is 64")
    # This deterministic integer mixer spreads adjacent indices across codes.
    v = mx.arange(rows * (cols // 16), dtype=mx.uint32)
    v = v + mx.array((phase * 2654435761) & 0xffffffff, mx.uint32)
    v = (v ^ (v >> 16)) * mx.array(2246822519, mx.uint32)
    v = (v ^ (v >> 13)) * mx.array(3266489917, mx.uint32)
    packed = (v ^ (v >> 16)).reshape(rows, cols // 16)
    step = gain / np.sqrt(cols * 1.25)
    scales = mx.full((rows, cols // 64), float(step), mx.float16)
    bias = mx.full(scales.shape, float(-1.5 * step), mx.float16)
    mx.eval(packed, scales, bias)
    return packed, scales, bias


def projection(x, params):
    return mx.quantized_matmul(x, *params, bits=2, group_size=64)


def norm(x):
    return mx.fast.rms_norm(x, None, 1e-5)


def coordinates(width, seed):
    """Continuous space-time query features for the visual token lattice."""
    rng = np.random.default_rng(seed)
    grid = np.stack(np.meshgrid(*(np.arange(n) / n for n in GRID), indexing="ij"), -1)
    freq = rng.normal(size=(3, width // 2)) * np.array([[.5], [1.25], [2.]])
    phi = 2 * np.pi * (grid.reshape(-1, 3) @ freq + rng.random(width // 2))
    return mx.array(np.concatenate([np.cos(phi), np.sin(phi)], -1), mx.float16)


def interpolate(x, axis, n):
    """Interpolate along one axis without materializing a full dense video."""
    pos = mx.linspace(0, x.shape[axis]-1, n)
    idx = pos.astype(mx.int32)
    frac = (pos - idx).reshape([n if i == axis else 1 for i in range(x.ndim)])
    a = mx.take(x, idx, axis=axis)
    b = mx.take(x, mx.minimum(idx+1, x.shape[axis]-1), axis=axis)
    return a + (b-a) * frac


class Direct:
    def __init__(self, size):
        if not mx.metal.is_available():
            raise RuntimeError("Metal GPU required")
        mx.set_default_device(mx.gpu)
        self.cfg = c = SHAPES[size]
        # One fixed codebook per byte position within a piece.
        self.table = mx.dequantize(*packed_matrix(256, c.width, 1, np.sqrt(c.width)),
                                   group_size=64, bits=2)
        self.layers = []
        gain = 1 / np.sqrt(c.layers)
        for i in range(c.layers):
            self.layers.append([packed_matrix(r, k, 10+4*i+j, g) for j, ((r, k), g)
                                in enumerate(zip(c.projections(), [1., gain, 1., gain]))])
        self.to_features = packed_matrix(64, c.width, 500, 1.)
        self.to_rgb = packed_matrix(3, 64, 501, 1.)
        mx.eval(self.table)
        self.values = (sum(r*k for r, k in c.projections()) * c.layers
                       + self.table.size + 64*c.width + 3*64)

    def embed(self, pieces):
        """Concatenate position-specific byte vectors. Padding has zero energy."""
        raw = [piece.encode("utf-8") for piece in pieces]
        ids = np.frombuffer(b"".join(b.ljust(BYTES_PER_PIECE, b"\0") for b in raw),
                            dtype=np.uint8).reshape(len(raw), BYTES_PER_PIECE)
        positions = np.arange(BYTES_PER_PIECE, dtype=np.int32)
        lengths = np.array([len(b) for b in raw])[:, None]
        gain = (positions < lengths) * np.sqrt(BYTES_PER_PIECE / lengths)
        table = self.table.reshape(256, BYTES_PER_PIECE, -1)
        vectors = table[mx.array(ids, mx.int32), mx.array(positions)]
        return (vectors * mx.array(gain, mx.float16)[..., None]).reshape(len(raw), -1)

    def predict(self, prompt, loops=2, seed=42):
        return self.forward(tokenize(prompt), loops, seed)

    def forward(self, pieces, loops, seed):
        if not 1 <= loops <= 8:
            raise ValueError("Use 1–8 passes")
        c = self.cfg
        tokens = self.embed(pieces)
        lattice = coordinates(c.width, seed)
        n, m = tokens.shape[0], lattice.shape[0]
        x = mx.concatenate([tokens, lattice], axis=0)[None]
        # Text prefix is causal. Visual tokens attend to the whole prompt and
        # every visual token. Balance the two groups by their token counts.
        mask = np.zeros((n+m, n+m), np.float16)
        mask[:n] = np.triu(np.full((n, n+m), -np.inf, np.float16), 1)
        mask[n:, :n] = np.log(m / n)
        mask = mx.array(mask)
        x = self.transform(x, loops, mask)
        feats = projection(norm(x[0, n:]), self.to_features).reshape(*GRID, 64)
        if not mx.isfinite(feats).all().item():
            raise RuntimeError("Non-finite features")
        return feats.astype(mx.float32)

    def transform(self, x, loops, mask, cache=None):
        """Shared loop stack for visual queries and causal text decoding."""
        c = self.cfg
        kdim = c.kv_heads * c.head
        for visit in range(loops):
            for layer, (qkv, out, gate_up, down) in enumerate(self.layers):
                fused = projection(norm(x), qkv)
                q, k, v = mx.split(fused, [c.width, c.width+kdim], axis=-1)
                q, k, v = [a.reshape(1, x.shape[1], -1, c.head).transpose(0, 2, 1, 3)
                           for a in (q, k, v)]
                # The same weights are revisited with different hidden states.
                # Keep a distinct KV history for every visit, local to a request.
                key = (visit, layer)
                past = cache.get(key) if cache is not None else None
                offset = past[0].shape[2] if past is not None else 0
                q, k = [mx.fast.rope(a, c.head, traditional=False, base=10000.,
                                     scale=1., offset=offset) for a in (q, k)]
                if past is not None:
                    k = mx.concatenate([past[0], k], axis=2)
                    v = mx.concatenate([past[1], v], axis=2)
                if cache is not None:
                    cache[key] = k, v
                h = mx.fast.scaled_dot_product_attention(q, k, v, scale=c.head**-.5, mask=mask)
                x = x + projection(h.transpose(0, 2, 1, 3).reshape(x.shape), out)
                gate, val = mx.split(projection(norm(x), gate_up), 2, axis=-1)
                x = x + projection(gate * mx.sigmoid(gate) * val, down)
            mx.eval(x)
        return x

    def frames(self, feats, count, width=320, height=192):
        temporal = interpolate(feats, 0, count)
        mx.eval(temporal)
        for i in range(count):
            h = interpolate(interpolate(temporal[i], 0, height), 1, width)
            # Channel-wise implicit RGB head evaluated independently at every pixel.
            logits = projection(mx.tanh(h * 2).astype(mx.float16), self.to_rgb)
            rgb = mx.sigmoid(logits.astype(mx.float32))
            yield np.array(mx.round(rgb * 255).astype(mx.uint8))


def interactive(args):
    print("Untrained loop transformer • Local Metal")
    print("All words are tokenized. Expect abstract patterns, without subject understanding.")
    while True:
        args.prompt = input("Text: ")
        try:
            pieces = tokenize(args.prompt)
            break
        except ValueError as exc:
            print(exc)
    if args.choose_size:
        while True:
            size = input(f"Size small, 3b or 7b (Return for {args.size}): ").strip() or args.size
            if size in SHAPES:
                args.size = size
                break
    while True:
        seconds = input("Seconds, 1–60 (Return for 8): ").strip() or "8"
        try:
            args.seconds = float(seconds)
            if 1 <= args.seconds <= 60:
                break
        except ValueError:
            pass
        print("Enter a duration from 1 to 60 seconds.")
    args.out = Path("outputs") / datetime.now().strftime("direct-%Y%m%d-%H%M%S-%f")
    return pieces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--choose-size", action="store_true")
    parser.add_argument("--size", choices=SHAPES, default="small")
    parser.add_argument("--loops", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--compare")
    args = parser.parse_args()
    if not args.interactive and (not args.prompt or args.out is None):
        parser.error("Supply a prompt and --out directory, or use --interactive")
    try:
        pieces = interactive(args) if args.interactive else tokenize(args.prompt)
        comparison = tokenize(args.compare) if args.compare is not None else None
    except (EOFError, KeyboardInterrupt):
        return
    except ValueError as exc:
        parser.error(str(exc))
    if not 1 <= args.seconds <= 60 or not 2 <= args.fps <= 60 or args.seed < 0:
        parser.error("Use 1–60 seconds, 2–60 fps and a nonnegative seed")
    count = round(args.seconds * args.fps)
    print(f"Input to {args.size} model ({len(pieces)} pieces): {pieces!r}", flush=True)
    start = perf_counter()
    model = Direct(args.size)
    init = perf_counter()
    feats = model.forward(pieces, args.loops, args.seed)
    mx.eval(feats)
    end = perf_counter()
    info = dict(device=mx.device_info()["device_name"], shape=asdict(model.cfg),
                parameters=model.values, prompt=args.prompt, seed=args.seed, loops=args.loops,
                tokens=pieces, token_count=len(pieces), utf8_bytes=len(args.prompt.encode()),
                initialization_seconds=init-start, forward_seconds=end-init,
                temporal_slices=GRID[0], color_head_active=False,
                status="Untrained deterministic initialization. No demonstrated subject understanding.")
    info["video"] = save_frames(model.frames(feats, count), args.out, args.fps)
    if comparison:
        other = model.forward(comparison, args.loops, args.seed)
        a = np.array(Image.open(args.out / "image.png"))
        b = next(model.frames(other, count))
        Image.fromarray(b).save(args.out / "contrast.png")
        info["contrast_prompt"] = args.compare
        info["contrast_tokens"] = comparison
        info["mean_absolute_pixel_change"] = float(np.abs(a.astype(float) - b).mean())
    info["peak_mlx_bytes"] = mx.get_peak_memory()
    (args.out / "report.json").write_text(json.dumps(info, ensure_ascii=False, indent=2)+"\n")
    if not args.interactive:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    video = args.out.resolve() / "video.mp4"
    print(f"Saved {video}")
    if args.interactive and sys.stdin.isatty():
        subprocess.run(["open", str(video)], check=False)


if __name__ == "__main__":
    main()
