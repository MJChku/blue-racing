"""Loaded on the first built-in driver or chat request."""
import base64, io, math, time
import mlx.core as mx
import numpy as np
from PIL import Image
from full_loop import FullLoop
from camera7 import Racing7
from circuit import bend as circuit_bend, index as circuit_index
from private_weights import PrivateStore, BYTES, DEFAULT
from road_head import direction, BENDS
from room_paths import database_path
from race_model_host import MODES, FIELDS
import radio_model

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
        command=data.get('command_reply','')
        if data.get('radio') and message and not command and data.get('allow_strategy',True):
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
                raise ValueError("Send a camera image 320 pixels wide and 192 pixels high")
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
        result["mode"]=MODES[mode] if changed else data.get('actual_mode',MODES[mode])
        if command:
            result.update(field='order',reply=command)
            return result
        field='order' if changed else radio_model.topic(self,message)
        result["field"]=field
        context=radio_model.prompt(stats,result["mode"],message,changed,field,data.get("recall",""),data.get("weather",""))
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
        self.personal=store or PrivateStore(database_path(DEFAULT))

    def strategy(self,message,passes=2):
        return self.racer.strategy(message)

