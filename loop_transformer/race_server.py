"""Local race console and multimodal driver, with the same two-pass model for chat."""
import errno, functools, json, sqlite3, sys, time
from contextlib import closing
import numpy as np
from pathlib import Path
from threading import Event, Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import pit
from arena import Arena, ActionRate, COLORS, room_text
from garage import Garage
from circuit import circuit, LENGTH
from driver_policy import traffic
from private_weights import BYTES
from race_model_host import ModelHost, MODES, FIELDS

WEB = Path(__file__).resolve().parent / "race"
FILES = {"/":("index.html","text/html"),"/race":("index.html","text/html"),
         "/style.css":("style.css","text/css"),"/race.js":("race.js","text/javascript"),
         "/scene.js":("scene.js","text/javascript"),
         "/view.js":("view.js","text/javascript"),"/track.js":("track.js","text/javascript"),
         **{"/"+n:(n,"text/css" if n.endswith("css") else "text/javascript")
            for n in ("sound.js","sound-worklet.js","world.js","effects.js","driver.js","paddles.js","reach.js","occupant.js","head.js","car.js","rain.js","light.js","film.js","sight.js","slim.js","forest.js","air.js","gauge.js","pits.js","pulse.js",
                      "garage.js","garage.css","controls.js","human.js","network.js","qr.js","talk.js","tunnel.js","workshop.js","learn.js","lookback.js","learn.css","partmesh.js","look.js","shell.js","mechanic.js","second.js","pose.js","figure.js","glove.js",
                      *("shop/"+n+".js" for n in ("arms","body","figure","hand","kit","noise","room","seat","shop","skin","sound","sound-worklet","thin","thrift","tools")))},
         "/words.js":("words.js","text/javascript"),"/zh.json":("zh.json","application/json"),
         "/shop/tools.json":("shop/tools.json","application/json"),"/shop/hidden.json":("shop/hidden.json","application/json")}
MIME = {".js":"text/javascript",".jpg":"image/jpeg",".webp":"image/webp",".woff2":"font/woff2",
        ".glb":"model/gltf-binary",".json":"application/json",".md":"text/plain",".txt":"text/plain"}
# Publish only the shipped artwork and its attribution.
ASSETS = ("SOURCES.md", "THREE-LICENSE.txt", "SAIRA-OFL.txt", "car-far.glb", "car.glb", "forest.jpg", "grass.jpg", "road-n.jpg",
          "road.jpg", "saira-italic.woff2", "saira.woff2", "shop-floor.jpg", "shop-hands.bin", "shop-light.bin", "shop-light-low.bin", "shop-light.jpg", "shop-sleeve.bin", "shop-leg.bin", "shop-figure.bin", "sky.hdr", "sky.jpg",
          "terrain.bin", "three.js", "leaves.webp", "leaves-n.webp", "wood.webp")
FILES.update({"/assets/"+name:("assets/"+name,MIME.get(Path(name).suffix,"application/octet-stream"))
              for name in ASSETS})



@functools.lru_cache(maxsize=1)
def course():
    """The circuit with the surface that the cars drive on: signed crossfall, and what the rounded heights lack.
    Also the pit boxes: 13 slots for up to 8 players and 5 rivals, each with the colour of its car."""
    import circuit as c
    from engine import _nord_surface
    d=circuit();surface,rise=_nord_surface(c)
    return dict(d,crossfall=[round(x,5) or 0 for x in surface[:,1].tolist()],
                rise=[round(x,4) or 0 for x in (c.height+rise-np.array(d['height'])).tolist()],
                boxes=[dict(s=pit.station(k)%LENGTH,y=pit.SIDE,color=COLORS[k%len(COLORS)]) for k in range(13)])

def __getattr__(name):
    if name in ('Driver','LiveDriver'):
        import race_inference
        return getattr(race_inference,name)
    raise AttributeError(name)


def local_model(server):
    with server.model_lock:
        if server.model is None:
            try:
                stopping=getattr(server,'stopping',None)
                if stopping is not None and stopping.is_set():raise RuntimeError('Server closing')
                server.model=ModelHost(stopping=stopping)
            except (ImportError,OSError,ValueError,RuntimeError) as exc:
                raise RuntimeError(f'Built-in inference requires Apple Silicon, the documented MLX packages '
                                   f'and local model weights ({exc}). External drivers are available.') from exc
        return server.model


class Console(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def local(self):
        port=self.server.server_port;host=self.headers.get('Host')
        if host in (f'127.0.0.1:{port}',f'localhost:{port}') and self.headers.get('Origin') in (None,'http://'+host):
            return True
        self.error(403,'Only local clients and the same browser origin are allowed.')
        return False

    def reply(self,status,data):
        body=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers();self.wfile.write(body)

    def error(self,status,message):
        self.reply(status,dict(error=dict(message=message,type='invalid_request_error',param=None,code=None)))

    def chat(self,method):
        if not self.local():return
        try:
            local_model(self.server)
            from serve import Handler
        except RuntimeError as exc:return self.error(503,str(exc))
        try:return getattr(Handler,method)(self)
        except RuntimeError as exc:return self.error(503,str(exc))

    def completion(self,*args):
        from serve import Handler
        return Handler.completion(self,*args)

    max_body=32*1024*1024
    def log_request(self,code='-',size='-'):
        if isinstance(code,int) and code>=500:super().log_request(code,size)

    def do_GET(self):
        path=self.path.partition("?")[0]
        if path=="/health":
            if self.local():self.reply(200,dict(service="blue-racing",release=getattr(self.server,'release',None)))
            return
        if path=="/driver":
            if self.local():
                try:model=local_model(self.server)
                except RuntimeError as exc:return self.error(503,str(exc))
                self.reply(200,dict(steering="loop7-radio",strategy="loop7-radio",
                    vision="qwen35-2b",speech=model.id,vision_visits=2,language_visits=2,
                    vision_layers=24,language_layers=28,private_weight_bytes=BYTES,
                    attention_cache=False,radio_stream=True,version=model.version,online_update="delayed-delta-v1",prefix_bytes=model.prefix_bytes))
            return
        if path=="/circuit":
            if self.local():self.reply(200,course())
            return
        if path=="/parts":
            if self.local():
                # A megabyte that changes only with the program: small on the way, and not sent again while the browser has it.
                plain,small,tag=self.server.garage.packed;known=tag in (self.headers.get("If-None-Match") or "")
                zipped="gzip" in (self.headers.get("Accept-Encoding") or "");body=b"" if known else small if zipped else plain
                self.send_response(304 if known else 200)
                for k,v in (("Content-Type","application/json"),("ETag",tag),("Cache-Control","no-cache"),("Vary","Accept-Encoding"),*((("Content-Encoding","gzip"),) if zipped and not known else ()),*(() if known else (("Content-Length",str(len(body))),))):self.send_header(k,v)
                self.end_headers();self.wfile.write(body)
            return
        release=getattr(self.server,'release',None)
        prefix=f'/build/{release}/' if release else None
        versioned=prefix is not None and path.startswith(prefix)
        if versioned:path='/'+path[len(prefix):]
        if path not in FILES:
            return self.chat('do_GET') if path in ('/v1','/v1/','/v1/models') else self.error(404,'Unknown endpoint')
        if not self.local():
            return
        name,mime=FILES[path]
        body=(WEB/name).read_bytes()
        if name=='index.html':body=self.page(body)
        if name=='index.html' and prefix:
            # Relative module imports, textures, fonts and worklets all get a
            # fresh cache key on update, including assets cached by older hosts.
            body=body.replace(b'<head>',f'<head><base href="{prefix}">'.encode(),1)
        self.send_response(200)
        text=mime.startswith("text/")
        self.send_header("Content-Type",mime+("; charset=utf-8" if text else ""))
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","max-age=3600" if versioned and path.startswith("/assets/") else "no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:")
        self.end_headers()
        self.wfile.write(body)

    # What lan.py narrows for guests.
    def page(self,body):return body
    def race(self,data):
        self.at_home(data)
        return self.server.arena.request(data,encoded=True,hosted=True)
    def at_home(self,data):
        """Garages used on this computer are never open to guests."""
        network=getattr(self.server,'network',None);owner=data.get('owner')
        if network and isinstance(owner,str):network.mine.add(owner)
    def workshop(self,data):
        self.at_home(data)
        garage=self.server.garage;op=data.get('op');owner=data.get('owner')
        if op=='grant':return dict(garage.grant(owner),program=str(WEB.parent/'garage_agent.py'),python=sys.executable)
        if op=='revoke':return garage.revoke(owner)
        if op in ('drive','tunnel'):self.server.arena.settle(owner)
        if op in ('drive','tunnel','flow','wait','learn'):return getattr(garage,op)(owner,data)
        if op not in ('look','since','say','talk','write','lastdrive'):self.server.arena.settle(owner)      # a page that comes back to its race asks for the look of the car first
        out=garage.request(data)
        if op not in ('state','inspect','look','since','say','plan','talk','write','lastdrive','around','order') and not (op=='hands' and 'see' in data):self.server.arena.prepare(owner)
        return out

    def do_POST(self):
        if self.path not in ('/drive','/radio','/arena','/garage','/network'):
            return self.chat('do_POST') if self.path=='/v1/chat/completions' else self.error(404,'Unknown endpoint')
        if not self.local():
            return
        try:
            length=int(self.headers.get("Content-Length",0))
            if not 0 < length <= 500000:
                raise ValueError("Send a request between 1 and 500,000 bytes")
            body=self.rfile.read(length)
            if len(body)!=length:raise ValueError('Incomplete request body')
            def invalid_constant(_):raise ValueError('Expected finite JSON numbers')
            try:data=json.loads(body,parse_constant=invalid_constant)
            except RecursionError:raise ValueError('JSON nested too deeply') from None
            if not isinstance(data,dict):raise ValueError('Expected a JSON object')
            if self.path=='/garage':
                return self.reply(200,self.workshop(data))
            if self.path=='/arena':
                return self.reply(200,self.race(data))
            if self.path=='/network':
                return self.reply(200,self.server.network.request(data))
            arena=self.server.arena
            start=time.monotonic()
            radio_only=self.path=='/radio'
            if radio_only:data['radio']=True
            room,a,agent=arena.session(data)
            if agent or a.external:
                raise ValueError("Only the built-in agent can request inference")
            if room.live:room.live.touch(a,True)
            def in_room(operation):
                def checked(stamp):
                    arena.session(data)
                    if not room.live:room.tick(stamp)
                    return operation(stamp)
                if room.live:return room.live.submit(checked)
                with room.lock:return checked(time.monotonic())
            # An unrelated camera sample must never supersede a manager order.
            seq='radio_seq' if radio_only else 'inference_seq'
            def reserve(stamp):
                serial=getattr(a,seq,0)+1
                setattr(a,seq,serial)
                return room.race,serial,a.s,room.t
            race,ticket,position,clock=in_room(reserve)
            def current():return room.race==race and ticket==getattr(a,seq,None)
            try:model=local_model(self.server)
            except RuntimeError as exc:return self.error(503,str(exc))
            # Forecast uses its own copy after taking a consistent starting state.
            pace=None if radio_only else traffic(room,a)
            def begin(stamp):
                if not current():raise ValueError('A newer driver frame has arrived')
                if pace is not None:
                    a.pace=pace
                    a.forecast_time=clock
                msg=room_text(data['message'],320,'Radio message') if data.get('message') else ''
                if msg:room.log(a,'manager',msg)
                active=a.finish is None and room.run=='racing'
                reply=arena.radio_reply(room,a,msg) if msg and active else None
                handled=reply is not None
                data['command_reply']=reply or ''
                data['actual_mode']=a.mode
                data['allow_strategy']=active
                data['mode']=a.mode if a.mode in MODES else 'Push'
                learning=(a.owner,room.race,position,clock) if (not radio_only and
                    not a.pause and a.finish is None and room.run=='racing') else None
                data['telemetry']=dict(speed=a.v*3.6,fuel=a.fuel,remaining=max(0.,room.laps-a.s/LENGTH),life=a.life,
                    temp=a.temp,stress=a.stress,lap=min(room.laps,1+int(a.s//LENGTH)),laps=room.laps,grip=a.driver.skill.damp,
                    tyreLaps=max(0,(a.life-20)/a.loss),range=a.fuel/max(.01,a.use))
                if data.get('radio'):
                    # Authoritative telemetry only. Never accept a claimed reading from a client.
                    data['condition']=dict(tyres=list(map(round,a.temps)),life=list(map(round,a.tyre_life)),
                        workload=dict(a.workload),engine=round(100*(1-a.engine)),
                        lost=len(a.lost),crooked=a.crooked,compound=a.fitted['tyres'],
                        gap=min((round((b.s-a.s)%LENGTH) for b in room.cars if b is not a and not b.gone
                                       and b.finish is None),default=None))
                data['weather']=room.weather.words(a.fitted['tyres'].lower()) if room.weather else ''
                return handled,learning,msg
            handled,learning,msg=in_room(begin)
            if data.get('radio'):data['recall']=arena.journal.recall(a.owner,room.race,msg)
            def apply_strategy(mode):
                def apply(stamp):
                    if not handled and current() and a.finish is None:a.mode=mode
                in_room(apply)
            def apply_turn(bend):
                def apply(stamp):
                    if current() and a.finish is None and not a.pause and room.run=='racing':
                        a.turn=bend
                        a.preview=(position,clock)
                        a.last=stamp
                in_room(apply)
            def finish(stamp,result):
                if not current():return
                if result.get('reply'):room.log(a,'driver',result['reply'])
                if handled:result['mode']=a.mode
            if radio_only:
                return self.stream_radio(model,data,apply_strategy,lambda result:in_room(
                    lambda stamp:finish(stamp,result)),start)
            with self.server.inference:
                result=model.decide(data,apply_strategy,apply_turn,learning)
            in_room(lambda stamp:finish(stamp,result))
            result['ms']=round((time.monotonic()-start)*1000)
            self.reply(200,result)
        except RuntimeError as exc:self.error(503,str(exc))
        except ActionRate as exc:self.error(429,str(exc))
        except (BrokenPipeError,ConnectionResetError,TimeoutError):return
        except (OSError,sqlite3.Error) as exc:self.error(503,f'Host storage unavailable: {exc}')
        except (KeyError,ValueError,TypeError,AttributeError,OverflowError) as exc:
            if getattr(exc,'status',None):return self.error(exc.status,str(exc))
            reason=getattr(exc,'reason',None)
            if reason:self.reply(400,{'error':{'message':str(exc),'type':'invalid_request_error','param':None,'code':reason['code'],'reason':reason}})
            else:self.error(400,str(exc))

    def stream_radio(self,model,data,apply_strategy,finish,start):
        def emit(event):
            self.wfile.write((json.dumps(event)+'\n').encode())
            self.wfile.flush()
        self.send_response(200)
        self.send_header('Content-Type','application/x-ndjson')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        emit(dict(accepted=True))
        try:
            with closing(model.radio(data)) as events:
                for event in events:
                    if 'apply' in event:apply_strategy(event.pop('apply'))
                    if 'result' in event:
                        result=event['result']
                        finish(result)
                        emit(dict(result,done=True,ms=round(1000*(time.monotonic()-start))))
                    elif event:emit(event)
        except (ValueError,RuntimeError,sqlite3.Error) as exc:
            emit(dict(error=str(exc)))

def host(release,ready=None):
    try:
        http=ThreadingHTTPServer(("127.0.0.1",8081),Console)
    except PermissionError as exc:
        raise RuntimeError('The host needs permission to listen on 127.0.0.1:8081. Start it in a local terminal that permits loopback connections.') from exc
    except OSError as exc:
        if exc.errno!=errno.EADDRINUSE:raise
        raise RuntimeError('Port 8081 is in use. Stop the old race server with Ctrl-C or close the other listener, then start the game again.') from exc
    with http:
        http.release=release
        http.garage=Garage()
        http.arena=Arena(garage=http.garage,realtime=True)
        http.arena.prepare()
        http.inference=Lock()
        http.model=None;http.model_lock=Lock();http.stopping=Event()
        http.created=int(time.time())
        from lan import Network
        http.network=Network(http)                       # shut, until the host opens it from the menu
        print("Race console http://127.0.0.1:8081/   Chat http://127.0.0.1:8081/v1",flush=True)
        if ready:ready()
        try:http.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            http.stopping.set()
            http.network.off()
            http.arena.shutdown()
            with http.model_lock:
                if http.model is not None:http.model.close()


if __name__=="__main__":
    from race_launch import installation
    try:host(installation())
    except RuntimeError as exc:raise SystemExit(str(exc)) from None
