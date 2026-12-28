"""Local room integration test over HTTP. Uses a temporary journal and garage."""
import argparse, json, time, tempfile
from contextlib import ExitStack
from agent_client import post, RoomError
from test_agent_races import transport
from pathlib import Path
from arena import Arena
from garage import Garage,OPS
from long_memory import Journal
from circuit import LENGTH
import pit, radio_model

def main(tcp=True):
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        db=Path(tmp)/'test.sqlite';home=Path(tmp)/'garage'
        def start():
            app=Arena(Journal(db),Garage(home))
            stack.callback(app.shutdown)
            url,_=stack.enter_context(transport(app,tcp))
            return app,url
        app,url=start()
        def req(op,key='',**kw):
            return post(url,dict(op=op,key=key,**kw))
        def refused(op,key,whole=False,**kw):
            try:req(op,key,**kw)
            except RoomError as e:return e.reason if whole else str(e)
            raise AssertionError(op+' was not refused')
        h=req('host',name='Alpha',external=True)
        b=req('join',code=h['room'],name='Beta',external=True)
        req('message',h['manager'],message='Keep the tyres cool')
        assert req('observe',h['agent'])['messages'][0]['text']=='Keep the tyres cool'
        assert not req('observe',b['agent'])['messages']
        refused('start',b['manager'])
        # Garage work by the agent changes the car that starts.
        book=json.loads(app.garage.parts);part=next((p for p in book['parts'] if p['id']=='steering_wheel'),None)
        assert part, "Steering wheel missing from catalogue"
        nut={f['id']:f for f in book['fasteners']}
        def tool(f,most=True):l=[x for x in book['tools'] if f['head'] in x['heads'] and f['size'] in x['sizes'] and (most or x['reads'] and x['maxTorque']>=f['torque'])];return (max if most else min)(l,key=lambda x:x['maxTorque'])['id']
        def crew(*ops):done=app.garage.request(dict(owner=b['owner'],ops=list(ops)),crew=OPS);assert not done.get('error'),done['error']     # the work itself is tested in test_mechanic.py
        out=[dict(op='turn',id=n,tool=tool(nut[n]),turns=-100) for n in part['fasteners']]+[dict(op='remove',id=part['id'])]
        look=req('garage',b['agent'],do=dict(op='hands',steps=[dict(do='look',at='rim.fl')]))['garage'];assert look['did'][0]['ok'],look
        assert 'by hand' in req('garage',b['agent'],do=out)['garage']['error']
        crew(*out)
        why=refused('start',h['manager']);assert 'cannot start' in why,why
        reason=refused('start',h['manager'],True);assert 'steering_wheel' in reason['parts'] and not reason['damaged'],reason
        crew(dict(op='fit',id=part['id']),*[dict(op='torque',id=n,tool=tool(nut[n],False),target=nut[n]['torque']) for n in part['fasteners']])
        refused('garage',b['agent'],do=dict(op='nonsense'))
        req('start',h['manager'])
        assert 'closed' in refused('garage',b['agent'],do=dict(op='fit',id='tub'))
        req('action',h['agent'],mode='Save fuel',reply='Understood',line=-2,pace=.65)
        req('action',b['agent'],mode='Push',line=2,pace=1)
        heard=[]                                # each answer hands over its radio messages once
        for _ in range(600):                    # on a busy computer the drivers are still trying their cars
            a=req('state',h['manager']);heard+=a['events']
            if a['state']=='racing' and a['clock']>.2:break
            assert a['state'] in('preparing','racing'),a['state'];time.sleep(.05)
        q=req('state',b['manager'])
        assert 'Understood' in heard and 'Understood' not in q['events']
        assert a['car']['mode']=='Save fuel' and q['car']['mode']=='Push'
        assert len(q['grid'])==len(a['grid'])==7 and q['clock']>=a['clock']>.2
        assert a['car']['s']>h['car']['s']
        assert all(len(c['pose'])==7 and len(c['wheels'])==28 for c in a['grid'])
        req('action',b['agent'],controls={'steer':-.01,'throttle':.2,'brake':0})
        for _ in range(30):                     # the wheel takes a moment to turn, longer on a busy computer
            time.sleep(.08);direct=req('state',b['manager'])
            if direct['car']['steering']<0:break
        assert direct['car']['steering']<0 and direct['car']['gas']==.2
        print('Two drivers, shared clock, separate controls, separate radio, garage lock: OK')
        req('action',b['agent'],mode='Drift',pit={'compound':'Soft','fuel':12})
        assert req('state',b['manager'])['car']['stop']['state']=='called'
        req('action',b['agent'],pit=False)
        assert req('state',b['manager'])['car']['stop'] is None
        refused('action',b['agent'],pit={'fuel':1e9})
        assert pit.parse('Box this lap, soft tyres and 20 litres')['compound']=='Soft'
        assert pit.parse('Box for wets')['compound']=='Wet' and pit.parse('Box, slicks please')['compound']=='Medium' and pit.check(dict(compound='Wet'))
        assert pit.parse('Stay out')=='cancel' and pit.parse('When should we pit?') is None and pit.parse('Push') is None
        room,driver,_=app.access[h['manager']]
        assert app.radio(room,driver,'Drift it') and driver.mode=='Drift'
        print('Pit calls and radio instructions: OK')
        with room.lock:room.incident(driver,'Off track')
        place=driver.note.split(' · ')[1]
        req('leave',h['manager'])
        app.shutdown()
        app,url=start()
        app.garage.request(dict(owner=h['owner'],op='reset'),crew=OPS)       # this part tests the journal, not the car
        new=req('practice',name='Alpha',owner=h['owner'])
        assert place in new['car']['memory']
        assert any(x['text']=='Keep the tyres cool' for x in req('history',new['manager'])['history'])
        assert not any(x['text']=='Keep the tyres cool' for x in req('history',req('practice')['manager'])['history'])
        print('Journal persisted after reopening; incident caution retained; profiles separate: OK')
        assert 'weather' not in new
        # Rain: the crew fits wets, the state and the model's text tell about it, and the garage gets its own tyres back.
        try:req('host',weather='Snow')
        except RoomError as e:assert 'Weather' in str(e)
        else:raise AssertionError('Snow was accepted')
        wet=req('practice',name='Alpha',owner=h['owner'],weather='Rain');sky=wet['weather'];room,driver,_=app.access[wet['manager']]
        assert sky['rain']>.3 and .3<sky['water']<1.2 and 'wet tyres' in sky['text'] and wet['car']['setup']['tyres']=='Wet',sky
        assert sky['text'] in radio_model.prompt(dict.fromkeys(('stress','life','temp','tyreLaps','remaining','fuel','range','speed'),1.),'Push','How is it?',False,'speed','',sky['text'])
        for _ in range(900):
            driver.last=time.monotonic();now=req('state',wet['manager'])     # a practice waits for its driver
            if now['state']=='racing' and now['clock']>.5:break
            time.sleep(.05)
        assert max(driver.depths)>0,'no water under the tyres'
        req('leave',wet['manager']);assert not any(v.get('variant')=='wet' for v in app.garage.car(h['owner']).save()['parts'].values())
        print('Rain, wet tyres and the way back to the garage: OK')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--memory',action='store_true')
    main(not parser.parse_args().memory)
