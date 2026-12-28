"""Loaded on the first built-in driver or chat request."""
import base64, codecs, io, math, time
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
        # Older clients also ask for a full radio answer with this frame.
        if data.get('radio'):
            for event in self.radio(data):
                if 'apply' in event and apply_strategy:apply_strategy(event['apply'])
                if 'result' in event:result.update(event['result'])
        return result

    def radio(self,data):
        """Yield CPU/GPU turns to the camera without retaining attention KV."""
        message=str(data.get('message','')).strip()[:320]
        mode=data.get('actual_mode',data['mode'])
        result={}
        command=data.get('command_reply','')
        if command:
            yield dict(result=dict(mode=mode,field='order',reply=command))
            return
        changed=False
        if message and data.get('allow_strategy',True):
            started=time.monotonic()
            scores=yield from self.racer.strategy_steps(message)
            choice=int(scores.argmax())
            changed=choice<len(MODES) and scores[choice]>=1/3
            if changed:mode=MODES[choice]
            result.update(strategy_ms=round((time.monotonic()-started)*1000,1),strategy_probs=scores.tolist())
            yield dict(result,mode=mode,**({'apply':mode} if changed else {}))
        stats={key:round(float(data['telemetry'][key]),1) for key in FIELDS}
        if not all(math.isfinite(x) for x in stats.values()):
            raise ValueError("Invalid telemetry")
        field='order' if changed else radio_model.topic(self,message)
        result.update(mode=mode,field=field)
        yield dict(field=field)
        context=radio_model.prompt(stats,mode,message,changed,field,data.get("recall",""),data.get("weather",""),data.get("condition"),data.get("lang","en"))
        chunks=[]
        for piece in self.speech(context):
            chunks.append(piece)
            yield dict(delta=piece)
        result['reply']=''.join(chunks).strip()
        yield dict(result=result)

    def speech(self,context):
        ids,_=self.encode([dict(role="user",content=context)])
        decoder=codecs.getincrementaldecoder('utf-8')(errors='replace')
        out=''
        for token in self.generate(ids,None,64,0,0):
            piece=decoder.decode(self.token_bytes(token))
            if not piece:continue
            out+=piece
            yield piece
            if out.endswith(('.','!','?','\n','。','！','？')) and len(out)>5 and not out[-2:-1].isdigit():
                break
        tail=decoder.decode(b'',final=True)
        if tail:yield tail

    def respond(self,context):
        return ''.join(self.speech(context)).strip()


class LiveDriver(Driver):
    cacheless=True
    version='fixed2-private-incremental-v2'
    incremental_text=True
    def __init__(self,store=None):
        super().__init__()
        self.racer=Racing7()
        self.topic_bias=radio_model.topic_scores(self,'...')
        self.personal=store or PrivateStore(database_path(DEFAULT))

    def strategy(self,message,passes=2):
        return self.racer.strategy(message)

