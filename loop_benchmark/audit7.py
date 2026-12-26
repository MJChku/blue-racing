"""Audit the saved 7B parameters and trace actual transformer block invocations."""
import sys,json,struct
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from loop7 import RadioLoop7,DONOR,TARGET,mx

def row(path,name):
    with path.open('rb') as f:
        size=struct.unpack('<Q',f.read(8))[0]
        info=json.loads(f.read(size))[name]
        lo,hi=info['data_offsets']
        f.seek(8+size+lo)
        data=f.read(hi-lo)
    if info['dtype']=='BF16':
        return (np.frombuffer(data,'<u2').astype('<u4')<<16).view('<f4')
    return np.frombuffer(data,{'F16':'<f2','F32':'<f4'}[info['dtype']]).astype('f')

def verify(model):
    gate=row(TARGET/'model.safetensors','loop.feedback')
    gain=row(DONOR/'model.safetensors','model.norm.weight')
    expected=.12*(.8+.2*np.clip(gain/np.abs(gain).mean(),.25,2.))
    assert len(gate)==3584 and np.max(abs(gate-expected))<.001 and np.std(gate)>0
    np.testing.assert_allclose(gate,np.asarray(model.gate.astype(mx.float32)),rtol=0,atol=0)
    assert model.head.shape==(6,3584)
    indices={id(layer):i for i,layer in enumerate(model.stack.layers)}
    visits=[]
    inputs=[]
    cls=type(model.stack.layers[0])
    call=cls.__call__
    def trace(layer,x,*args,**kwargs):
        ix=indices[id(layer)]
        visits.append(ix)
        if ix==0:inputs.append(x)
        return call(layer,x,*args,**kwargs)
    tokens=model.encode("Report current tyre condition before the next corner.")
    with patch.object(cls,'__call__',trace):
        logits=model.forward(tokens,[None,None])
        mx.eval(logits)
    assert visits==list(range(28))*2
    x,y=[np.asarray(a.astype(mx.float32)) for a in inputs]
    frac=float(np.linalg.norm(y-x)/np.linalg.norm(x))
    assert .01<frac<.3
    # Ablate the gate for this test only. Both visits still execute.
    saved=model.gate
    try:
        model.gate=mx.zeros_like(saved)
        ablated=model.forward(tokens,[None,None])
        diff=float(mx.max(mx.abs(logits-ablated)).item())
    finally:
        model.gate=saved
    assert diff>0
    return dict(block_visits=visits,unique_blocks=len(indices),gate_channels=len(gate),
        gate_min=float(gate.min()),gate_max=float(gate.max()),action_head_shape=list(model.head.shape),
        relative_second_input_change=frac,max_logit_change_when_gate_removed=diff,
        fixed_strategy_prefix_bytes=model.prefix_bytes)
if __name__=='__main__':
    report=verify(RadioLoop7())
    print(report,flush=True)
    Path(__file__).with_suffix('.json').write_text(json.dumps(report,indent=2))
