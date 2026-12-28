"""Opens every scene of the game in a real browser and fails on any fault of a shader or of the page. Run it before every upload.

python3 scenes.py                       all scenes on High, Medium, Low and Ultra
python3 scenes.py High garage crash     only this setting, only scenes with one of these words in their name
python3 scenes.py --pictures FOLDER     keeps a small picture of each scene

Needs Node.js, Playwright and Chromium: PLAYWRIGHT=/path/to/node_modules/playwright, and CHROME=/path/to/chromium if it is not Playwright's own.
The checks without a browser cannot see such faults: a part whose shader does not compile is simply missing from the picture.
"""
import os,subprocess,sys,tempfile
from pathlib import Path
from person import GAME,HERE,server

def staged(usual):
    """The game's own handler and two addresses more: /stage/crash?KEY and /stage/box?KEY put the car of that key into a situation.
    The engine makes the crash and the crew does the work; nothing of what the page then shows is made up."""
    import arena,circuit,pit
    class Staged(usual):
        def do_GET(self):
            if not self.path.startswith('/stage/'):return super().do_GET()
            what,key=self.path[7:].split('?');room,a=self.server.arena.session(dict(key=key))[:2]
            with room.lock:
                if what=='crash':          # 300 km/h, 50 m before the tightest bend of the lap
                    s=circuit.STEP*max(range(75,len(circuit.bend)-75),key=lambda i:abs(circuit.bend[i]))-50.;speed=83.
                else:s,speed=arena.LENGTH-70.,23.
                room.world.car_remove(a.car);a.car=room.world.car_add(a.spec,s,0.,speed)
                for joint,setting in a.joints.items():room.world.car_joint(a.car,joint,setting)
                a.refresh(room.world);a.swing=a.y-arena.LINE[arena.index(a.s)]
                if what=='box':room.call(a,pit.check(dict(fuel=5,repair=False,tyres=True)))
            self.reply(200,dict(s=s,speed=speed))
    return Staged

def main(args):
    os.chdir(GAME)
    with tempfile.TemporaryDirectory() as tmp:
        http=server(Path(tmp))
        from lan import Network
        # A page that says nothing for a minute has lost its place. In software the first picture can take longer, and the page is silent until it is done.
        import arena;arena.LiveRoom.grace=1800.
        http.network=Network(http);http.RequestHandlerClass=staged(http.RequestHandlerClass)
        try:return subprocess.run(['node',str(HERE/'scenes.mjs'),f'http://127.0.0.1:{http.server_port}',*args]).returncode
        finally:http.network.off();http.shutdown();http.arena.shutdown()
if __name__=='__main__':
    folder=sys.argv.index('--pictures')+1 if '--pictures' in sys.argv else 0
    if folder:sys.argv[folder]=str(Path(sys.argv[folder]).resolve())
    sys.exit(main(sys.argv[1:]))
