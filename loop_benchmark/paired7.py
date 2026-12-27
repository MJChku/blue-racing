"""One versus two passes on previously unused radio instructions. Does not change weights."""
import sys, time, statistics, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"loop_transformer"))
from loop7 import RadioLoop7, mx, np, LABELS, PROMPT, SUFFIX


orders=[
 ['Settle back into your usual rhythm.', 'Cancel the attack and run the standard pace.', 'Back to neutral race pace.', 'Resume our regular race plan.'],
 ['Go on the offensive now.', 'I need a quicker lap from you.', 'Close the gap as fast as possible.', 'Give me everything down the straight.'],
 ['Stretch the tank until the flag.', 'Cut petrol consumption.', 'Use less gas on this stint.', 'We need to burn less fuel now.'],
 ['Reduce your speed entering the next sector.', 'Ease up for a while.', 'Drop your speed by twenty percent.', 'Bring the pace down a notch.'],
 ['Keep the rubber alive.', 'Preserve the fronts for the last lap.', 'Look after your tires through the corners.', 'Minimise degradation on the rears.'],
 ['What is your stress level right now?', 'How much petrol is left in the tank?', 'Is the front left tyre still good?', 'What speed are you doing?']
]
def measure():
    mx.set_cache_limit(64*1024*1024)
    m=RadioLoop7()
    def logits(text,n):
        enc=m.encode(PROMPT+text+SUFFIX)
        assert enc[:len(m.prefix)]==m.prefix
        ids=enc
        if n==2:return m.forward(ids)
        tokens=mx.array([ids])
        h=m.stack(tokens,input_embeddings=m.stack.embed_tokens(tokens))
        return (h[0,-1:]@m.head.T)[0].astype(mx.float32)
    priors={n:logits('...',n) for n in (1,2)}
    mx.eval(*priors.values())
    rows=[]
    for label,group in enumerate(orders):
        for text in group:
            item=dict(message=text,expected=LABELS[label].strip())
            for n in ([1,2] if len(rows)%2==0 else [2,1]):
                t=time.monotonic()
                p=np.asarray(mx.softmax(logits(text,n)-priors[n]))
                pred=int(p.argmax()) if p.max()>=1/3 else 5
                item[n]=dict(predicted=LABELS[pred].strip(),ms=round((time.monotonic()-t)*1000,1),correct=label==pred)
            rows.append(item)
    for n in (1,2):print(n,sum(r[n]['correct'] for r in rows),statistics.median(r[n]['ms'] for r in rows))
    print([(r['message'],r[1]['predicted'],r[2]['predicted']) for r in rows if r[1]['predicted']!=r[2]['predicted']])
    Path(__file__).with_suffix('.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__': measure()
