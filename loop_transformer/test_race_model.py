"""Exercise the real driver, radio, private learning and HTTP boundary without the checkpoints."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch
import zlib

import numpy as np
from race_model_host import ModelHost


def checkpoint_double():
    # Only the spawned process gets the substitute numerical backend and weights.
    def module(name,**values):
        m=types.ModuleType(name)
        m.__dict__.update(values)
        sys.modules[name]=m
        return m
    mx=module('mlx.core',eval=lambda *xs:None,pad=np.pad,zeros=np.zeros,int32=np.int32,float32=np.float32,
              array=np.array,concatenate=np.concatenate,argmax=np.argmax,sqrt=np.sqrt,mean=np.mean,
              softmax=lambda x:np.exp(x-x.max())/np.exp(x-x.max()).sum(),
              fast=types.SimpleNamespace(rms_norm=lambda x,w,eps:x/np.sqrt(np.mean(x*x,axis=-1,keepdims=True)+eps)))
    nn=module('mlx.nn')
    module('mlx',core=mx,nn=nn)
    module('mlx_lm');module('mlx_lm.models')
    module('mlx_lm.models.cache',QuantizedKVCache=object,KVCache=object)
    module('mlx_lm.models.qwen2',Qwen2Model=object,ModelArgs=object)
    module('mlx_lm.utils',load_model=None);module('tokenizers',Tokenizer=object)

    # The external host only requires NumPy. Exercise Pillow itself whenever installed.
    try:from PIL import Image
    except ImportError:
        class Frame:
            def __init__(self,stream):
                raw=stream.read()
                assert raw.startswith(b'\x89PNG')
                self.size=struct.unpack('>II',raw[16:24])
            def __enter__(self):return self
            def __exit__(self,*exc):pass
        module('PIL',Image=types.SimpleNamespace(open=Frame))

    class Camera:
        def __init__(self,checkpoint):assert checkpoint.name=='model.safetensors'
        def __call__(self,frame,passes=2):
            assert frame.size==(320,192) and passes==2
            return np.arange(60*2048,dtype=np.float32).reshape(60,2048)/100000.
    module('camera_encoder',Camera=Camera)
    from full_loop import FullLoop
    from camera7 import Racing7
    from loop7 import LABELS
    from race_inference import LiveDriver
    import radio_model

    class Tokenizer:
        def __init__(self):self.text={}
        def encode(self,text,add_special_tokens):
            assert not add_special_tokens
            pool=radio_model.LABELS+['Field:']
            token=pool.index(text)+1 if text in pool else len(self.text)+100
            self.text[token]=text
            return types.SimpleNamespace(ids=[token])
        def id_to_token(self,token):return self.text[token]

    def speech_init(self):
        self.tokenizer=Tokenizer()
        self.byte_map={chr(i):i for i in range(128)}
        self.stop={0}

    def logits(self,ids,cache,visual=None):
        assert cache==[None,None] and visual is None
        scores=np.zeros(2048,np.float32)
        prompt=self.tokenizer.text[ids[0]]
        if self.tokenizer.text[ids[-1]]=='Field:':
            if 'Engineer: "fuel' in prompt:scores[radio_model.LABELS.index(' fuel')+1]=10
        else:
            if 'Manager: fuel' in prompt:
                assert 'litres' in prompt and ('rain' in prompt.lower() or 'wet' in prompt.lower()),prompt
            self.tokenizer.text[2000]='Copy that.'
            scores[0 if ids[-1]==2000 else 2000]=10
        return scores

    class Stack:
        def embed_tokens(self,ids):
            embedding=np.zeros((*ids.shape,3584),np.float32)
            embedding[0,-1,ids[0,-1]]=1.
            return embedding
        def __call__(self,ids,input_embeddings):
            assert ids.ndim==2 and ids.shape[0]==1
            assert input_embeddings.shape==(*ids.shape,3584)
            if ids.shape[1]==8:assert np.all(ids==0)  # eight pooled image tokens
            return input_embeddings+.03125

    def action_tokens(text,add_special_tokens):
        assert not add_special_tokens and text.endswith('Action:')
        action=' push' if 'Message: "push' in text else ' report'
        return types.SimpleNamespace(ids=[0,LABELS.index(action)])

    def road_init(self):
        self.prefix_bytes=0
        self.head=np.eye(6,3584,dtype=np.float32)*10
        self.tokenizer=types.SimpleNamespace(encode=action_tokens)
        self.gate=np.ones(3584,np.float32)
        self.stack=Stack()
        self.center=np.zeros(8*(2048+3584),np.float32)
        self.projection=np.zeros((5,len(self.center)),np.float32)
        self.projection[4]=.005  # a nonzero bend reveals whether the callback reached the car
        self.prior=np.zeros(6,np.float32)
    FullLoop.__init__=speech_init
    FullLoop.logits=logits
    Racing7.__init__=road_init
    class BusyDriver(LiveDriver):
        incremental_text=False  # test double replaces logits, has no neural layers
        def decide(self,data,*args):
            if data['message']=='hold interpreter':
                # An extension that retains the worker GIL cannot stop the room.
                marker=Path(os.environ['RACE_DATA_HOME'])/'busy'
                old=sys.getswitchinterval();sys.setswitchinterval(1)
                try:
                    marker.touch()
                    until=time.monotonic()+.5
                    while time.monotonic()<until:pass
                finally:
                    sys.setswitchinterval(old);marker.unlink()
            return super().decide(data,*args)
    import race_inference
    from race_model_host import load
    race_inference.LiveDriver=BusyDriver
    mx.metal=types.SimpleNamespace(is_available=lambda:True)
    limits=[]
    mx.set_cache_limit=limits.append
    mx.device_info=lambda:dict(memory_size=16<<30,max_recommended_working_set_size=12<<30)
    mx.set_wired_limit=lambda n:None
    driver=load()
    assert limits==[64*1024*1024]
    return driver


def image(width=320):
    def chunk(tag,body):
        return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body))
    raw=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,192,8,2,0,0,0))
    return base64.b64encode(raw+chunk(b'IDAT',zlib.compress(bytes(192*(1+3*width))))+chunk(b'IEND',b'')).decode()


def request(host,path,data=None):
    from race_server import Console
    h=object.__new__(Console)
    h.server=host;h.path=path;h.request_version='HTTP/1.1';h.log_request=lambda *args:None
    raw=json.dumps(data).encode()
    h.headers=http.client.HTTPMessage()
    for k,v in [('Host','127.0.0.1:8081'),('Content-Length',str(len(raw))),('Content-Type','application/json')]:h.headers[k]=v
    h.rfile=io.BytesIO(raw);h.wfile=io.BytesIO()
    (h.do_GET if data is None else h.do_POST)()
    header,body=h.wfile.getvalue().split(b'\r\n\r\n',1)
    assert header.split()[1]==b'200',(header,body)
    if path=='/radio':return [json.loads(line) for line in body.splitlines()]
    return json.loads(body)


class BuiltIn(unittest.TestCase):
    def test_local_model(self):
        import arena
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,RACE_DATA_HOME=tmp):
            game=arena.Arena(garage=arena.Garage(Path(tmp)/'garage'),realtime=True)
            host=types.SimpleNamespace(server_port=8081,release='test',arena=game,model=None,model_lock=threading.Lock(),
                                       inference=threading.Lock(),created=0)
            try:
                with patch('race_server.ModelHost',side_effect=lambda **kw:ModelHost(checkpoint_double,**kw)) as load:
                    with ThreadPoolExecutor(2) as clients:
                        loads=[clients.submit(request,host,'/driver') for _ in range(2)]
                        self.assertEqual([job.result()['prefix_bytes'] for job in loads],[0,0])
                    self.assertEqual(load.call_count,1)
                self.assertNotEqual(os.getpid(),host.model.process.pid)
                session=game.request(dict(op='practice',external=False,weather='Rain'))
                key=session['manager']
                room,car,_=game.session(dict(key=key))
                deadline=time.monotonic()+60
                while game.request(dict(op='state',key=key))['state']!='racing':
                    self.assertLess(time.monotonic(),deadline,'Drivers still preparing')
                    time.sleep(.05)
                self.assertEqual(len(room.cars),6)
                def drive(message='',**kwargs):
                    return request(host,'/drive',dict(dict(key=key,message=message,radio=bool(message),image=image()),**kwargs))
                first=drive()
                self.assertEqual((len(first['road']),first['vision_blocks'],first['language_blocks']),(5,48,56))
                self.assertAlmostEqual(sum(first['road']),1,places=6)
                self.assertEqual(first['kv_bytes'],0)
                self.assertGreater(first['curvature'],.001)
                self.assertAlmostEqual(car.turn,first['curvature'])
                marker=Path(tmp)/'busy'
                args=dict(model=host.model.id,messages=[dict(role='user',content='Hello')],max_tokens=2)
                with ThreadPoolExecutor(2) as client:
                    radio=client.submit(drive,'hold interpreter')
                    deadline=time.monotonic()+15
                    while not marker.is_file():
                        if radio.done():self.fail(f'Missed the busy interval: {radio.result()}')
                        self.assertLess(time.monotonic(),deadline)
                        time.sleep(.005)
                    chat=client.submit(request,host,'/v1/chat/completions',args)
                    samples=[]
                    while marker.is_file():
                        samples.append(game.request(dict(op='state',key=key))['clock'])
                        time.sleep(.015)
                    radio.result(timeout=15)
                    self.assertEqual(chat.result(timeout=15)['choices'][0]['message']['content'],'Copy that.')
                elapsed=samples[-1]-samples[0]
                self.assertGreater(elapsed,.25)
                print(f'Six cars advanced {elapsed:.3f} s during a 0.5 s worker GIL hold; {len(samples)} manager reads.')
                self.assertGreater(drive()['weight_updates'],0)
                self.assertEqual(drive('push now')['mode'],'Push')
                self.assertEqual(drive('fuel please')['field'],'fuel')
                stamp=car.last
                events=request(host,'/radio',dict(key=key,message='fuel please'))
                self.assertTrue(events[0]['accepted'] and events[-1]['done'])
                self.assertEqual(events[-1]['field'],'fuel')
                self.assertEqual(''.join(e.get('delta','') for e in events),'Copy that.')
                self.assertEqual(car.last,stamp)
                with closing(host.model.radio(dict(mode='Balanced',message='push now'))) as stream:
                    next(stream)
                    self.assertEqual(len(drive()['road']),5)
                self.assertEqual(request(host,'/radio',dict(key=key,message='push now'))[-1]['mode'],'Push')
                pit=drive('box this lap')
                self.assertIn('Box',pit['reply'])
                self.assertEqual(car.stop['state'],'called')
                self.assertEqual(drive('drift it')['mode'],'Drift')
                self.assertEqual(drive('fuel please')['mode'],'Drift')
                game.request(dict(op='pause',key=key,paused=True))
                room.live.submit(lambda _:setattr(car,'turn',.001))
                self.assertNotIn('weight_updates',drive('fuel please'))
                self.assertEqual(car.turn,.001)
                room.live.submit(lambda _:setattr(car,'finish',room.t))
                game.request(dict(op='pause',key=key,paused=False))
                self.assertNotIn('weight_updates',drive('push now'))
                self.assertEqual(car.turn,.001)
                self.assertEqual(car.mode,'Drift')
                self.assertEqual(request(host,'/v1/models')['data'][0]['id'],host.model.id)
                with closing(host.model.generate([host.model.encode(args['messages'])[0][0]],None,2,0,0)) as stream:
                    self.assertEqual(next(stream),b'Copy that.')
                self.assertEqual(drive('fuel please')['reply'],'Copy that.')
                with self.assertRaises(AssertionError) as bad:drive(image=image(319))
                self.assertIn('320',str(bad.exception))
            finally:
                game.shutdown()
                if host.model is not None:
                    host.model.close()
                    self.assertFalse(host.model.process.is_alive())


if __name__=='__main__':unittest.main()
