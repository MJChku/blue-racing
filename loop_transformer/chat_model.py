"""Byte-level autoregressive inference on the local loop transformer."""
import numpy as np
import mlx.core as mx

from chat_input import encode
from direct import norm
from tokenizer import BYTES_PER_PIECE
from rebuild_chat import ROOT, TextStack

EOS = 256


class ChatModel:
    version = "byte-lm-v2"
    encode = staticmethod(encode)

    def __init__(self, size, loops=2):
        self.id = f"loop-{size}-untrained"
        self.stack = TextStack(size)
        self.loops = loops
        self.head = mx.load(str(ROOT / 'weights' / f'lm-{size}-byte-lm-v1.safetensors'))['output']
        if self.head.shape != (257, self.stack.cfg.width):
            raise ValueError("Output projection shape does not match the backbone")
        # A single byte occupies the first position in the backbone's packed
        # piece representation. Remaining positions are padding.
        width = self.stack.cfg.width
        slot_width = width // BYTES_PER_PIECE
        first_slot = self.stack.table[:, :slot_width] * BYTES_PER_PIECE**0.5
        self.byte_embeddings = mx.pad(first_slot, [(0, 0), (0, width - slot_width)])
        mx.eval(self.head, self.byte_embeddings)

    @staticmethod
    def token_bytes(token):
        return bytes([token])

    def step(self, ids, cache):
        x = self.byte_embeddings[mx.array(ids, dtype=mx.int32)][None]
        h = self.stack.transform(x, self.loops, "causal", cache)
        return norm(h[0]).astype(mx.float32)

    def logits(self, ids, cache):
        return self.step(ids, cache)[-1] @ self.head.astype(mx.float32).T

    def generate(self, ids, spans, limit, temperature, seed):
        cache = {}
        rng = np.random.default_rng(seed)
        for _ in range(limit):
            scores = self.logits(ids, cache)
            if temperature:
                scores = scores + mx.array(rng.gumbel(size=scores.shape), mx.float32) * temperature
            token = int(mx.argmax(scores).item())
            if token == EOS:
                return
            yield token
            ids = [token]
