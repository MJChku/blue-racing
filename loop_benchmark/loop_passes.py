"""Paired generation tests for the same language weights, tokenizer and KV precision."""
import sys
import json
from pathlib import Path
from translation import cases,grade
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from full_loop import FullLoop
import mlx.core as mx

m = FullLoop()
result = {}
for length in [1, 16, 256, 1024, 2048]:
    cache = m.make_cache()
    for begin in range(0,length,128):
        states = m.forward([22]*min(128,length-begin),cache)
        mx.eval(states)
    size,fixed = m.memory(cache)
    print(length,size,fixed)
    assert size == length * 4992
    result.setdefault('memory',[]).append([length,size,fixed])
    del cache
for split in ('dev','test'):
    tests=list(cases(split))
    rows=[]
    for case in tests:
        ids,_=m.encode([dict(role='user',content=case['prompt'])])
        pair={}
        for n in (1,2):
            tokens=m.generate(ids,None,64,0,0,passes=n)
            reply=b''.join(map(m.token_bytes,tokens)).decode(errors='replace')
            pair[n]=dict(text=reply,status=grade(case,reply))
        rows.append(dict(case=case,predictions=pair))
    print(split,[sum(row['predictions'][n]['status']=='match' for row in rows) for n in (1,2)])
    result[split]=rows
    Path(__file__).with_name('full-loop.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
