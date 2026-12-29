"""Full-distance races: two laps with the whole field in every mode, and one with a planned stop, without model inference.
Reports lap times, incidents, places won and lost, and the state of every car at the flag. Takes about three minutes: a race cannot be split.
Usage: distance.py [mode ...] [--seed n[,n...]] [--weather Rain|Changing] [--mixed]. With --mixed the field drives the standard, the track and the qualifying build in turn. Without modes it runs all of them and `Stop`."""
import random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Journal,MODES,LAPS,secret
from circuit import LENGTH
from driver_policy import traffic
import mechanic,pit
MIXED='--mixed' in sys.argv
def race(case):
    mode,seed,sky=case;stop=mode=='Stop';random.seed(seed)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'race.db'),sky);a=room.join('Player',secret(),False);a.mode='Balanced' if stop else mode;room.start()
        if MIXED:mechanic.mix(room)
        n=0;order=[];moves=[];hot={};laps={c.name:[] for c in room.cars};news=[];near=0;skies=[];fuel={c.name:c.fuel for c in room.cars};end={}
        while room.t<1800 and not all(c.finish is not None or c.gone for c in room.cars):
            if n%6==0:a.pace=traffic(room,a)
            if stop and n==40:room.call(a,pit.parse('Box this lap, fresh tyres'))
            room.step();n+=1
            for c in room.cars:
                for e in c.events:
                    if c is not a or not e.startswith(('Pit crew','Pit stop','Box','In the')):news.append(f'{room.t:.0f} s {c.name}: {e}')
                c.events.clear()
                if c.finish is not None and c.name not in end:
                    end[c.name]=dict(at=c.finish,note=c.note,s=c.s,fuel=c.fuel,life=c.life,temps=[round(x) for x in c.temps],discs=[round(float(x)) for x in c.many('disc_temp')],
                        pads=round(max(map(float,c.many('pad_wear')))*1000,2),oil=float(c.one('oil_temp')),water=float(c.one('coolant_temp')),damage=round(max(*c.many('damage'),*c.scars,c.engine),2),lost=len(c.lost),stops=c.stops)
                if c.gone or c.finish is not None:continue
                if c.best and (not laps[c.name] or c.lapstart!=laps[c.name][-1][0]):laps[c.name].append((c.lapstart,round(c.lapstart-(laps[c.name][-1][0] if laps[c.name] else 0.),1)))
                h=hot.setdefault(c.name,[0.,0.,0.]);h[0]=max(h[0],*map(float,c.many('disc_temp')));h[1]=max(h[1],float(c.one('oil_temp')));h[2]=max(h[2],float(c.one('coolant_temp')))
            run=[c for c in room.cars if c.finish is None]
            if room.weather and n%2400==0:skies.append(f'{room.t:.0f} s rain {room.weather.rain:.2f}, {room.weather.water:.2f} mm')
            if n%40==0:
                now=[c.name for c in sorted(run,key=lambda c:-c.s)];kept=[x for x in order if x in now]
                near+=sum(0<b.s-c.s<35 for b in run for c in run)
                for i,x in enumerate(now):
                    for y in now[i+1:]:
                        if x in kept and y in kept and kept.index(x)>kept.index(y):moves.append((round(room.t),x,y))
                order=now
        out=[f'== {mode}, seed {seed}: {len(moves)} changes of place, cars within 35 m of the next {near/max(1,room.t):.1f} on average']
        for name,e in sorted(end.items(),key=lambda x:(-round(x[1]["s"]/LENGTH,2),x[1]['at'])):
            c=next(c for c in room.cars if c.name==name);h=hot[name]
            out.append(f"  {name:7} {e['note']:24} {e['at']:6.1f} s, laps {[x for _,x in laps[name]]}, {c.incidents} incidents, fuel {fuel[name]:.0f}->{e['fuel']:.1f} L, tyres {e['life']:.0f}% {e['temps']} C, discs {e['discs']} peak {h[0]:.0f}, pads -{e['pads']} mm, oil {h[1]:.0f}, coolant {h[2]:.0f} peak, damage {e['damage']}, lost {e['lost']}, stops {e['stops']}")
        out+=[f'  not finished: {c.name} at {c.s:.0f} m' for c in room.cars if c.name not in end]
        out.append('  moves: '+', '.join(f'{t} s {x}>{y}' for t,x,y in moves[:40]));out.append('  news: '+' | '.join(news[:30]))
        if skies:out.append('  weather: '+' | '.join(skies)+' | tyres '+', '.join(c.name+' '+c.fitted['tyres'] for c in room.cars))
        return '\n'.join(out)
if __name__=='__main__':
    args=sys.argv[1:];seeds=[int(x) for x in args.pop(args.index('--seed')+1).split(',')] if '--seed' in args else [1];args=[x for x in args if x not in('--seed','--mixed')];sky=args.pop(args.index('--weather')+1) if '--weather' in args else 'Dry';args=[x for x in args if x!='--weather']
    with Pool(16) as pool:
        for row in pool.imap(race,[(m,s,sky) for m in (args or [*MODES,'Stop']) for s in seeds]):print(row,flush=True)
