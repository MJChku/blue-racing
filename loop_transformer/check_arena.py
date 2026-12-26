"""Local, two-client room integration test. Use a separate temporary journal."""
import json, urllib.request, urllib.error, time, tempfile
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from arena import Arena
from race_server import Console
from long_memory import Journal

def main():
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),Console) as server:
        db=Path(tmp)/'test.sqlite'
        server.arena=Arena(Journal(db))
        Thread(target=server.serve_forever,daemon=True).start()
        def req(op,key='',**kw):
            body=json.dumps(dict(op=op,key=key,**kw)).encode()
            with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/arena',body,timeout=4) as r:
                return json.load(r)
        h=req('host',name='Alpha',external=True)
        b=req('join',code=h['room'],name='Beta',external=True)
        req('message',h['manager'],message='Keep the tyres cool')
        assert req('observe',h['agent'])['messages'][0]['text']=='Keep the tyres cool'
        assert not req('observe',b['agent'])['messages']
        try:req('start',b['manager'])
        except urllib.error.HTTPError as e:assert e.code==400
        else:raise AssertionError('non-host started')
        req('start',h['manager'])
        req('action',h['agent'],mode='Save fuel',reply='Understood',line=-2,pace=.65)
        req('action',b['agent'],mode='Push',line=2,pace=1)
        time.sleep(.3)
        a=req('state',h['manager'])
        q=req('state',b['manager'])
        assert 'Understood' in a['events'] and 'Understood' not in q['events']
        assert a['car']['mode']=='Save fuel' and q['car']['mode']=='Push'
        assert len(q['grid'])==len(a['grid'])==7 and q['clock']>=a['clock']>.2
        assert a['car']['s']>h['car']['s']
        req('action',b['agent'],controls={'steer':-.01,'throttle':.2,'brake':0})
        time.sleep(.08)
        direct=req('state',b['manager'])
        assert direct['car']['steering']<0 and direct['car']['gas']==.2
        print('Two drivers, shared clock, separate controls, separate radio: OK')
        room,driver,_=server.arena.access[h['manager']]
        room.incident(driver,'Off track')
        req('leave',h['manager'])
        server.arena=Arena(Journal(db))
        new=req('practice',name='Alpha',owner=h['owner'])
        assert 'T13' in new['car']['memory']
        assert any(x['text']=='Keep the tyres cool' for x in req('history',new['manager'])['history'])
        assert not any(x['text']=='Keep the tyres cool' for x in req('history',req('practice')['manager'])['history'])
        print('Journal persisted after reopening; incident caution retained; profiles separate: OK')
        server.shutdown()
if __name__=='__main__': main()
