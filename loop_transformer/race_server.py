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
from circuit import circuit
from road_head import direction, BENDS

WEB = Path(__file__).resolve().parent / "race"
FILES = {"/":("index.html","text/html"),"/race":("index.html","text/html"),
         "/style.css":("style.css","text/css"),"/race.js":("race.js","text/javascript"),
         "/scene.js":("scene.js","text/javascript")}
MODES = ["Balanced", "Push", "Save fuel", "Slow down", "Protect tyres"]
FIELDS = ("speed","fuel","remaining","life","temp","stress","lap","laps","range","grip","tyreLaps")


def radio_prompt(stats, mode, message, changed):
    if changed:
        return ("In a motorsport video game you are the driver. The pit wall has just changed "
                f"your driving strategy to '{mode}'. Confirm the new strategy over team radio "
                "in one short first-person sentence. No quotes or stage directions.")
    return ("You are the driver in a motorsport video game. Answer the team manager's question "
            "in one short sentence using the relevant dashboard facts. Speak in first person.\n"
            f"Tyre life {stats['life']:.0f}% at {stats['temp']:.0f}°C. Tyre projection: "
            f"{'sufficient to finish' if stats['tyreLaps']>=stats['remaining'] else 'short of the finish'}. "
            f"Stress {stats['stress']:.0f}%. Fuel {stats['fuel']} litres, "
            f"{'enough' if stats['range']>=stats['remaining'] else 'insufficient'} to finish. "
            f"Speed {stats['speed']:.0f} km/h. Current strategy: {mode}.\n"
            "Team manager: "+(message or "How stressed are you and will your tyres last?"))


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

    def decide(self, data):
        from camera_encoder import Camera
        if not hasattr(self,"camera"):
            from full_loop import WEIGHTS
            self.camera=Camera(WEIGHTS/"model.safetensors")
        with Image.open(io.BytesIO(base64.b64decode(data['image'], validate=True))) as frame:
            if frame.size != (320,192):
                raise ValueError("Camera must be 320 by 192")
            visual=self.camera(frame)
        road=self.direction(visual,2)
        result=dict(road=road.tolist(), curvature=float(road @ BENDS))
        if not data.get("radio"):
            return result
        stats={key:round(float(data['telemetry'][key]),1) for key in FIELDS}
        if not all(math.isfinite(x) for x in stats.values()):
            raise ValueError("Invalid telemetry")
        mode=MODES.index(data['mode'])
        message=str(data.get('message','')).strip()[:320]
        changed=False
        if message:
            scores=self.strategy(message)
            choice=int(scores.argmax())
            if choice<len(MODES) and scores[choice] >= 1/3:
                mode=choice
                changed=True
            result["strategy_probs"]=scores.tolist()
        result["mode"]=MODES[mode]
        context=radio_prompt(stats,MODES[mode],message,changed)
        if data.get("recall") and message and not changed:
            context="Prior race notes (past events only): "+data["recall"]+"\n"+context
        ids,_=self.encode([dict(role="user",content=context)])
        out=bytearray()
        for token in self.generate(ids,None,64,0,0):
            out.extend(self.token_bytes(token))
            if out.endswith((b'.',b'!',b'?',b'\n')) and len(out)>5 and not out[-2:-1].isdigit():
                break
        result["reply"]=out.decode(errors='replace').strip()
        return result


class Console(Handler):
    max_body=32*1024*1024
    def log_request(self,code='-',size='-'):
        if isinstance(code,int) and code>=400:super().log_request(code,size)

    def do_GET(self):
        path=self.path.partition("?")[0]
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
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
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
                return self.reply(200,arena.request(data))
            start=time.monotonic()
            with arena.lock:
                room,a,agent=arena.session(data)
                if agent or a.external:
                    raise ValueError("Only the built-in agent can request inference")
                msg=str(data.get('message','')).strip()[:320]
                if msg: room.log(a,'manager',msg)
                data['mode']=a.mode
                data['telemetry']=dict(speed=a.v*3.6,fuel=a.fuel,remaining=2-a.s/20832,life=a.life,
                    temp=a.temp,stress=a.stress,lap=1+int(a.s//20832),laps=2,grip=1,
                    tyreLaps=max(0,(a.life-20)/a.loss),range=a.fuel/a.use)
                if data.get('radio'):
                    data['recall']=arena.journal.recall(a.owner,room.race,msg)
            with self.server.inference:
                result=self.server.model.decide(data)
            with arena.lock:
                room.tick(time.monotonic())
                a.turn=result['curvature']
                a.last=time.monotonic()
                if result.get('mode'):a.mode=result['mode']
                if result.get('reply'):room.log(a,'driver',result['reply'])
            result['ms']=round((time.monotonic()-start)*1000)
            self.reply(200,result)
        except (KeyError,ValueError,TypeError,OSError,AttributeError) as exc:
            self.error(400,str(exc))

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",8081),Console) as http:
        http.arena=Arena()
        http.inference=Lock()
        http.model=Driver()
        http.created=int(time.time())
        print("Race console http://127.0.0.1:8081/   Chat http://127.0.0.1:8081/v1",flush=True)
        http.serve_forever()
