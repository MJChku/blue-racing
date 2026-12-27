"""Paired local decoder benchmark. No server, driver history or camera required."""
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import mlx.core as mx
import numpy as np
from race_inference import Driver
from race_model_host import configure_metal
from reply_decode import ReplyState
from radio_model import prompt


def check():
    configure_metal()
    model=Driver()
    model.cacheless=True
    stats=dict(stress=78,life=62,temp=89,tyreLaps=1.8,remaining=1.4,range=.9,speed=203,fuel=14.7)
    messages=[prompt(stats,'Push','Push',True,'order',''),
              prompt(stats,'Balanced','Why are you so stressed?',False,'stress',''),
              prompt(stats,'Balanced','',False,'status',''),
              'Translate into Chinese: Please watch the tyre temperatures.']
    for text in messages:
        ids,_=model.encode([dict(role='user',content=text)])
        state=ReplyState(model)
        context=ids[:]
        rates=[]
        matches=0
        errors=[]
        for step in range(13):
            start=monotonic()
            ref=np.asarray(model.logits(context,model.make_cache()))
            mid=monotonic()
            new=np.asarray(state.logits(context if not step else context[-1:]))
            end=monotonic()
            if step:
                rates.append((mid-start,end-mid))
            else:
                np.testing.assert_allclose(new,ref,rtol=1e-4,atol=.01)
            matches+=int(ref.argmax()==new.argmax())
            errors.append(np.linalg.norm(ref-new)/np.linalg.norm(ref))
            context.append(int(ref.argmax()))
            sizes=state.sizes()
            assert sizes['layer_input_bytes']==state.length*49152
            assert sizes['attention_kv_bytes']==0
            if not step:recurrent=sizes['recurrent_bytes']
            assert sizes['recurrent_bytes']==recurrent
        print('prompt',len(ids),'matching top tokens',matches,'/ 13','mean relative logit error',
              round(float(np.mean(errors)),5),'tokens/s old and new',np.round(1/np.mean(rates,axis=0),2),
              sizes,flush=True)
        assert matches>=10 and np.mean(errors)<.05
    model.incremental_text=True
    a=list(model.generate(ids,None,8,0,0))
    b=list(model.generate(ids,None,8,0,0))
    assert a==b and len(a)>0
    print('Repeatable independent replies',model.tokenizer.decode(a))

if __name__=='__main__':
    check()
