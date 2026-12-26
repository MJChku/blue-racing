"""28-block Qwen2.5 transfer for low-latency, two-pass race strategy inference."""
import json, shutil
from pathlib import Path
from copy import copy
import numpy as np
import mlx.core as mx
import mlx.nn as nn
from mlx_lm.models.qwen2 import Qwen2Model, ModelArgs
from mlx_lm.models.cache import ConcatenateKVCache
from tokenizers import Tokenizer

ROOT=Path(__file__).parent/'weights'
DONOR=ROOT/'donors/qwen25-7b'
TARGET=ROOT/'loop7-radio'
LABELS=[' normal',' push',' save',' slow',' protect',' report']
PROMPT=('<|im_start|>user\nClassify the intent of this radio message to a racing driver. Choose one action: '
        'normal (balanced pace), push (go faster), save (save fuel), slow (slow down, ease off), '
        'protect (preserve tires), report (questions, driver status checks, condition updates).\nMessage: "')
SUFFIX='"<|im_end|>\n<|im_start|>assistant\nAction:'

def build():
    TARGET.mkdir(parents=True,exist_ok=True)
    w=mx.load(str(DONOR/'model.safetensors'))
    cfg=json.loads((DONOR/'config.json').read_text())
    assert cfg['num_hidden_layers']==28 and cfg['hidden_size']==3584
    tok=Tokenizer.from_file(str(DONOR/'tokenizer.json'))
    tokens=[tok.encode(x,add_special_tokens=False).ids for x in LABELS]
    assert all(len(x)==1 for x in tokens)
    ids=mx.array([row[0] for row in tokens])
    state={k[6:]:v for k,v in w.items() if k.startswith('model.')}
    readout=mx.dequantize(*(w['lm_head.'+k][ids] for k in ('weight','scales','biases')),group_size=64,bits=4)
    # Transfer per-channel final normalization scales into a diagonal recurrence.
    gain=state['norm.weight'].astype(mx.float32)
    gain=mx.clip(gain/mx.mean(mx.abs(gain)),.25,2.)
    state['loop.feedback']=(.12*(.8+.2*gain)).astype(readout.dtype)
    state['loop.action']=readout
    cfg.update(source='mlx-community/Qwen2.5-7B-Instruct-4bit',revision='c26a38f6a37d0a51b4e9a1eb3026530fa35d9fed',
               labels=LABELS,visits=2,feedback='RMS channel gate',version='radio7-v1')
    mx.save_safetensors(str(TARGET/'model.safetensors'),state)
    save_vocab(w)
    shutil.copyfile(DONOR/'tokenizer.json',TARGET/'tokenizer.json')
    (TARGET/'loop.json').write_text(json.dumps(cfg,indent=2))
    print('Saved',TARGET,len(state),'tensors',flush=True)

def save_vocab(weights):
    mx.save_safetensors(str(TARGET/'vocab.safetensors'),
        {k:v for k,v in weights.items() if k.startswith('lm_head.')})

class RadioLoop7:
    def __init__(self):
        cfg=json.loads((TARGET/'loop.json').read_text())
        self.stack=Qwen2Model(ModelArgs.from_dict(cfg))
        nn.quantize(self.stack,group_size=64,bits=4)
        state=mx.load(str(TARGET/'model.safetensors'))
        self.gate=state.pop('loop.feedback')
        self.head=state.pop('loop.action')
        self.stack.load_weights(list(state.items()),strict=True)
        self.stack.eval()
        self.tokenizer=Tokenizer.from_file(str(TARGET/'tokenizer.json'))
        assert len(self.stack.layers)==28 and cfg['visits']==2 and cfg['labels']==LABELS
        self.prefix=self.encode(PROMPT)
        self.cache=[[ConcatenateKVCache() for _ in self.stack.layers] for _ in range(2)]
        self.forward(self.prefix,self.cache)
        mx.eval([entry.state for visit in self.cache for entry in visit])
        self.prefix_bytes=sum(entry.nbytes for visit in self.cache for entry in visit)
        self.prior=self.raw('...')
        mx.eval(self.prior)

    def encode(self,text):
        return self.tokenizer.encode(text,add_special_tokens=False).ids

    def hidden(self,ids,cache):
        tokens=mx.array([ids])
        base=self.stack.embed_tokens(tokens)
        h=self.stack(tokens,cache=cache[0],input_embeddings=base)
        rms=mx.sqrt(mx.mean(base.astype(mx.float32)**2,axis=-1,keepdims=True))
        feedback=mx.fast.rms_norm(h,self.gate,1e-6)
        x=base+(rms*feedback).astype(base.dtype)
        h=self.stack(tokens,cache=cache[1],input_embeddings=x)
        return h[0,-1:]

    def forward(self,ids,cache):
        return (self.hidden(ids,cache)@self.head.T)[0].astype(mx.float32)

    def raw(self,text):
        # Only reuse identical instruction tokens. Respect merges across the
        # prompt boundary and discard all per-message keys/values after scoring.
        enc=self.encode(PROMPT+text+SUFFIX)
        start=len(self.prefix)
        if enc[:start]!=self.prefix:
            start=next((i for i,(a,b) in enumerate(zip(enc,self.prefix)) if a!=b),0)
        cache=[[copy(entry) for entry in visit] for visit in self.cache]
        if start<len(self.prefix):
            for visit in cache:
                for entry in visit:entry.state=tuple(x[:,:,:start,:] for x in entry.state)
        return self.forward(enc[start:],cache)

    def strategy(self,text):
        return np.asarray(mx.softmax(self.raw(text)-self.prior))

if __name__=='__main__':build()
