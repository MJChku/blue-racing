"""Full-stack, two-pass radio decision benchmark. The 7B model cannot see images."""
import sys,json,time,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer'
sys.path.insert(0,str(ROOT))
from tokenizers import Tokenizer
import mlx.core as mx
from mlx_lm.utils import load_model
from driver import orders
from race_server import Driver

class Radio7(Driver):
    def __init__(self):
        path=ROOT/'weights/donors/qwen25-7b'
        self.net,_=load_model(path)
        self.tokenizer=Tokenizer.from_file(str(path/'tokenizer.json'))

    def encode(self,messages):
        prompt=''.join('<|im_start|>'+m['role']+'\n'+m['content']+'<|im_end|>\n' for m in messages)
        return self.tokenizer.encode(prompt+'<|im_start|>assistant\n',add_special_tokens=False).ids,None

    def make_cache(self,passes=2):
        # A single-label classification needs no persistent KV.
        return passes

    def logits(self,ids,passes,visual=None):
        assert visual is None
        tokens=mx.array([ids])
        model=self.net.model
        base=model.embed_tokens(tokens)
        x=base
        for visit in range(passes):
            if visit:
                rms=mx.sqrt(mx.mean(base.astype(mx.float32)**2,axis=-1,keepdims=True))
                x=base+(.12*rms*mx.fast.rms_norm(h,None,1e-6)).astype(base.dtype)
            h=model(tokens,input_embeddings=x)
        return self.net.lm_head(h[:,-1])[0].astype(mx.float32)

def run(model):
    rows=[]
    model.strategy('Starting the race')
    for label,group in enumerate(orders):
        for msg in group:
            t=time.monotonic()
            p=model.strategy(msg)
            pred=int(p.argmax()) if max(p)>=1/3 else 5
            rows.append(dict(msg=msg,expected=label,predicted=pred,ms=round(1000*(time.monotonic()-t),1)))
    print(type(model).__name__,sum(r['expected']==r['predicted'] for r in rows),statistics.median(r['ms'] for r in rows))
    return rows

if __name__=='__main__':
    import gc
    results={'2B':run(Driver())}
    gc.collect()
    mx.clear_cache()
    results['7B']=run(Radio7())
    Path(__file__).with_name('seven.json').write_text(json.dumps(results,indent=2))
