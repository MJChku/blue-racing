"""A scripted person drives on a race server of its own, in real time.

python3 person.py            the delay from the controls to the state that answers them (30 s)
python3 person.py lap        a whole lap by keys at a calm pace and one by touch (about 15 minutes)
Add `page` for the real page in Chromium; that needs PLAYWRIGHT, see person.mjs.
"""
import json,os,subprocess,sys,tempfile,threading,time
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Lock
HERE=Path(__file__).resolve().parent;GAME=HERE.parent/'loop_transformer';sys.path.insert(0,str(GAME))

def server(home):
    """The game's own request handler on a free port, without the local model."""
    from arena import Arena,Journal
    from garage import Garage
    from race_launch import installation
    from driver import LINE
    from race_server import Console
    class Known(Console):
        """The game does not tell people a line or a speed. This person has learned them by heart."""
        def do_GET(self):
            if not self.path.startswith('/road'):return super().do_GET()
            if self.path=='/road':                  # before there is a car: the standard one
                from arena import Car,Assembly
                drive=Car('Script',0,None,False,Assembly()).driver
            else:drive=self.server.arena.session(dict(key=self.path[6:]))[1].driver
            self.reply(200,dict(line=[round(x,2) for x in LINE],speed=[round(x,1) for x in drive.limit('Balanced')]))
    http=ThreadingHTTPServer(('127.0.0.1',0),Known);http.release=installation();http.garage=Garage(home/'garage');http.arena=Arena(Journal(home/'journal.db'),http.garage,realtime=True)
    http.inference=Lock();http.model=None;http.model_lock=Lock();http.stopping=threading.Event();http.created=int(time.time());threading.Thread(target=http.serve_forever,daemon=True).start();return http

def main(args):
    page=['page'] if 'page' in args else [];runs=[('lap','keys','.55'),('lap','touch','.7')] if 'lap' in args else [('delay','keys','.6')]
    if page and 'tilt' in args:runs=[('tilt','touch','.7')]
    elif page and 'lap' not in args:runs+=[('careless','keys','.7'),('touches','touch','.7'),('tilt','touch','.7')]
    os.chdir(GAME)                 # where the driver's learned trials lie
    with tempfile.TemporaryDirectory() as tmp:
        http=server(Path(tmp));url=f'http://127.0.0.1:{http.server_port}'
        try:
            jobs=[subprocess.Popen(['node',str(HERE/'person.mjs'),url,*r,*page],stdout=subprocess.PIPE,text=True) for r in runs];out=[json.loads(j.communicate()[0].splitlines()[-1]) for j in jobs]
        finally:http.shutdown();http.arena.shutdown()
    for r in out:print(json.dumps(r,ensure_ascii=False))
    for r in out:
        if r['task']=='lap':assert r['laps'] and not r['wrecked'],r
        elif r['task']=='careless':assert r['wrecked'] or r['incidents'],r
        elif r['task']=='touches':
            s=r['seen'];assert r['by']=='you' and s[1][1]>.5 and s[2][0]>.3 and 0<s[2][1]<s[1][1] and s[3][1]==0 and s[4][2]>.5 and s[5][0]<-.3 and s[-1]==[0,0,0],r
        elif r['task']=='tilt':assert r['by']=='you' and r['on'] and not r['slider'] and all(abs(want-got)<2.5 for want,got in r['seen']),r
        elif not page:
            # Half a tick until the engine takes the input, and the answer of that tick.
            assert r['presses']>=15 and r['input_to_answer_ms'][0]<60,r
if __name__=='__main__':main(sys.argv[1:])
