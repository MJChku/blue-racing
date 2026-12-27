"""Crash checks: meet the rail at a known speed and angle, follow the wreck until it rests, and follow the damage into the owner's garage."""
import math,sys,tempfile
from collections import deque
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Arena,Journal,Garage,secret
from wall import place

def crash(case):
    speed,angle=case
    with tempfile.TemporaryDirectory() as tmp:
        arena=Arena(Journal(Path(tmp)/'race.db'),Garage(Path(tmp)/'garage'));owner=secret()
        room=arena.rooms[arena.request(dict(op='practice',owner=owner,name='Test'))['room']];a=room.cars[0]
        for c in room.cars[1:]:room.world.car_remove(c.car)
        room.cars=[a];room.run='racing';place(room,a,speed,angle);a.hits=deque();turned=0.;first=None;touch=[];last=a.yaw;roof=False;loose=0
        while a.finish is None and room.t<45:
            before=(a.v,a.yaw+a.beta);a.direct=(0.,0. if first else min(1.,max(0.,.25+(speed/3.6-a.v)*.5)),0.);room.step()
            if first is None and any(h['other']==-1 for h in a.hits):first=before
            turned+=abs(math.remainder(a.yaw-last,math.tau));last=a.yaw;roof|=a.roofed;loose=max(loose,len(room.loose))
        hits=[h for h in a.hits if h['closing']>1 and h['other']==-1];ground=sum(h['closing']>1 and h['other']==-2 for h in a.hits);ended,rest=a.finish,a.speed
        if a.finish is None:room.close(a)
        arena.keep(room);car=arena.garage.car(owner);ready=car.inspect()['ready']
        try:arena.request(dict(op='practice',owner=owner,name='Test'));start='starts again'
        except ValueError as e:start='refused: '+str(e)[:70]
        assert ready==(start=='starts again'),start
        job=car.act(dict(op='service',scope='all'));assert car.inspect()['ready']
        arena.garage.save(owner);arena.request(dict(op='practice',owner=owner,name='Test'))
        return (f"asked {speed} km/h at {angle} degrees, met the rail at {first[0]*3.6:.0f} km/h and {abs(math.degrees(first[1])):.1f} degrees ({abs(first[0]*math.sin(first[1]))*3.6:.0f} km/h across): {len(hits)} rail hits {[(round(h['t']-hits[0]['t'],1),round(h['closing']*3.6)) for h in hits]} (s, km/h), {ground} ground hits, hardest {max((h['closing'] for h in hits),default=0)*3.6:.0f} km/h, turned {math.degrees(turned):.0f} degrees, "
                f"roof {roof}, loose bodies {loose}, {a.note or 'still running'} at {ended or room.t:.1f} s and {rest*3.6:.0f} km/h | {len(a.bill)} damaged parts, {start} | workshop {job['seconds']/60:.0f} min")
if __name__=='__main__':
    with Pool(6) as pool:
        for row in pool.imap(crash,[(60,10),(100,20),(120,45),(180,5),(180,25),(250,10)]):print(row,flush=True)
