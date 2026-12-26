"""Measure two synthetic 2-bit transformer stacks on Metal. No learned weights or token head."""
from pathlib import Path
import math
import json
from time import perf_counter

import mlx.core as mx


def matrix(rows, cols, offset):
    # Deterministic test values covering all four codes. Avoid an FP16 master matrix.
    n = rows * cols // 16
    packed = mx.arange(n, dtype=mx.uint32) + offset
    packed = packed * mx.array(2654435761, dtype=mx.uint32)
    packed = (packed ^ (packed >> 13)).reshape(rows, cols // 16)
    step = .25 / math.sqrt(cols)
    scale = mx.full((rows, cols // 64), step, mx.float16)
    bias = mx.full((rows, cols // 64), -1.5 * step, mx.float16)
    mx.eval(packed, scale, bias)
    return packed, scale, bias


def linear(x, w):
    return mx.quantized_matmul(x, *w, bits=2, group_size=64)


def probe(d, hidden, layers, loops=2):
    mx.clear_cache()
    mx.reset_peak_memory()
    shapes = [(d + 2*1024, d), (d, d), (2*hidden, d), (d, hidden)]
    weights = [[matrix(r, c, 4*i+j) for j, (r, c) in enumerate(shapes)] for i in range(layers)]
    size = sum(a.nbytes for layer in weights for params in layer for a in params)
    n = 8
    x = mx.sin(mx.arange(n*d, dtype=mx.float32)*.031).astype(mx.float16).reshape(1, n, d)
    mx.eval(x)
    start = perf_counter()
    for _ in range(loops):
        for qkv, out, up, down in weights:
            h = mx.fast.rms_norm(x, None, 1e-5)
            q, k, v = mx.split(linear(h, qkv), [d, d+1024], axis=-1)
            q, k, v = [a.reshape(1, n, -1, 128).transpose(0, 2, 1, 3) for a in (q, k, v)]
            q, k = [mx.fast.rope(a, 128, traditional=False, base=10000., scale=1., offset=0)
                    for a in (q, k)]
            attn = mx.fast.scaled_dot_product_attention(q, k, v, scale=128**-.5, mask="causal")
            x = x + linear(attn.transpose(0, 2, 1, 3).reshape(1, n, d), out)
            h = mx.fast.rms_norm(x, None, 1e-5)
            gate, val = mx.split(linear(h, up), 2, axis=-1)
            x = x + linear(gate * mx.sigmoid(gate) * val, down)
        mx.eval(x)
    elapsed = perf_counter()-start
    assert mx.isfinite(x).all().item()
    return dict(projection_weights=sum(r*c for r, c in shapes)*layers, width=d,
                ffn=hidden, layers=layers, loops=loops, q_heads=d//128, kv_heads=8,
                head_dim=128, input_positions=n, bits=2, group_size=64,
                weight_bytes=size, peak_mlx_bytes=mx.get_peak_memory(),
                elapsed_seconds=round(elapsed, 4),
                hypothetical_fp16_kv_bytes_at_8192=2*layers*loops*1024*8192*2)


if __name__ == "__main__":
    mx.set_default_device(mx.gpu)
    results = {"device": mx.device_info()["device_name"], "synthetic_probes": []}
    for dims in [(3072, 8192, 30), (4096, 14336, 32)]:
        data = probe(*dims)
        print(data, flush=True)
        results["synthetic_probes"].append(data)
    Path(__file__).with_name("capacity.json").write_text(json.dumps(results, indent=2)+"\n")
