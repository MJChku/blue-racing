"""Single-frame Qwen3.5 visual tower for 320 x 192 RGB cockpit images."""
import mlx.core as mx
import mlx.nn as nn
import numpy as np


class Camera:
    def __init__(self, checkpoint):
        self.w = {k.removeprefix("vision_tower."):v for k,v in
                  mx.load(str(checkpoint)).items() if k.startswith("vision_tower.")}
        mx.eval(self.w)

    def linear(self, x, key):
        return x @ self.w[key+".weight"].T + self.w[key+".bias"]

    def norm(self, x, key):
        return mx.fast.layer_norm(x, self.w[key+".weight"], self.w[key+".bias"], 1e-6)

    def __call__(self, image, passes=2):
        rgb = np.asarray(image.convert('RGB').resize((320,192)), np.float32) / 127.5 - 1
        h,w = 12,20
        patches = rgb.reshape(h,16,w,16,3).transpose(0,2,1,3,4)
        order = np.arange(h*w).reshape(h//2,2,w//2,2).transpose(0,2,1,3).flatten()
        patches = mx.array(patches.reshape(h*w,-1)[order], mx.bfloat16)
        embed = self.w["patch_embed.proj.weight"].sum(axis=1).reshape(1024,-1)
        x = patches @ embed.T + self.w["patch_embed.proj.bias"]
        coords = np.array(np.unravel_index(order,(h,w))).T
        grid = coords * (47 / np.array([h-1,w-1]))
        lo = np.floor(grid).astype(int)
        for dy,dx in [(0,0),(0,1),(1,0),(1,1)]:
            pos = lo + [dy,dx]
            weight = np.prod(1 - np.abs(grid-pos),axis=1)
            index = mx.array(np.minimum(pos,47) @ [48,1])
            x = x + self.w['pos_embed.weight'][index] * mx.array(weight[:,None],x.dtype)
        angle = (coords[:,:,None] * (10000.**(-np.arange(16)/16))).reshape(h*w,1,32)
        cosine,sine = mx.array(np.cos(angle)), mx.array(np.sin(angle))

        def rotate(t):
            a,b = mx.split(t,2,axis=-1)
            return mx.concatenate([a*cosine-b*sine,b*cosine+a*sine],-1).astype(t.dtype)

        base = x
        for visit in range(passes):
            if visit:
                rms=mx.sqrt(mx.mean(base.astype(mx.float32)**2,axis=-1,keepdims=True))
                x=base+(.12*rms*mx.fast.rms_norm(x,None,1e-6)).astype(base.dtype)
            for i in range(24):
                p = f"blocks.{i}."
                qkv = self.linear(self.norm(x,p+"norm1"),p+"attn.qkv")
                q,k,v = [t.reshape(-1,16,64) for t in mx.split(qkv,3,axis=-1)]
                args = [t.transpose(1,0,2)[None] for t in (rotate(q),rotate(k),v)]
                a = mx.fast.scaled_dot_product_attention(*args,scale=0.125)
                x = x + self.linear(a[0].transpose(1,0,2).reshape(-1,1024),p+"attn.proj")
                u = self.linear(self.norm(x,p+"norm2"),p+"mlp.linear_fc1")
                x = x + self.linear(nn.gelu_approx(u),p+"mlp.linear_fc2")
        x = self.norm(x,"merger.norm").reshape(-1,4096)
        return self.linear(nn.gelu(self.linear(x,"merger.linear_fc1")),"merger.linear_fc2")
