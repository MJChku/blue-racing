"""What a recorded moment shows, as names and numbers: the pictures of its seconds, the chain from what could be seen to what followed, and the
car's part in it. The words are in learn/<language>/review.json. Everything is recorded, or worked out from the recording as it says here;
`by` tells which. A loose screw is never named: only what somebody at the wheel would have heard or felt, or a look at the car would have shown.
"""
import math
import numpy as np
import sight
from assembly import CORNERS,PARTS
from circuit import LENGTH,STEP,center,half,index,rail_left,rail_right,section
from driver import ARC
from engine import JOINTS,SPEC
BEFORE,AFTER=6.,2.5
SIDES=('front left','front right','rear left','rear right')
def grip(spec,ratios,angles,share=(1.,)*4):
    """How far each tyre is used, 1 where the whole patch slides: the brush model, which the engine uses too (engine/tyre.cpp). `share`: what water leaves of the friction.
    The engine does not report the forces of the tyres; heat, dirt and kerbs are left out, so this is an estimate."""
    f=lambda k,i:float(spec[SPEC[k].start+i])
    return [math.hypot(f('tyre_long',i)*ratios[i],f('tyre_cornering',i)*math.tan(max(-1.4,min(1.4,angles[i]))))/max(.05,3*f('tyre_mu',i)*share[i]) for i in range(4)]
def force(x):x=min(1.,x);return x*(3-3*x+x*x)                         # share of the grip that a tyre gives at this slip
def pose(raw):
    w,x,y,z=raw['quaternion'];p=raw['position'];return [p[0],p[2],math.atan2(2*(x*z+w*y),1-2*(x*x+y*y))]
def spot(raw,i):
    """Where wheel i stands on the map: the engine gives it from the middle of the car."""
    x,z,h=pose(raw);c,n=math.cos(h),math.sin(h);u,w=raw['wheel_position'][3*i],raw['wheel_position'][3*i+2];return [round(x+u*c+w*n,2),round(z-u*n+w*c,2)]
def look(a,room,ratio):
    """One line of the notes, twenty times per second. Reading only; the engine's answer is not changed afterwards, so it is kept as it is."""
    return (room.t,a.raw,a.gas,a.brake,a.steering*ratio,getattr(a,'depths',None) or (0.,)*4,a.turned,[(b.id,b.name,b.color,b.raw) for b in room.cars if b is not a and not b.gone and abs(math.remainder(b.s-a.s,LENGTH))<120])
def seconds(looks,t0,spec,skill,limit):
    """The seconds round t0, ten times each: time, place, speed, what it could be, feet, hands, tyres, and the way over the road from above."""
    rows=[x for x in looks if t0-BEFORE-1e-6<=x[0]<=t0+AFTER][::2];out=dict(t=[],s=[],y=[],v=[],limit=[],gas=[],brake=[],wheel=[],grip=[],slide=[],at=[],marks=[]);others={}
    for t,raw,gas,brake,wheel,depths,turned,near in rows:
        v=max(0.,raw['velocity'][2]);use=grip(spec,raw['slip_ratio'],raw['slip_angle'],[skill.left(1000*d,v) for d in depths]);on=[l>200 for l in raw['load']];l=limit(raw['s'],1000*sum(depths)/4)
        for k,x in dict(t=round(t-t0,2),s=round(raw['s'],1),y=round(raw['y'],2),v=round(v*3.6,1),limit=None if l>=94 else round(l*3.6),gas=round(100*gas),brake=round(100*brake),wheel=round(wheel),slide=round(math.degrees(turned),1),
            grip=[round(100*force(u)) if u<1 and o else 101 if o else 0 for u,o in zip(use,on)],at=[round(x,2) for x in pose(raw)]).items():out[k].append(x)
        out['marks'].append([spot(raw,i) if on[i] and use[i]>=1 and v>3 else None for i in range(4)])
        for i,name,colour,r in near:others.setdefault(i,dict(name=name,color=colour,at=[]))['at'].append([round(t-t0,2),*[round(x,2) for x in pose(r)]])
    return dict(out,others=[o for o in others.values() if len(o['at'])>3][:6])
def road(s0,s1):
    """The road from above between two places: both edges of the tarmac and both rails, as [x, z] in metres."""
    n=len(center);i=np.arange(int(s0//STEP),int(s1//STEP)+1)%n;t=center[(i+1)%n]-center[i-1];t=t/np.linalg.norm(t,axis=1)[:,None];right=np.stack([-t[:,1],t[:,0]],1);c=center[i]
    line=lambda d:(c+right*np.reshape(d,(-1,1))).round(2).tolist()
    return dict(left=line(-half[i]),right=line(half[i]),rails=[line(-rail_left[i]),line(rail_right[i])])

# ---------- the chain ----------
def chain(kind,m,hit,rows,see,t0,s0,stop,limit):
    """From what could be seen to what followed. `m` is `seconds`, `rows` the notes of learn.Recorder, `see` how far the road is in sight, `stop` the metres to a stand."""
    from learn import T,S,V,GAP,WATER
    t=np.array(m['t']);v=np.array(m['v']);gas,brake,wheel=(np.array(m[k],float) for k in ('gas','brake','wheel'));g=np.array(m['grip'],float);pre=t<=.05;out=[];add=lambda step,id,by,**n:out.append(dict(step=step,id=id,by=by,**n))
    # Seen
    past=[x for x in rows if x[T]<=t0];lead=[]
    for x in reversed(past):
        if x[GAP] is None and t0-x[T]<.6:continue                  # already side by side, or touching
        if x[GAP] is None or t0-x[T]>12:break
        lead.append(x)
    if not lead:lead=[x for x in reversed(past) if t0-x[T]<4 and x[GAP] is not None]
    if kind=='car' and lead:add('seen','lead','recorded',seconds=round(t0-lead[-1][T],1),first=round(lead[-1][GAP]),last=round(lead[0][GAP]),pause=round(lead[0][GAP]/max(1.,lead[0][V]),1))
    elif kind=='car':add('seen','beside','recorded')
    else:
        first=None
        for x in reversed(past):
            if s0-x[S]>390 or x[S]+see[index(x[S])]<s0:break
            first=x
        if first and t0-first[T]>.3:add('seen','sight','worked',metres=round(s0-first[S]),seconds=round(t0-first[T],1))
        slow=[(limit(s0+d,0.),d) for d in range(-40,90,8)];l,d=min(slow)
        if l<90:add('seen','bend','worked',limit=round(3.6*l),ahead=section(s0+d))
    blind=[(stop(x[V],x[WATER])-see[index(x[S])],x) for x in past if t0-x[T]<5 and x[V]>14]
    if blind and max(blind,key=lambda q:q[0])[0]>10:_,x=max(blind,key=lambda q:q[0]);add('seen','blind','worked',kmh=round(3.6*x[V]),need=round(stop(x[V],x[WATER])),far=round(see[index(x[S])]))
    # Done
    on=np.flatnonzero(pre&(brake>15))
    if len(on):
        k=on[-1]
        while k-1 in on or k-2 in on:k-=1
        add('did','braked','recorded',ago=round(-t[k],1),kmh=round(v[k]),down=round(v[pre][-1]),most=round(brake[pre][k:].max()))
    else:add('did','unbraked','recorded')
    if gas[pre][-1]>30:add('did','gas','recorded',gas=round(gas[pre][-1]))
    elif len(f:=np.flatnonzero(pre&(gas>30))):add('did','lifted','recorded',ago=round(-t[f[-1]],1))
    late=pre&(t>-3);turn=np.abs(wheel[late]).max() if late.any() else 0
    add('did','steered' if turn>=8 else 'straight','recorded',turn=round(turn),side='right' if turn and wheel[late][np.abs(wheel[late]).argmax()]>0 else 'left')
    # What the tyres could give
    near=pre&(t>-2.5);pairs=[(v[i]/m['limit'][i],i) for i in np.flatnonzero(near) if m['limit'][i]]
    if pairs:q,i=max(pairs);add('could','over' if q>1.03 else 'within','worked',kmh=round(v[i]),limit=m['limit'][i],over=round(100*(q-1)))
    front,rear=g[:,:2].max(1),g[:,2:].max(1);most=lambda x:round(min(100,x[near].max())) if near.any() else 0
    add('could','used','worked',front=most(front),rear=most(rear))
    wet=max((x[WATER] for x in past[-25:]),default=0.)
    if wet>.1:add('could','wet','recorded',water=round(wet,1))
    # What followed
    f,r=began(t,g[:,:2]),began(t,g[:,2:]);turned=max(m['slide']) if m['slide'] else 0
    if f is not None and r is not None and abs(f-r)<.15:add('then','all','worked',at=round(min(f,r),1))
    else:
        for x,id in sorted((x,id) for x,id in ((f,'front'),(r,'rear')) if x is not None):add('then',id,'worked',at=round(x,1))
    # The name for it only when the body agrees: it turns away when the rear lets go, and hardly at all when only the front does.
    if r is not None and turned>=10:add('then','oversteer','recorded',slide=round(turned))
    elif f is not None and r is None and turned<6:add('then','understeer','recorded',slide=round(turned))
    elif turned>8:add('then','slid','recorded',slide=round(turned))
    after=wheel[(t>0)&(t<=(hit['t']-t0 if hit else 9))]
    if len(after) and np.abs(after).max()>=90:k=np.abs(after).argmax();add('then','wheel','recorded',turn=round(abs(after[k])),side='right' if after[k]>0 else 'left')
    if hit:add('then','hit' if hit['kind']!='car' else 'touched','recorded',at=round(hit['t']-t0,1),size=hit['size'])
    end=v[-1] if len(v) else 0
    if not hit:add('then','kept','recorded',kmh=round(end))
    return out
def began(t,g):
    """When an axle let go: from then on every tyre of it that carried load slid for at least 0.3 s. A single tyre for a moment is not an axle."""
    down=g>0;all_=down.any(1)&((g>100)|~down).all(1)
    for i in np.flatnonzero((t>-2.5)&(t<=1.)):
        if i+3<=len(t) and all_[i:i+3].all():return float(t[i])
    return None
def sure(kind,causes,links):
    """How far the recording settles the cause: clear, likely or open. Clear needs a measured margin that is larger than the error of the estimate."""
    ids=[c['id'] for c in causes]
    if not ids or ids[0]=='unknown':return 'open'
    c=causes[0]
    if c['id']=='fast' and c['over']>=12 or c['id']=='close' and c['gap_s']<.7 or c['id'] in('straight','still') or c['id']=='water' and c['left']<50:return 'clear'
    return 'likely'

# ---------- the car's part ----------
def parts(a,raw,begin,mode):
    """What the car itself brought to this moment, as far as an instrument, a hand, an ear or a look would tell. Every entry names a part whose page explains it."""
    out=[];spec=a.spec;f=lambda k,i=0:float(spec[SPEC[k].start+i]);add=lambda id,part,**n:out.append(dict(id=id,part=part,**n))
    temp,carcass,disc,gas=raw['tread_temp'],raw['carcass_temp'],raw['disc_temp'],raw['pressure'];best,width=f('tyre_temp_best'),f('tyre_temp_width')
    i=min(range(4),key=lambda i:carcass[i]);j=max(range(4),key=lambda i:temp[i])
    if carcass[i]<best-.75*width:add('cold','tyre.'+CORNERS[i],where=SIDES[i],temp=round(carcass[i]),best=round(best))
    if temp[j]>best+1.2*width:add('hot','tyre.'+CORNERS[j],where=SIDES[j],temp=round(temp[j]),best=round(best))
    i=min(range(4),key=lambda i:gas[i]-f('tyre_pressure',i))
    if raw['burst'][i]>.5 or gas[i]<.75*f('tyre_pressure',i):add('flat','tyre.'+CORNERS[i],where=SIDES[i],pressure=round(gas[i]/1e5,2),cold=round(f('tyre_pressure',i)/1e5,2))
    used=[1-(1-u)*(1-w) for u,w in zip(a.used,a.stint_wear('wear'))];i=max(range(4),key=lambda i:used[i])
    if used[i]>.35:add('worn','tyre.'+CORNERS[i],where=SIDES[i],worn=round(100*used[i]))
    if max(raw['flat_depth'])>.0004:i=max(range(4),key=lambda i:raw['flat_depth'][i]);add('flatspot','tyre.'+CORNERS[i],where=SIDES[i])
    t,mu=([float(x) for x in spec[SPEC[k]]] for k in ('pad_temp','pad_mu'));mu=mu[:len(t)];i=max(range(4),key=lambda i:disc[i]);now=float(np.interp(disc[i],t,mu))
    if disc[i]>t[int(np.argmax(mu))] and now<.9*max(mu):add('fade','disc.'+CORNERS[i],where=SIDES[i],temp=round(disc[i]),left=round(100*now/max(mu)))
    c=min(range(4),key=lambda i:disc[i]);cold=float(np.interp(disc[c],t,mu))
    if mode['braked'] and cold<.8*max(mu):add('coldbrake','pad_outer.'+CORNERS[c],where=SIDES[c],temp=round(disc[c]),left=round(100*cold/max(mu)))
    if max(raw['line_air'])>.02:i=max(range(4),key=lambda i:raw['line_air'][i]);add('pedal','brake_hose.'+CORNERS[i])          # felt as a long pedal
    toe=raw['toe_deg'];i=2 if abs(toe[2])>=abs(toe[3]) else 3
    if abs(toe[i])>1.:add('crooked','tie.'+CORNERS[i],where=SIDES[i],angle=round(abs(toe[i]),1))
    for name,part in mode['lost'][:2]:add('lost',part,name=name)
    for where,part,watt in mode['knocks'][:2]:add('knock',part,where=where)
    if raw['engine_health']<.85:add('engine','block')
    if mode['tc']:add('tc_off','abs_unit')
    if mode['abs']:add('abs_off','abs_unit')
    if mode['locked']=='rear':add('rearlock','balance_bar',front=round(100*mode['share']))
    for p in begin[:2]:add('seen_before',p,name=PARTS[p]['name'])
    return out,dict(tyres=[round(x) for x in temp],inside=[round(x) for x in carcass],best=round(best),pressure=[round(x/1e5,2) for x in gas],rubber=[round(100*(1-u)) for u in used],discs=[round(x) for x in disc])
def visible(car):
    """Parts of which a look round the car before the drive would have shown a fault: a gap, a missing screw, damage."""
    out=[]
    for p in sight.report(car)['problems']:
        if p.get('part') in PARTS and p['part'] not in out:out.append(p['part'])
    return out
def knocks(a):
    """Corners from which loose parts can be heard now, loudest first: [corner, a part of that corner whose page tells how to look for play, W]. Never which screw."""
    out={}
    for i in range(4):
        w=sum(float(a.blows_w[j]) for j in _corner(i))
        w+=sum(x[1] for p,x in a.assembly.knocks.items() if p.split(':')[0].endswith('.'+CORNERS[i]))
        if w>HEARD:out[i]=w
    return [[SIDES[i],'hub.'+CORNERS[i],round(w,3)] for i,w in sorted(out.items(),key=lambda q:-q[1])]
def lost(j):
    """A joint that gave way, in plain words, and a part there whose page explains it."""
    from arena import joint_name
    corner=next((i for i in range(4) if j in _corner(i)),None);return [joint_name(j),'hub.'+CORNERS[corner] if corner is not None else 'floor']
HEARD=.02                                      # W of blows from which a person in the car hears them (estimate)
def _corner(i):
    """The joints of one wheel in the engine's list."""
    out=[]
    for name,span in JOINTS.items():
        n=span.stop-span.start
        if name in('wheel','hub','bearing','upright','caliper','coil_top','coil_bottom'):out.append(span.start+i)
        elif name in('link_in','link_out') and n==20:out+=range(span.start+5*i,span.start+5*i+5)
    return out
