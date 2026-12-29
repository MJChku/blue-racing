"""Two people in one race, one of them over a bad Wi-Fi: what each gets of it, and how the guest comes back.

PLAYWRIGHT=/path/to/node_modules/playwright [CHROME=…] python3 together.py [good,breaks,busy,lid,reload,long]     about 4 minutes in all
"""
import json,os,socket,subprocess,sys,tempfile,time
from pathlib import Path
from person import server,GAME,HERE

def free():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def main(which=''):
    os.chdir(GAME);import lan
    from driver import LINE,Driver
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);http=server(tmp);port=free()
        net=http.network=lan.Network(http,port=port,home=tmp/'network',find=lambda:['127.0.0.1'],name=lambda:'anna.local');s=net.request(dict(op='on'))
        air=subprocess.Popen([sys.executable,str(HERE/'wifi.py'),str(port),str(port)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True);air.stdout.readline();got={};heard={}
        from racing import Pilot
        hear=Pilot.hear
        def listen(self,d,now):
            old=heard.get(id(self));heard[id(self)]=now
            if old and now-old>1:print('server heard nothing for %.1f s'%(now-old),time.strftime('%X'),flush=True)
            return hear(self,d,now)
        Pilot.hear=listen
        try:
            job=subprocess.Popen(['node',str(HERE/'together.mjs'),f'http://127.0.0.1:{http.server_port}',s['addresses'][0].rstrip('/'),net.code,*([which] if which else [])],stdout=subprocess.PIPE,text=True)
            for line in job.stdout:
                if line.startswith('AIR '):air.stdin.write(line[4:]);air.stdin.flush()
                elif line.startswith('GOT '):print(line[4:],end='',flush=True);got.update(json.loads(line[4:]))
            assert job.wait()==0
            for name,r in got.items():
                if name.startswith('reloaded'):assert r['guest'].get('by')=='you','The guest did not get the wheel back after a reload'
        finally:air.kill();net.off();http.shutdown();http.arena.shutdown()
    return got
if __name__=='__main__':main(*sys.argv[1:])
