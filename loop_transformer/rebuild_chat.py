"""Create the v2 text weights on Metal. No checkpoint, corpus or optimizer as input."""
import argparse
import json
import math
import os
from pathlib import Path
import tempfile

import mlx.core as mx
import numpy as np
from direct import Direct, SHAPES

ROOT = Path(__file__).resolve().parent
VERSION = "walsh-v2"
PARTS = ("codes", "scales", "bias")


def parity(x):
    for shift in (16, 8, 4, 2, 1):
        x = x ^ (x >> shift)
    return x & 1


def walsh(rows, cols, phase, gain):
    """Pack a signed, permuted Walsh basis with two alternating channel gains.

    Each word holds 16 coefficients. A high-bit sign change flips all 16
    via code -> 3-code. Rectangular matrices use truncated or stacked bases.
    """
    size = 1 << (cols - 1).bit_length()
    word = mx.arange(cols // 16, dtype=mx.uint32)[None, :]
    row = mx.arange(rows, dtype=mx.uint32)[:, None]
    block = row // size
    freq = ((2*phase+1)*row + 37*phase) % size
    # Sign masks on either side rotate the basis from one layer to the next.
    high = parity(((freq >> 4) & word) ^ (word & (word >> (1+phase%5))) ^
                  (word & ((block+1) * (phase+1))) ^ (row & (row >> 2)))
    low = np.arange(16, dtype=np.uint32)
    table = []
    for i in range(16):
        signs = np.array([int(j & i).bit_count() % 2 for j in low], np.uint32)
        magnitude = (low >> (phase % 4)) & 1
        code = np.where(signs, 1-magnitude, 2+magnitude)
        table.append(sum(int(v) << (2*j) for j, v in enumerate(code)))
    packed = mx.array(table, mx.uint32)[freq & 15] ^ (high * mx.array(0xffffffff, mx.uint32))
    scale = gain / math.sqrt(cols * 1.25)
    scales = mx.full((rows, cols//64), scale, mx.float16)
    bias = mx.full(scales.shape, -1.5*scale, mx.float16)
    mx.eval(packed, scales, bias)
    return packed, scales, bias


def byte_basis(width):
    # For width 4096 each of the 16 slots has a full orthogonal basis
    # of 256 vectors. Smaller stacks use a subset of Walsh columns.
    col = np.arange(width, dtype=np.uint32) % (width // 16)
    freq = (col*73+19) % 256
    byte = np.arange(256, dtype=np.uint32)[:, None]
    return mx.array(1.0 - 2.0*parity(freq & byte), mx.float16)


def build(size):
    cfg = SHAPES[size]
    result = {"table":byte_basis(cfg.width)}
    # Leave a strong identity path for lexical similarity after two passes.
    residual = .095 / math.sqrt(cfg.layers)
    for layer in range(cfg.layers):
        for j, ((rows, cols), gain) in enumerate(zip(cfg.projections(), (1.,residual,1.,residual))):
            tensors = walsh(rows, cols, 4*layer+j+1, gain)
            for name, value in zip(PARTS, tensors):
                result[f"layers.{layer}.{j}.{name}"] = value
    # Attention logit = scale * (cosine - floor), relative to a zero stop logit.
    result["pointer"] = mx.array([256., -256.*.97], mx.float32)
    mx.eval(result)
    return result


def filename(size):
    return ROOT / "weights" / f"chat-{size}-{VERSION}.safetensors"


class TextStack(Direct):
    """Share the causal transformer implementation, with independent weights."""
    def __init__(self, size):
        if not mx.metal.is_available():
            raise RuntimeError("Metal GPU required")
        mx.set_default_device(mx.gpu)
        self.cfg = SHAPES[size]
        path = filename(size)
        if path.exists():
            w, meta = mx.load(str(path), return_metadata=True)
            if meta.get("size") != size or meta.get("version") != VERSION:
                raise ValueError("Text checkpoint metadata mismatch")
        else:
            w = build(size)
        mx.eval(w)  # Materialize lazy file reads before HTTP worker threads see them.
        self.table = w["table"]
        self.pointer = w["pointer"]
        self.layers = [[tuple(w[f"layers.{i}.{j}.{part}"] for part in PARTS)
                        for j in range(4)] for i in range(self.cfg.layers)]


def save(size):
    if not mx.metal.is_available():
        raise RuntimeError("Metal GPU required")
    mx.set_default_device(mx.gpu)
    weights = build(size)
    cfg = SHAPES[size]
    path = filename(size)
    path.parent.mkdir(exist_ok=True)
    meta = dict(version=VERSION, size=size)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        temp = Path(tmp) / path.name
        mx.save_safetensors(str(temp), weights, metadata=meta)
        loaded, saved_meta = mx.load(str(temp), return_metadata=True)
        if saved_meta != meta or set(loaded) != set(weights):
            raise ValueError("Checkpoint metadata or keys changed")
        for name, value in weights.items():
            if not mx.array_equal(loaded[name], value).item():
                raise ValueError(f"Checkpoint readback failed at {name}")
        os.replace(temp, path)
    count = sum(r*c for r,c in cfg.projections())*cfg.layers + weights["table"].size + 2
    report = dict(meta, device=mx.device_info()["device_name"], parameters=count,
                  tensors=len(weights), bytes=path.stat().st_size, readback=True)
    path.with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n")
    print(path, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", choices=SHAPES, default="7b")
    save(parser.parse_args().size)
