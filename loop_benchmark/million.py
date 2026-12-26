from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from full_loop import FullLoop
from long_memory import compact
import mlx.core as mx
m=FullLoop()
history=[dict(role='user',content='Our pit identifier is Indigo.'+' race'*500000),
         dict(role='assistant',content=' lap'*500000),
         dict(role='user',content='What was our pit identifier?')]
kept,total=compact(history,m.tokenizer)
ids,_=m.encode(kept)
c=m.make_cache()
x=m.forward(ids,c)
mx.eval(x)
kv,fixed=m.memory(c)
print(total,len(ids),kv,fixed)
assert total>=1_000_000 and kv+fixed<=1_000_000_000 and 'Indigo' in str(kept)
print(b''.join(map(m.token_bytes,m.generate(ids,None,30,0,0))).decode())
