"""Inference from a standalone 4-bit Qwen2 checkpoint with shared blocks."""
import json
import numpy as np
import mlx.core as mx
from tokenizers import Tokenizer
from chat_input import MAX_TOKENS, text_messages
from transfer_qwen_loop import TARGET


class TransferredChat:
    version = "qwen25-loop-v1"
    id = "loop-qwen25-6.68b"

    def __init__(self):
        self.w = mx.load(str(TARGET / "model.safetensors"))
        self.schedule = json.loads((TARGET / "loop.json").read_text())["schedule"]
        self.cfg = json.loads((TARGET / "config.json").read_text())
        self.tok = Tokenizer.from_file(str(TARGET / "tokenizer.json"))
        # Invert the tokenizer's reversible byte-to-Unicode alphabet.
        visible = list(range(33,127)) + list(range(161,173)) + list(range(174,256))
        extra = [byte for byte in range(256) if byte not in visible]
        self.byte_map = dict(zip(map(chr,visible+list(range(256,256+len(extra)))),visible+extra))
        mx.eval(self.w)

    def encode(self, messages):
        ids = []
        for role, content in text_messages(messages):
            role = "system" if role == "developer" else role
            ids.append(151644)
            ids.extend(self.tok.encode(role+"\n"+content,add_special_tokens=False).ids)
            ids.append(151645)
            ids.extend(self.tok.encode("\n",add_special_tokens=False).ids)
        ids.append(151644)
        ids.extend(self.tok.encode("assistant\n",add_special_tokens=False).ids)
        if len(ids)>=MAX_TOKENS:
            raise ValueError(f"Conversation plus output must fit {MAX_TOKENS} tokens")
        return ids,None

    def token_bytes(self, token):
        piece = self.tok.id_to_token(token) or ""
        return bytes(self.byte_map[c] for c in piece)

    def project(self, x, name):
        w = self.w
        y = mx.quantized_matmul(x,w[name+".weight"],w[name+".scales"],w[name+".biases"],
                                transpose=True,group_size=64,bits=4)
        bias = w.get(name+".bias")
        return y if bias is None else y+bias

    def logits(self, ids, cache):
        w = self.w
        c = self.cfg
        width = c["hidden_size"]
        heads = c["num_attention_heads"]
        dim = width // heads
        n = len(ids)
        idx = mx.array(ids)
        x = mx.dequantize(*(w["model.embed_tokens."+k][idx] for k in ("weight","scales","biases")),
                          group_size=64,bits=4)[None]
        for depth, block in enumerate(self.schedule):
            p = f"model.layers.{block}."
            u = mx.fast.rms_norm(x,w[p+"input_layernorm.weight"],c["rms_norm_eps"])
            q,k,v = [self.project(u,p+"self_attn."+s+"_proj").reshape(1,n,-1,dim).transpose(0,2,1,3)
                     for s in ("q","k","v")]
            prior = cache.get(depth)
            offset = prior[0].shape[2] if prior else 0
            q,k = [mx.fast.rope(t,dim,traditional=False,base=c["rope_theta"],scale=1.,offset=offset)
                   for t in (q,k)]
            if prior:
                k = mx.concatenate((prior[0],k),axis=2)
                v = mx.concatenate((prior[1],v),axis=2)
            cache[depth] = k,v
            a = mx.fast.scaled_dot_product_attention(q,k,v,scale=dim**-.5,mask="causal")
            x = x + self.project(a.transpose(0,2,1,3).reshape(1,n,width),p+"self_attn.o_proj")
            u = mx.fast.rms_norm(x,w[p+"post_attention_layernorm.weight"],c["rms_norm_eps"])
            g = self.project(u,p+"mlp.gate_proj")
            x = x + self.project((g*mx.sigmoid(g))*self.project(u,p+"mlp.up_proj"),p+"mlp.down_proj")
        out = mx.fast.rms_norm(x[:,-1],w["model.norm.weight"],c["rms_norm_eps"])
        return self.project(out,"lm_head")[0].astype(mx.float32)

    def generate(self, ids, spans, limit, temperature, seed):
        cache = {}
        rng = np.random.default_rng(seed)
        for _ in range(limit):
            scores = self.logits(ids,cache)
            if temperature:
                scores = scores + temperature*mx.array(rng.gumbel(size=scores.shape),mx.float32)
            token = int(scores.argmax().item())
            if token in (151643,151645):
                return
            yield token
            ids = [token]
