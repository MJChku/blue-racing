"""Rebuild the player's screw chart on a fixed stretch of the real track.

Run python3 loop_benchmark/screws.py > loop_transformer/SCREWS.md.
--long drives a full lap for each admitted setup. --csv prints the raw measurements.
"""
import argparse
import csv
import math
import multiprocessing
import os
from pathlib import Path
import random
import sys
import tempfile

for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Assembly, Car, Room, Journal, Driver, LENGTH, TICK
from parts.tables import SCREWS, TOOLS
import native,racing

GROUPS=[
    ('Wheel nuts','rim.fl.s1'), ('Hub bearing bolts','bearing.fl.s1'),
    ('Toe link','tie.fl.inner'), ('Lower link at upright','lower_front.fl.outer'),
    ('Damper top','damper.fl.upper'), ('Anti-roll bar link','arb_link.fl.lower'),
    ('Caliper bolts','caliper.fl.mount1'), ('Disc bolts','disc.fl.s1'),
    ('Left front engine mount to tub','engine_mount.1.s1'), ('Cylinder head, left bank','head.l.s1'),
    ('Turbo flange','turbo.l.s1'), ('Splitter mounts','splitter.s1'),
    ('Rear wing to left post','wing.l1'), ('Steering rack','rack.s1'), ('Battery strap','battery.s1')]
LEVELS=(100,70,40,10,0,150)


def group(key):
    screw=SCREWS[key]
    return [i for i,s in SCREWS.items() if (s['part'],s['onto'],s['joint'])==
            (screw['part'],screw['onto'],screw['joint'])]


def set_torque(a,ids,percent):
    for i in ids:
        s=SCREWS[i]
        tool=max((t for t in TOOLS.values() if t['reads'] and s['head'] in t['heads']
                  and s['size'] in t['sizes']),key=lambda t:t['maxTorque'])['id']
        a.act(dict(op='turn',id=i,tool=tool,turns=-100))
        if percent:
            a.act(dict(op='torque',id=i,tool=tool,target=s['torque']*percent/100))
        else:
            a.act(dict(op='turn',id=i,tool=tool,turns=s['turns']))


def trial(case):
    label,key,percent,long,home=case
    random.seed(917)
    native.open_(Path(home)/'driver')
    a=Assembly();ids=group(key);joint=SCREWS[key]['joint']
    set_torque(a,ids,percent)
    initial=sum(a.screws[i][1] for i in ids)
    turns={i:a.screws[i][0] for i in ids}
    inspected=a.inspect()
    reasons=[p['text'] for p in inspected['problems'] if p['level']=='stop']
    warn=[p['text'] for p in inspected['problems'] if p.get('part')==SCREWS[key]['part'] and p['level']!='stop']
    installed=a.installed_joint(joint)
    row=dict(group=label,id=key,n=len(ids),Nm=SCREWS[key]['torque'],percent=percent,
             garage='; '.join(reasons+warn) or 'Ready',clamp_kN=initial/1000,
             breakaway_kN=installed[5]/1000 if len(installed)==6 else None,
             factor=installed[0],play_mm=1000*installed[1],backed_out_turns=None,peak_kN=None,slip_mm=None,clamp_lost_pct=None,broken=sum(a.screws[i][3]<=0 for i in ids),
             stretched=sum(0<a.screws[i][3]<.999 for i in ids),result='blocked',elapsed=None,distance_m=0.)
    if reasons:return row
    room=Room(True,Journal(Path(home)/f'{key}-{percent}-{int(long)}.sqlite'))
    car=Car('Test driver',2,owner='test',external=True,assembly=a)
    # Identical driver, speed plan, weather, fuel and initial pose for every case.
    std=Car('Reference',2);car.driver=Driver(racing.learn(std.spec,std.joints),1.)
    car.driver.seed=0.;car.luck=0.;car.mode='Push';car.driver.limit('Push')
    room.cars.append(car);room.place(car);room.run='racing'
    start=car.s;target=start+(LENGTH if long else 1000.);limit=900 if long else 70
    while car.s<target and car.finish is None and room.t<limit:
        previous=car.s
        room.step()
    room.wear(car);a=car.assembly
    end=room.t
    if car.s>=target:end-=TICK*(car.s-target)/(car.s-previous)
    load,slip,_=a.loads.get(joint,(0.,0.,False))
    remaining=sum(a.screws[i][1] for i in ids)
    row.update(peak_kN=load/1000,slip_mm=1000*slip,
               backed_out_turns=max((turns[i]-a.screws[i][0] for i in ids if a.screws[i][3]>0),default=None),
               clamp_lost_pct=100*(initial-remaining)/initial if initial else None,
               broken=sum(a.screws[i][3]<=0 for i in ids),distance_m=car.s-start,
               result='finished' if car.s>=target else 'retired' if car.finish is not None else 'timed out',
               elapsed=end)
    return row


def verify(rows):
    assert len(rows)==len(GROUPS)*len(LEVELS)
    for label,_ in GROUPS:
        cases=[r for r in rows if r['group']==label]
        assert [r['percent'] for r in cases]==list(LEVELS)
        reference=cases[0]
        assert reference['garage']=='Ready' and reference['result']=='finished',reference
        for r in cases:
            if r['percent']<=100:
                assert math.isclose(r['clamp_kN'],reference['clamp_kN']*r['percent']/100,abs_tol=1e-6),r
            if r['result']=='blocked':
                assert r['garage']!='Ready' and r['elapsed'] is None,r
            else:
                assert all(math.isfinite(r[k]) for k in ('peak_kN','elapsed','distance_m','slip_mm')),r
    baseline=[r['elapsed'] for r in rows if r['percent']==100]
    assert max(baseline)-min(baseline)<1e-3,'Reference runs diverged'      # a strap that was opened settles once more under its battery
    by_case={(r['id'],r['percent']):r for r in rows}
    tight=by_case['rim.fl.s1',100]
    loose=by_case['rim.fl.s1',10]
    assert loose['breakaway_kN']<tight['breakaway_kN'],loose
    assert loose['clamp_lost_pct']>tight['clamp_lost_pct'],loose
    if tight['distance_m']<LENGTH:
        head=by_case['head.l.s1',10]
        assert head['result']=='retired' or (head['result']=='finished' and head['elapsed']>baseline[0]),head
    assert by_case['head.l.s1',0]['result']=='blocked'
    assert by_case['tie.fl.inner',150]['stretched'] or by_case['tie.fl.inner',150]['broken']


def report(rows,long,lap_rows):
    clean=next(r for r in rows if r['percent']==100)
    assert clean['result']=='finished',clean
    base=clean['elapsed']
    print('# What the torque wrench changes\n')
    print(f"One driver on the dry Nordschleife, starting at 94 km/h. The correctly tightened car covered the {'lap' if long else 'first 1,000 m'} in {base:.2f} s. "
          "Each run changed just the named group. Left-front hardware is used where a corner is named. At 0% the screws are seated with no clamping force. At 150% the crew actually pulls the wrench, so a stretched or snapped screw stays that way.\n")
    print("Each cell gives **seconds lost / percentage of starting clamp lost on track**. A minus sign means a quicker run on this stretch. A dash means there was no initial clamp. **!** is a garage warning, **S** permanent stretch and **B** a broken or lost screw. **Stop** means the garage refused the start. A retired car shows the distance reached.\n")
    print('| Group (number × correct N·m) | Correct clamp / peak joint load (kN) | '+' | '.join(f'{v}%' for v in LEVELS)+' |')
    print('|---|---|'+'---|'*len(LEVELS))
    for label,key in GROUPS:
        series=[r for r in rows if r['group']==label]
        cells=[]
        for r in series:
            mark=('!' if r['garage']!='Ready' and r['result']!='blocked' else '')+('S' if r['stretched'] else '')+('B' if r['broken'] else '')
            loss=r['clamp_lost_pct']
            if r['result']=='blocked':value='Stop'
            elif r['result']!='finished':value=f"{r['result']} {r['distance_m']:.0f} m"
            else:
                delta=r['elapsed']-base
                seconds='0' if abs(delta)<.005 else f'{delta:+.2f}'
                value=seconds+' / '+('–' if loss is None else f'{loss:.1f}')
            cells.append(value+mark)
        r=series[0]
        print(f"| {label} ({r['n']} × {r['Nm']:g}) | {r['clamp_kN']:.1f} / {r['peak_kN']:.1f} | "+' | '.join(cells)+' |')
    print("\nClamp is the force pressing the selected faces together. Peak load is the largest force the whole joint carried in the reference run. Times are rounded to the nearest hundredth of a second. The short run measures immediate loosening. Fatigue can take many laps.\n")
    by_case={(r['id'],r['percent']):r for r in rows}
    wheel=by_case['rim.fl.s1',10];rack=by_case['rack.s1',0]
    print(f"At 10% torque the five wheel nuts start to slide at {wheel['breakaway_kN']:.1f} kN, against {by_case['rim.fl.s1',100]['breakaway_kN']:.1f} kN at the correct torque. "
          f"With the rack bolts seated by hand, the rack logged {rack['slip_mm']:.0f} mm of back-and-forth travel in total. A loose head leaks gas under load. The battery strap hardly affects the time here.\n")
    lap={(r['id'],r['percent']):r for r in lap_rows}
    reference=lap['rim.fl.s1',100];wheel_lap=lap['rim.fl.s1',10];slack_lap=lap.get(('rim.fl.s1',5));head_lap=lap['head.l.s1',10]
    def lap_result(row):
        if row['result']=='finished':
            difference=row['elapsed']-reference['elapsed']
            return f"finished {abs(difference):.2f} s {'later' if difference>=0 else 'earlier'}"
        return f"{row['result']} after {row['distance_m']/1000:.2f} km"
    print(f"**Over a full lap.** The reference took {reference['elapsed']:.2f} s. With the wheel nuts at 10% the car {lap_result(wheel_lap)}{', at 5% it '+lap_result(slack_lap) if slack_lap else ''}. With the left cylinder head at 10% it {lap_result(head_lap)}.\n")
    print("**Play without a loss.** A nut that is still on its thread leaves its joint only the clearance of the hole, at most .4 mm. Gas blows out of a turbo flange that is only seated by hand, and the wastegate makes up for it. "
          "The disc slaps against its bolts when the brakes come on, the anti-roll bar acts only after its play, and the eye of a damper floats while the force changes sign. All this costs hundredths of a second. It gets serious once the nut is gone.\n")
    sample=Assembly();bolt='tie.fl.inner';set_torque(sample,[bolt],200)
    if sample.screws[bolt][3]==0:
        cleared=sample.inspect()['ready']
        print(f"At twice the specified torque, the {SCREWS[bolt]['torque']:g} N·m toe-link bolt snapped before the wrench clicked. The garage {'allowed' if cleared else 'refused'} the start.\n")
    print("Run `python3 loop_benchmark/screws.py --csv` for each garage message, installed sliding threshold, measured joint travel, turns backed out and clamp loss. Add `--long` to follow each car for a full lap from the same rolling start.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--long',action='store_true');parser.add_argument('--csv',action='store_true')
    parser.add_argument('--summary',action='store_true',help='print one result for the check runner')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=7)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as home:
        native.open_(Path(home)/'driver')
        std=Car('Reference',2);racing.learn(std.spec,std.joints)
        cases=[(label,key,p,args.long,home) for label,key in GROUPS for p in LEVELS]
        with multiprocessing.Pool(args.jobs) as pool:
            rows=pool.map(trial,cases,chunksize=1)
            lap_rows=rows
            if not (args.long or args.csv or args.summary):
                # A full lap gives the loosening measured in the short run time to cause a failure.
                examples=[(label,key,p,True,home) for label,key,p,_,_ in cases
                          if (key,p) in {('rim.fl.s1',100),('rim.fl.s1',10),('head.l.s1',10)}]
                examples.append(('Wheel nuts','rim.fl.s1',5,True,home))      # the level at which the nuts run off
                lap_rows=pool.map(trial,examples,chunksize=1)
    verify(rows)
    if args.summary:
        print(f"{len(rows)} torque settings, "+', '.join(f"{sum(r['result']==state for r in rows)} {state}" for state in ('finished','retired','timed out','blocked')))
    elif args.csv:
        writer=csv.DictWriter(sys.stdout,rows[0].keys());writer.writeheader();writer.writerows(rows)
    else:report(rows,args.long,lap_rows)

if __name__=='__main__':
    if hasattr(os,'nice'):os.nice(max(0,15-os.nice(0)))
    main()
