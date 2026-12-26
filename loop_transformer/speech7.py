"""Offline zero-decode-cache language diagnostic for the 7B racing checkpoint.

This deliberately recomputes the sequence. The live server uses the small
language model for longer responses.
"""
import sys
import mlx.core as mx
from loop7 import RadioLoop7,TARGET

def complete(model,text,limit=24):
    out=mx.load(str(TARGET/'vocab.safetensors'))
    ids=model.encode('<|im_start|>user\n'+text+'<|im_end|>\n<|im_start|>assistant\n')
    if len(ids)+limit>2048:raise ValueError('Input too long')
    generated=[]
    for _ in range(limit):
        h=model.hidden(ids,[None,None])
        scores=mx.quantized_matmul(h,*(out['lm_head.'+k] for k in ('weight','scales','biases')),
                                  transpose=True,group_size=64,bits=4)
        tok=int(mx.argmax(scores).item())
        if tok in (151643,151645):break
        generated.append(tok)
        ids.append(tok)
    return model.tokenizer.decode(generated)

if __name__=='__main__':print(complete(RadioLoop7(),' '.join(sys.argv[1:]) or 'Hi'))
