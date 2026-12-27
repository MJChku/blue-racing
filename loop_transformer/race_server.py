"""Local race console and multimodal driver, with the same two-pass model for chat."""
import base64
import io
import json
import math
import time
from pathlib import Path
from threading import Lock
from http.server import ThreadingHTTPServer

import mlx.core as mx
import numpy as np
from PIL import Image

from full_loop import FullLoop
from serve import Handler
from arena import Arena
from driver_policy import traffic
from camera7 import Racing7
import radio_model
from circuit import circuit,bend as circuit_bend,index as circuit_index
from private_weights import PrivateStore,BYTES
from road_head import direction, BENDS

WEB = Path(__file__).resolve().parent / "race"
FILES = {"/":("index.html","text/html"),"/race":("index.html","text/html"),
         "/style.css":("style.css","text/css"),"/race.js":("race.js","text/javascript"),
         "/scene.js":("scene.js","text/javascript"),
         "/view.js":("view.js","text/javascript"),"/track.js":("track.js","text/javascript")}
MIME = {".js":"text/javascript",".jpg":"image/jpeg",".webp":"image/webp",".woff2":"font/woff2",
        ".glb":"model/gltf-binary",".json":"application/json"}
# Only files present at startup are served, so a request path never reaches the file system.
FILES.update({"/assets/"+f.name:("assets/"+f.name,MIME.get(f.suffix,"application/octet-stream"))
              for f in sorted((WEB/"assets").iterdir()) if f.is_file() and not f.name.startswith(".")})
MODES = ["Balanced", "Push", "Save fuel", "Slow down", "Protect tyres"]
FIELDS = ("speed","fuel","remaining","life","temp","stress","lap","laps","range","grip","tyreLaps")


class Driver(FullLoop):
    version='qwen35-vision2-language2-v2'
    def scores(self, prompt, labels, visual=None, prefix="", passes=2):
        if visual is not None:
            prompt = "<|vision_start|>" + "<|image_pad|>"*len(visual) + "<|vision_end|>" + prompt
        ids,_ = self.encode([dict(role="user", content=prompt)])
        ids += self.tokenizer.encode(prefix, add_special_tokens=False).ids
        scores = self.logits(ids, self.make_cache(passes), visual)
        indices = [self.tokenizer.encode(s,add_special_tokens=False).ids for s in labels]
        if any(len(ids)!=1 for ids in indices):
            raise ValueError("Decision labels must be single tokens")
        return scores[mx.array([ids[0] for ids in indices])]

    def strategy(self, message, passes=2):
        labels = [' normal',' push',' save',' slow',' protect',' report']
        def score(text):
            prompt = ('Classify the intent of this radio message to a racing driver. Choose one action: '
                      'normal (balanced pace), push (go faster), save (save fuel), slow (slow down, ease off), '
                      'protect (preserve tires), report (answer questions, give information).\nMessage: "'+text+'"')
            return self.scores(prompt, labels, prefix="Action:", passes=passes)
        # Subtract the model's preference for each label in the absence of a message.
        if not hasattr(self,'priors'):
            self.priors={}
        if passes not in self.priors:
            self.priors[passes]=score('...')
            mx.eval(self.priors[passes])
        return np.asarray(mx.softmax(score(message)-self.priors[passes]))

    direction = direction

    def decide(self, data, apply_strategy=None, apply_turn=None, learning=None):
        result=dict(driver='loop7-radio',vision_blocks=48,language_blocks=56)
        message=str(data.get('message','')).strip()[:320]
        mode=MODES.index(data['mode'])
        changed=False
        if data.get('radio') and message:
            started=time.monotonic()
            scores=self.racer.strategy(message)
            choice=int(scores.argmax())
            if choice<len(MODES) and scores[choice]>=1/3:
                mode=choice
                changed=True
                if apply_strategy:apply_strategy(MODES[mode])
            result.update(strategy_ms=round((time.monotonic()-started)*1000,1),strategy_probs=scores.tolist())
        camera_start=time.monotonic()
        from camera_encoder import Camera
        if not hasattr(self,"camera"):
            from full_loop import WEIGHTS
            self.camera=Camera(WEIGHTS/"model.safetensors")
        with Image.open(io.BytesIO(base64.b64decode(data['image'], validate=True))) as frame:
            if frame.size != (320,192):
                raise ValueError("Camera must be 320 by 192")
            visual=self.camera(frame)
        step=self.personal.begin(*learning) if learning else None
        road=self.racer.road(visual,step)
        if step is not None:
            step.finish(road,lambda past:int(np.argmin(abs(BENDS-circuit_bend[circuit_index(past)]))))
            result.update(weight_updates=step.w.version,private_bytes=BYTES,kv_bytes=0)
        result.update(camera_ms=round((time.monotonic()-camera_start)*1000,1),
                      road=road.tolist(),curvature=float(road@BENDS))
        if apply_turn:apply_turn(result['curvature'])
        if not data.get("radio"):
            return result
        stats={key:round(float(data['telemetry'][key]),1) for key in FIELDS}
        if not all(math.isfinite(x) for x in stats.values()):
            raise ValueError("Invalid telemetry")
        result["mode"]=MODES[mode]
        field='order' if changed else radio_model.topic(self,message)
        result["field"]=field
        context=radio_model.prompt(stats,MODES[mode],message,changed,field,data.get("recall",""))
        result['reply']=self.respond(context)
        return result

    def respond(self,context):
        ids,_=self.encode([dict(role="user",content=context)])
        out=bytearray()
        for token in self.generate(ids,None,64,0,0):
            out.extend(self.token_bytes(token))
            if out.endswith((b'.',b'!',b'?',b'\n')) and len(out)>5 and not out[-2:-1].isdigit():
                break
        return out.decode(errors="replace").strip()


class LiveDriver(Driver):
    cacheless=True
    version='fixed2-private-v1'
    def __init__(self,store=None):
        super().__init__()
        self.racer=Racing7()
        self.personal=store or PrivateStore()

    def strategy(self,message,passes=2):
        return self.racer.strategy(message)

class Console(Handler):
    max_body=32*1024*1024
    def log_request(self,code='-',size='-'):
        if isinstance(code,int) and code>=500:super().log_request(code,size)

    def do_GET(self):
        path=self.path.partition("?")[0]
        if path=="/driver":
            if self.local():
                self.reply(200,dict(steering="loop7-radio",strategy="loop7-radio",
                    vision="qwen35-2b",speech=self.server.model.id,vision_visits=2,language_visits=2,
                    vision_layers=24,language_layers=28,private_weight_bytes=BYTES,
                    attention_cache=False,online_update="delayed-delta-v1",prefix_bytes=self.server.model.racer.prefix_bytes))
            return
        if path=="/circuit":
            if self.local():self.reply(200,circuit())
            return
        if path not in FILES:
            return super().do_GET()
        if not self.local():
            return
        name,mime=FILES[path]
        body=(WEB/name).read_bytes()
        self.send_response(200)
        text=mime.startswith("text/")
        self.send_header("Content-Type",mime+("; charset=utf-8" if text else ""))
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","max-age=3600" if path.startswith("/assets/") else "no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path not in ('/drive','/arena'):
            return super().do_POST()
        if not self.local():
            return
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0 < length <= 500000:
                raise ValueError("Invalid frame size")
            data=json.loads(self.rfile.read(length))
            arena=self.server.arena
            if self.path=='/arena':
                snapshot=arena.request(data)
                if data.get('op')=='state':
                    with arena.lock:
                        room,a,_=arena.session(data)
                        if not a.external and room.t>=getattr(a,'next_plan',0):
                            a.pace=traffic(room,a)
                            a.next_plan=room.t+.15
                return self.reply(200,snapshot)
            start=time.monotonic()
            with arena.lock:
                room,a,agent=arena.session(data)
                if agent or a.external:
                    raise ValueError("Only the built-in agent can request inference")
                msg=str(data.get('message','')).strip()[:320]
                if msg: room.log(a,'manager',msg)
                data['mode']=a.mode
                learning=(a.owner,room.race,a.s,room.t) if (
                    not a.pause and a.finish is None and room.run=='racing') else None
                data['telemetry']=dict(speed=a.v*3.6,fuel=a.fuel,remaining=2-a.s/20832,life=a.life,
                    temp=a.temp,stress=a.stress,lap=1+int(a.s//20832),laps=2,grip=1,
                    tyreLaps=max(0,(a.life-20)/a.loss),range=a.fuel/a.use)
                if data.get('radio'):
                    data['recall']=arena.journal.recall(a.owner,room.race,msg)
            def apply_strategy(mode):
                with arena.lock:
                    room.tick(time.monotonic())
                    a.mode=mode
            def apply_turn(bend):
                with arena.lock:
                    room.tick(time.monotonic())
                    a.turn=bend
                    a.last=time.monotonic()
            with self.server.inference:
                result=self.server.model.decide(data,apply_strategy,apply_turn,learning)
            with arena.lock:
                if result.get('reply'):room.log(a,'driver',result['reply'])
            result['ms']=round((time.monotonic()-start)*1000)
            self.reply(200,result)
        except (KeyError,ValueError,TypeError,OSError,AttributeError) as exc:
            self.error(400,str(exc))

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",8081),Console) as http:
        mx.set_cache_limit(64*1024*1024)
        http.arena=Arena()
        http.inference=Lock()
        http.model=LiveDriver()
        http.created=int(time.time())
        print("Race console http://127.0.0.1:8081/   Chat http://127.0.0.1:8081/v1",flush=True)
        http.serve_forever()
