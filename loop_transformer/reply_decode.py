"""Incremental two-pass decoding for the local Qwen3.5 language stack.

Only live for one reply. Each pass keeps its own DeltaNet recurrence, short
convolution state, and normalized inputs to the six full attention layers.
Attention K and V are projected afresh for every step and never cached.
"""
import mlx.core as mx
from mlx_lm.models.base import create_attention_mask
from mlx_lm.models.cache import ArraysCache
from chat_input import MAX_TOKENS


def last_attention(attention, inputs):
    """One new query can see the whole prefix, so no causal mask is needed."""
    length = inputs.shape[1]
    query, gate = mx.split(
        attention.q_proj(inputs[:, -1:]).reshape(1, 1, attention.num_attention_heads, -1),
        2, axis=-1,
    )
    shape = (1, length, attention.num_key_value_heads, -1)
    key = attention.k_norm(attention.k_proj(inputs).reshape(shape))
    value = attention.v_proj(inputs).reshape(shape)
    query = attention.rope(attention.q_norm(query).transpose(0, 2, 1, 3), offset=length-1)
    key = attention.rope(key.transpose(0, 2, 1, 3))
    output = mx.fast.scaled_dot_product_attention(
        query, key, value.transpose(0, 2, 1, 3), scale=attention.scale
    )
    return attention.o_proj(output.reshape(1, 1, -1) * mx.sigmoid(gate.reshape(1, 1, -1)))


class ReplyState:
    def __init__(self, model):
        self.stack = model.stack
        self.feedback = model.feedback
        self.visits = [[ArraysCache(size=2) if layer.is_linear else None
                        for layer in self.stack.layers] for _ in range(2)]
        self.length = 0

    def logits(self, ids):
        if not ids or (self.length and len(ids) != 1) or self.length + len(ids) > MAX_TOKENS:
            raise ValueError('Expected a prompt then single tokens within the active text window')
        base = self.stack.embed_tokens(mx.array([ids]))
        mask = create_attention_mask(base)
        x = base
        for n, states in enumerate(self.visits):
            if n:
                rms = mx.sqrt(mx.mean(base.astype(mx.float32)**2, axis=-1, keepdims=True))
                feedback = self.feedback * rms * mx.fast.rms_norm(x, None, 1e-6)
                x = base + feedback.astype(base.dtype)
            for i, layer in enumerate(self.stack.layers):
                if layer.is_linear:
                    x = layer(x, cache=states[i])
                    continue
                z = layer.input_layernorm(x)
                if self.length:
                    states[i] = mx.concatenate([states[i], z], axis=1)
                    r = last_attention(layer.self_attn, states[i])
                else:
                    states[i] = z
                    r = layer.self_attn(z, mask=mask)
                x = x + r
                x = x + layer.mlp(layer.post_attention_layernorm(x))
            x = self.stack.norm(x)
        self.length += len(ids)
        return self.stack.embed_tokens.as_linear(x[0, -1:])[0].astype(mx.float32)

    def sizes(self):
        recurrent = inputs = 0
        for states in self.visits:
            for state in states:
                if isinstance(state, ArraysCache):
                    recurrent += sum(t.nbytes for t in state.cache if t is not None)
                elif state is not None:
                    inputs += state.nbytes
        return dict(recurrent_bytes=recurrent, layer_input_bytes=inputs, attention_kv_bytes=0)
