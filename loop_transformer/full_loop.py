"""Two visits to the entire Qwen3.5 language stack, with recurrent feedback."""
from pathlib import Path

import mlx.core as mx
import numpy as np
from mlx_lm.models.cache import QuantizedKVCache, KVCache
from mlx_lm.utils import load_model
from tokenizers import Tokenizer

from chat_input import text_messages, MAX_TOKENS

WEIGHTS = Path(__file__).resolve().parent / "weights" / "qwen35-2b"
BUDGET = 5 * 1024


class PackedKV(QuantizedKVCache):
    """Store only occupied rows, including the affine scales and biases."""
    def __init__(self):
        super().__init__(group_size=128, bits=3)

    def update_and_fetch(self, keys, values):
        def append(prev, x):
            parts = mx.quantize(x.astype(mx.bfloat16), group_size=self.group_size, bits=self.bits)
            if prev is None:
                return parts
            return tuple(mx.concatenate((a, b), axis=-2) for a, b in zip(prev, parts))

        self.keys = append(self.keys, keys)
        self.values = append(self.values, values)
        self.offset += keys.shape[-2]
        return self.keys, self.values


class FullLoop:
    cacheless = False
    incremental_text = False
    version = "qwen35-full-loop-v1"
    id = "loop-qwen35-2b"

    def __init__(self, feedback=0.12):
        self.network, self.config = load_model(WEIGHTS)
        self.stack = self.network.language_model.model
        self.feedback = feedback
        self.tokenizer = Tokenizer.from_file(str(WEIGHTS / "tokenizer.json"))
        self.stop = {self.tokenizer.token_to_id(s) for s in ("<|im_end|>", "<|endoftext|>")}
        visible = list(range(33,127)) + list(range(161,173)) + list(range(174,256))
        extra = [b for b in range(256) if b not in visible]
        self.byte_map = dict(zip(map(chr, visible + list(range(256,256+len(extra)))), visible+extra))

    def token_bytes(self, token):
        piece = self.tokenizer.id_to_token(token) or ""
        return bytes(self.byte_map[c] for c in piece)

    def encode(self, messages):
        if sum(len(str(m)) for m in messages)>1400 or len(messages)>50:
            from long_memory import compact
            messages,_=compact(messages,self.tokenizer)
        parts = []
        for role, text in text_messages(messages):
            role = "system" if role == "developer" else role
            parts.append(f"<|im_start|>{role}\n{text}<|im_end|>\n")
        parts.append("<|im_start|>assistant\n<think>\n\n</think>\n\n")
        ids = self.tokenizer.encode("".join(parts), add_special_tokens=False).ids
        if len(ids) >= MAX_TOKENS:
            raise ValueError("Conversation exceeds the model context")
        return ids, None

    def make_cache(self, passes=2):
        if self.cacheless:
            if passes!=2:raise ValueError("Live inference always runs two passes")
            return [None,None]
        return [[PackedKV() if isinstance(entry, KVCache) else entry
                 for entry in self.network.language_model.make_cache()] for _ in range(passes)]

    @staticmethod
    def memory(cache):
        kv = recurrent = 0
        for visit in cache:
            if visit is None:continue
            for item in visit:
                if isinstance(item, PackedKV):
                    kv += item.nbytes
                else:
                    recurrent += item.nbytes
        return kv, recurrent

    def forward(self, ids, cache, visual=None):
        tokens = mx.array([ids])
        base = self.stack.embed_tokens(tokens)
        if visual is not None:
            start = ids.index(self.config['image_token_id'])
            base = mx.concatenate([base[:,:start],visual[None].astype(base.dtype),
                                   base[:,start+len(visual):]],axis=1)
        x = base
        for i, visit in enumerate(cache):
            if i:
                rms = mx.sqrt(mx.mean(base.astype(mx.float32)**2, axis=-1, keepdims=True))
                residual = mx.fast.rms_norm(hidden, None, 1e-6)
                x = base + (self.feedback * rms * residual).astype(base.dtype)
            hidden = self.stack(tokens, cache=visit, input_embeddings=x)
        if self.cacheless:return hidden
        used, _ = self.memory(cache)
        length = cache[0][self.stack.fa_idx].offset
        if used > length * BUDGET:
            raise RuntimeError("KV cache exceeds 5 KiB/token")
        return hidden

    def logits(self, ids, cache, visual=None):
        hidden = self.forward(ids, cache, visual)
        return self.stack.embed_tokens.as_linear(hidden[0,-1:])[0].astype(mx.float32)

    def generate(self, ids, spans, limit, temperature, seed, passes=2, visual=None):
        cache = self.make_cache(passes)
        reply = None
        if self.incremental_text and self.cacheless and visual is None:
            from reply_decode import ReplyState
            reply = ReplyState(self)
        rng = np.random.default_rng(seed)
        for _ in range(limit):
            scores = reply.logits(ids) if reply else self.logits(ids, cache, visual)
            if not self.cacheless:visual = None
            if temperature:
                scores = scores + temperature * mx.array(rng.gumbel(size=scores.shape), mx.float32)
            token = int(mx.argmax(scores).item())
            if token in self.stop:
                return
            yield token
            ids = ids+[token] if self.cacheless and reply is None else [token]

    def see(self, image, prompt, limit=64, passes=2):
        from camera_encoder import Camera
        if not hasattr(self, "camera"):
            self.camera = Camera(WEIGHTS / "model.safetensors")
        visual = self.camera(image,passes)
        prefix = "<|vision_start|>" + "<|image_pad|>" * len(visual) + "<|vision_end|>"
        ids, _ = self.encode([dict(role="user",content=prefix+prompt)])
        result = self.generate(ids,None,limit,0,0,passes=passes,visual=visual)
        return b"".join(map(self.token_bytes,result)).decode(errors="replace")
