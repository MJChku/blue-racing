"""Compare both pass counts using identical strategy messages and cockpit views."""
import sys,json
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from race_server import Driver, MODES
from full_loop import WEIGHTS
from camera_encoder import Camera

orders = [
    ['Balanced', 'Resume normal pace', 'Return to standard pace'],
    ['Push','Go faster','Pick up the pace'],
    ['Save fuel','Save gasoline please','Lift and coast to save gas'],
    ['Slow down','Take it easy','Back off'],
    ['Protect the tyres','Try to make those tires last.','Minimize tyre wear'],
    ['Tyre report','Stress check','How are you feeling?', 'Can we make it on this fuel?'],
]
if __name__=='__main__':
    model = Driver()
    results = {}
    for passes in [1,2]:
        log = []
        for label,group in enumerate(orders):
            for text in group:
                p=model.strategy(text,passes)
                log.append(dict(text=text,expected=label,predicted=int(p.argmax()) if max(p)>=1/3 else 5,probs=p.tolist()))
        def report(rows):
            print(passes,sum(x['expected']==x['predicted'] for x in rows),len(rows),
                  [(x['text'],x['predicted']) for x in rows if x['expected']!=x['predicted']],flush=True)
        report(log)
        results[passes]={'strategy':log}
        if len(sys.argv)>1:
            camera=Camera(WEIGHTS/'model.safetensors')
            root=Path(sys.argv[1])
            frames=[]
            for i,k in enumerate(json.loads((root/'samples.json').read_text())):
                p=model.direction(camera(Image.open(root/f'{i}.jpg'),passes),passes)
                label=1 if abs(k)<.002 else int(k>0)*2
                frames.append(dict(text=str(i),expected=label,predicted=int(np.sign(int(p.argmax())-2)+1),probs=p.tolist()))
            report(frames)
            results[passes]['camera']=frames
        Path(__file__).with_name('driver.json').write_text(json.dumps(results,indent=2))
