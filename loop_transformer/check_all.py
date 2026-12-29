"""Acceptance checks for the racing game. Use --long for endurance and full-distance runs."""
import argparse
import concurrent.futures as futures
import importlib.util
import multiprocessing
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import time

GAME = Path(__file__).resolve().parent
ROOT = GAME.parent


class InlinePool:
    """Run serial diagnostics in the allocated process, without an idle coordinator."""
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def imap(self, function, cases, chunksize=1):
        return map(function, cases)

    def map(self, function, cases, chunksize=1):
        return list(map(function, cases))


def metal():
    """Whether the optional built-in model can run here: MLX installed and an Apple GPU present."""
    if importlib.util.find_spec('mlx') is None:return False
    import mlx.core as mx
    return mx.metal.is_available()


def benchmark(file, workers, args):
    pool = multiprocessing.Pool
    multiprocessing.Pool = lambda processes=None, **kw: (
        InlinePool() if workers == 1 else pool(min(processes or workers, workers), **kw))
    sys.path.insert(0, str(file.parent))
    sys.argv = [str(file), *args]
    runpy.run_path(str(file), run_name='__main__')


def checks(long, memory):
    # CPU slots and total child processes, including idle pool managers,
    # multiprocessing resource trackers, and compiler subprocesses.
    transport = '--memory' if memory else '--tcp'
    # spawn starts a resource tracker; forkserver also has a server process.
    start_method = multiprocessing.get_context().get_start_method()
    pool_helpers = {'spawn':1,'forkserver':2}.get(start_method,0)
    yield 'built-in driver without Metal', 1, 3, ['test_race_model.py']
    yield 'camera correction', 1, 1, ['-m','unittest','test_driver_preview']
    yield 'Mac launcher', 1, 2, ['test_mac_launch.py','Launch.test_port','Launch.test_update',
                                     'Launch.test_supported_syntax','Launch.test_existing_venv','Launch.test_updated_page','Launch.test_host_bind_diagnostics']
    yield 'pit boxes', 1, 1, ['test_agent_races.py','--boxes']
    yield 'random builds', 3, 3, ['test_tuning.py','--section','builds','--jobs','3']
    yield 'hardware tuning', 2, 2, ['test_tuning.py','--section','hardware','--jobs','2']
    for scenario in 'cab':
        yield 'start '+scenario, 1, 1, ['check_all.py','--bench','1','start','--scenario',scenario]
    yield 'screw torque',2,3+pool_helpers,['check_all.py','--bench','2','screws','--summary']
    yield 'room contracts', 1, 2, ['test_rooms.py','--section','lifecycle']
    yield 'host startup', 1, 5, ['test_rooms.py','--section','startup']
    yield 'engine acceptance', 3, 4, ['engine/test_engine.py','--jobs','3']
    yield 'retired crash energy', 4, 5, ['test_rooms.py','--retired-contact']
    yield 'native engine and laws',1,4,['engine/check_engine.py','--section','cpp','--short']
    yield 'native car checks',2,3,['engine/check_engine.py','--section','python','--short','--jobs','2']
    yield 'game driving',2,3,['engine/check_engine.py','--section','driving','--short','--jobs','2']
    yield 'native sanitizers', 1, 4, ['engine/check_engine.py','--sanitize']
    yield 'driving feel', 3, 4, ['engine/test_feel.py','--jobs','3']
    # Every sort of car must survive its first lap in Push, not just the standard one: the two fast builds, and two random ones that a driver once lost at Hatzenbogen.
    yield 'tuned cars', 4, 5+pool_helpers, ['check_all.py','--bench','4','mechanic','track','qualifying','7','9','--mode','Push','--laps','1']
    yield 'slides and spins', 1, 1, ['test_spins.py']
    yield 'mixed grid CPU', 8, 1, ['engine/check_engine.py','--game-budget']
    yield 'reverse', 2, 3+pool_helpers, ['check_all.py','--bench','2','reverse']
    yield 'crash', 2, 3+pool_helpers, ['check_all.py','--bench','2','crash']
    yield 'pitstop', 1, 1, ['check_all.py','--bench','1','pitstop']
    yield 'live driver protocol', 1, 1, ['test_agent_races.py',transport,'--session']
    yield 'play on this network', 1, 1, ['test_lan.py']
    yield 'a drive that was left', 1, 1, ['test_left.py']
    yield 'manager HTTP', 1, 1, ['check_arena.py',*(['--memory'] if memory else [])]
    for file in ('test_assembly','test_internals','test_careless','test_hearing','test_bench','test_wear','test_ageing','test_lost_parts','test_book','test_car_parts','test_shells','test_garage_agent','test_mechanic','test_jobs','test_pair','test_human','test_damage','test_private_weights','test_seams','test_saved','test_kept','test_shift'):
        yield file, 1, 1, [file+'.py']
    yield 'moving parts', 3, 3, ['test_moving.py']
    yield 'explanations and experiments', 1, 2, ['test_learn.py']
    yield 'wind tunnel', 1, 2, ['test_tunnel.py','Balance','Joints','Sweeps','Agent']
    yield 'air on closed shapes', 1, 2, ['test_air.py']
    yield 'ground beside the road as drawn', 1, 2, ['test_land.py']
    yield 'air around the car', 2, 2, ['test_tunnel.py','Flow']
    yield 'air grid', 8, 6, ['test_tunnel.py','Grid']
    if shutil.which('node'):
        yield 'visible puddles', 1, 2, ['../loop_benchmark/puddles.py']
        yield 'lettering', 1, 2, ['../loop_benchmark/lettering.py']
        yield 'forest', 1, 2, ['../loop_benchmark/forest.py']
        yield 'hands to wheels', 2, 3, ['../loop_benchmark/person.py']
        yield 'workshop and hands', 1, 2, ['test_shop.py']
    else:
        print('SKIP visible puddles, lettering, forest, hands to wheels and the workshop (optional Node.js unavailable)', flush=True)
    for file in ('rail','dynamics','bump'):
        yield file, 1, 1, ['check_all.py','--bench','1',file]
    for name in ('chat','chat_weights','color_head','compose','definitions','direct','inheritance','layout','loop'):
        if not metal():
            print('SKIP test_'+name+' (needs MLX on Apple Silicon)', flush=True)
        else:
            yield 'test_'+name, 1, 1, ['-m','unittest','test_'+name]
    # Reserve the whole measurement window. Other CPU benchmarks would skew the
    # latency and real-time thresholds on a host with exactly eight cores.
    yield 'room polling', 8, 11, ['test_rooms.py','--section','load']
    if long:
        yield 'concurrent cold native build', 1, 6, ['test_mac_launch.py','Launch.test_parallel_native_import']
        yield 'cold room polling',8,11,['test_rooms.py','--cold-load']
        yield 'room endurance',1,1,['test_rooms.py','--endurance']
        yield 'native cruise',1,1,['engine/check_engine.py','--cruise']
        yield 'balanced endurance',1,1,['engine/check_engine.py','--endurance']
        for weather in ('Dry','Changing'):
            yield weather+' agent race',1,1,['test_agent_races.py',transport,weather]
        if shutil.which('node'):yield 'laps by a scripted person',2,4,['../loop_benchmark/person.py','lap']
        yield 'full-lap screw measurements',4,5+pool_helpers,['check_all.py','--bench','4','screws','--long','--summary']
        for file in ('distance','physics','rain','drift','passes','slides','traffic'):
            yield file,4,5+pool_helpers,['check_all.py','--bench','4',file]


MEASUREMENTS = {'rail','dynamics','bump','distance','physics','rain','drift','passes','slides','traffic'}


def run(name, args, folder, env):
    began=time.monotonic()
    log=folder/(name.replace(' ','-')+'.txt')
    with tempfile.TemporaryDirectory() as tmp, log.open('w') as output:
        cwd=GAME
        # Each game benchmark starts with its own learned driving trials.
        # This keeps a wet calibration from altering another suite or the host.
        if args[0] in ('check_all.py','test_agent_races.py','check_arena.py','test_seams.py'):
            cwd=Path(tmp)/'loop_transformer'
            cwd.mkdir()
            for source in GAME.glob('*.py'):
                shutil.copyfile(source,cwd/source.name)
            for group in ('parts','race','engine','physics','game','.cache/native'):
                (cwd/group).parent.mkdir(exist_ok=True);(cwd/group).symlink_to(GAME/group,target_is_directory=True)
            shutil.copyfile(GAME/'Makefile',cwd/'Makefile')
            seed=Path(env['RACE_CHECK_TRIALS'])
            if seed.is_dir():
                shutil.copytree(seed/'drivers',cwd/'.cache/drivers')
            if args[0]=='check_all.py':
                benches=cwd.parent/'loop_benchmark'
                benches.mkdir()
                for source in (ROOT/'loop_benchmark').glob('*.py'):
                    shutil.copyfile(source,benches/source.name)
        proc=subprocess.run([sys.executable,'-B',*args],cwd=cwd,env=env,stdout=output,stderr=subprocess.STDOUT)
    lines=log.read_text(errors='replace').splitlines()
    evidence=next((line for line in reversed(lines) if line.strip()),'')
    if proc.returncode:
        evidence=next((line for line in lines if line.startswith(('FAIL','ERROR:','AssertionError:'))),evidence)
    label = "FAIL" if proc.returncode else "MEASURE" if name in MEASUREMENTS else "OK"
    print(f'{label:5} {name} ({time.monotonic()-began:.1f}s) {evidence[:190]}',flush=True)
    return proc.returncode==0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--long',action='store_true')
    parser.add_argument('--memory',action='store_true',help='exercise the production HTTP handlers with in-memory streams')
    parser.add_argument('--logs',type=Path,help='directory for full outputs')
    options=parser.parse_args()
    if hasattr(os,'nice'):os.nice(max(0,15-os.nice(0)))
    began=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='race-checks-') as tmp:
        folder=options.logs or Path(tmp)/'logs'
        folder.mkdir(parents=True,exist_ok=True)
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        for key in ('PYTHONOPTIMIZE','RACE_DATA_HOME','BLUE_RACING_GAME'):
            env.pop(key,None)
        # These are game tests. Private journals and garages live only in the fixtures.
        # Build once before independent snapshots copy the fingerprinted library.
        if not run('native library',['-c','import native'],folder,env):return 1
        # Share the six measured dry calibrations. Each check can subsequently
        # train in rain or change a build without altering any sibling's inputs.
        seed=GAME/'engine/.cache/engine/check-dry-trials'
        env['RACE_CHECK_TRIALS']=str(seed)
        calibrate="import arena,os; from pathlib import Path; arena.native.open_(Path(os.environ['RACE_CHECK_TRIALS'])); " \
                  "arena.learnt(arena.Assembly()); [arena.learnt(arena.tuned(n)) for n in arena.RIVALS]"
        if not run('dry driver trials',['-c',calibrate],folder,env):return 1
        pending=list(checks(options.long,options.memory))
        # Start long serial suites early so a multi-process check does not
        # leave one long lane running while the other cores sit idle.
        early=('native sanitizers','pit boxes','start c','random builds','host startup',
               'room contracts','hardware tuning','native car checks','game driving',
               'start a','start b','screw torque','pitstop','test_assembly')
        pending.sort(key=lambda item: early.index(item[0]) if item[0] in early else len(early))
        active={};success=True
        with futures.ThreadPoolExecutor(8) as executor:
            while pending or active:
                available=8-sum(cpu for cpu,_ in active.values())
                processes=11-sum(count for _,count in active.values())
                for item in pending.copy():
                    name,cpu,count,args=item
                    if cpu<=available and count<=processes:
                        active[executor.submit(run,name,args,folder,env)]=(cpu,count)
                        pending.remove(item);available-=cpu;processes-=count
                for job in futures.wait(active,return_when=futures.FIRST_COMPLETED).done:
                    success &= job.result()
                    del active[job]
        print(f'{"PASS" if success else "FAIL"} racing checks in {time.monotonic()-began:.1f}s',flush=True)
        return int(not success)


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--bench':
        script=ROOT/'loop_benchmark'/(sys.argv[3]+'.py')
        benchmark(script,int(sys.argv[2]),sys.argv[4:])
    else:
        sys.exit(main())
