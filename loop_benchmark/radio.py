"""Probe radio generation, including irrelevant old telemetry and high workload."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from race_server import Driver
import radio_model as radio
model=Driver()
rows=[]
for msg in ['Stress check','How are you feeling?', 'Tyre report', 'Can we make it on this fuel?', 'Where did you make mistakes in the last race?', 'Push','Save fuel']:
    stats=dict(stress=78,life=62,temp=89,tyreLaps=1.8,remaining=1.4,range=.9,speed=203,fuel=14.7)
    p=model.strategy(msg)
    changed=p.argmax()<5 and p.max()>=1/3
    field='order' if changed else radio.topic(model,msg)
    context=radio.prompt(stats,msg if changed else 'Balanced',msg,changed,field,'T13: off track, stress 25%')
    text=model.respond(context)
    print(msg,field,text)
    rows.append(dict(msg=msg,field=field,reply=text))
Path(__file__).with_name("radio.json").write_text(json.dumps(rows,indent=2))
