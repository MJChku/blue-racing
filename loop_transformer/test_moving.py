"""What moves on the car has its room: doors and bonnet on their hinges, wheels at full lock and full travel, and the way out of what is serviced often.

tools/shop/moving.mjs measures it on the drawn car against all other parts. No pair of parts is excepted."""
import os,shutil,subprocess,sys,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE=Path(__file__).resolve().parent;TOOL=HERE.parent/'tools/shop/moving.mjs'
JOBS=('door.l',),('door.r',),('bonnet',),('wheel.fl','wheel.rl'),('wheel.fr','wheel.rr'),('battery_cover','battery','floor_hatch','oil_filter','oil_cooler_lines','oil_cooler')
@unittest.skipUnless(shutil.which('node') and TOOL.exists(),'needs Node.js and the tools')
class Moving(unittest.TestCase):
    def test_nothing_that_moves_meets_another_part(self):
        run=lambda names:subprocess.run(['node',TOOL,*names],capture_output=True,text=True,timeout=1500,env={**os.environ,'PYTHON':sys.executable})
        with ThreadPoolExecutor(3) as pool:rows=list(pool.map(run,JOBS))
        for names,r in zip(JOBS,rows):
            for n in names:self.assertRegex(r.stdout,rf'(?m)^{n} \d+ parts? moves?',r.stderr)       # it was measured
        self.assertFalse([l for r in rows for l in r.stdout.splitlines() if ' from ' in l]+[r.stderr for r in rows if r.returncode and not r.stdout])
if __name__=='__main__':unittest.main()
