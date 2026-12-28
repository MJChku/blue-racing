"""Drives side by side: two of one person, or of two people of one race when both agree; and what repeats or changes over several drives.

Everything stays in the garage folder on this computer. The other person's drive is looked at only while both have said yes, and only until the
game is closed. It says what was different at the same place on the track. It does not say who was better or bolder.
"""
import json,math,threading,time
import numpy as np
from circuit import LENGTH,index,section,sections
from moment import road
STEP=8                                         # metres between the values of a kept drive
KEEP=12
FIELDS=('v','y','brake','gas','front','rear')
def line(rows,T,S,V,Y,BRAKE,GAS,FRONT,REAR,ON):
    """The drive by place instead of time: the last time the car came past each place. None when too little of it was driven by hand."""
    r=[x for x in rows if x[ON]];out={}
    if len(r)<50:return None
    last=r[-1][S];r=[x for x in r if x[S]>last-LENGTH];s=np.array([x[S] for x in r]);keep=np.r_[True,np.diff(s)>.05];r=[x for x,k in zip(r,keep) if k];s=s[keep]
    if len(r)<30 or s[-1]-s[0]<300 or (np.diff(s)<=0).any():return None
    at=np.arange(math.ceil(s[0]/STEP),int(s[-1]//STEP)+1)*STEP;get=lambda i,k,d=0:[None if g>25 else (round(float(v)*k,d) if d else int(round(float(v)*k))) for v,g in zip(np.interp(at,s,[x[i] for x in r]),gap)]
    j=np.clip(np.searchsorted(s,at),1,len(s)-1);gap=s[j]-s[j-1]                       # a hole where somebody else drove
    return dict(first=int(at[0]//STEP),v=get(V,3.6,1),y=get(Y,1,2),brake=get(BRAKE,100),gas=get(GAS,100),front=get(FRONT,1),rear=get(REAR,1))
# ---------- what the garage keeps ----------
def remember(garage,owner,report):
    """Take the line out of the report and put this drive on the shelf of the last ones."""
    story=report.get('story')
    if not story:return
    way=story.pop('lap',None);race=story.pop('race',None);who=story.pop('who','')
    item=dict(id=story['id'],when=round(time.time()),kind=report.get('kind'),weather=report.get('weather'),km=story['km'],minutes=story['minutes'],fastest=story['fastest'],end='crash' if story.pop('wrecked',False) else 'lap' if report.get('laps') else 'left',
              moments=[dict(kind=m['kind'],place=m['place'],cause=next((c['id'] for c in m['causes']),'unknown')) for m in story['moments']],more=story['more'],totals=story.get('totals'),line=way)
    shelf=garage.read(owner,'drives',[]);garage.write(owner,'drives',(shelf+[item])[-KEEP:])
    if race:offer(race,garage.file(owner).name,who,item)
_races={};_lock=threading.Lock()
def offer(race,file,who,item):
    with _lock:
        _races.setdefault(race,{})[file]=dict(who=who,item=item,yes=False)
        while len(_races)>30:_races.pop(next(iter(_races)))
def partners(file,drive):
    """The other people of the race this drive belongs to, and who of them agrees."""
    with _lock:
        r=next((r for r in _races.values() if file in r and r[file]['item']['id']==drive),None)
        return None if not r or len(r)<2 else dict(mine=r[file]['yes'],others=[dict(k=k,who=v['who'],yes=v['yes']) for k,v in enumerate(r.values()) if v is not r[file]])
def agree(file,drive,yes):
    with _lock:
        for r in _races.values():
            if file in r and r[file]['item']['id']==drive:r[file]['yes']=yes is True
def theirs(file,drive,k):
    with _lock:
        r=next((list(r.values()) for r in _races.values() if file in r and r[file]['item']['id']==drive),None)
        if not r or type(k) is not int or not 0<=k<len(r):raise ValueError('That drive is not here any more')
        mine=next(v for v in r if v['item']['id']==drive)
        if not (mine['yes'] and r[k]['yes']):raise ValueError('Both drivers have to agree first')
        return r[k]['who'],r[k]['item']
# ---------- two drives ----------
def cut(l,a,b):
    """The part of a line between two places, as arrays with nan where nobody of interest drove."""
    n=int(LENGTH//STEP);out={}
    want=np.arange(int(a//STEP),int(b//STEP)+1)
    base=l['first'];size=len(l['v']);i=(want-base)%n;ok=i<size
    for k in FIELDS:out[k]=np.array([l[k][q] if o and l[k][q] is not None else np.nan for q,o in zip(i,ok)],float)
    return want*STEP,out
def longer(a,b,d,end):
    """Seconds that drive `a` needed more than `b` between two places, to a tenth; None when one of them did not drive it through. The one place where this number is made."""
    s,x=cut(a,d,end);_,y=cut(b,d,end);ok=~np.isnan(x['v'])&~np.isnan(y['v'])
    if ok.mean()<.95 or len(s)<6 or min(x['v'][ok].min(),y['v'][ok].min())<8:return None
    return round(float((STEP*3.6/x['v'][ok]-STEP*3.6/y['v'][ok]).sum()),1)
def spots(a,b):
    """Places that both drives came past, with the time between them there, the largest difference first."""
    out=[];edges=[d for d,_ in sections]+[LENGTH]
    for (d,name),end in zip(sections,edges[1:]):
        q=longer(a,b,d,end)
        if q is not None:out.append(dict(place=name,s=d,seconds=q))
    return sorted(out,key=lambda q:-abs(q['seconds']))
def braking(s,x):
    """Where the hardest braking of this stretch began: [place, speed]."""
    b=np.nan_to_num(x['brake'])
    if b.max()<20:return None
    k=int(b.argmax())
    while k>0 and b[k-1]>12:k-=1
    return [float(s[k]),float(x['v'][k])]
def side(a,b,place):
    """The same place in both drives. `a` is the drive that is looked at, `b` the one it is held against."""
    found=[(d,e) for (d,n),e in zip(sections,[d for d,_ in sections[1:]]+[LENGTH]) if n==place]
    if not found:raise ValueError('No such place')
    d,e=found[0];late=longer(a,b,d,e);d=max(0.,d-120);e=min(e,d+1500);s,x=cut(a,d,e);_,y=cut(b,d,e)
    if np.isnan(x['v']).mean()>.3 or np.isnan(y['v']).mean()>.3:raise ValueError('One of the two drives does not have this place')
    out=[];rows=lambda q:[[float(p),*[None if np.isnan(q[k][i]) else float(q[k][i]) for k in FIELDS]] for i,p in enumerate(s)]
    p,q=braking(s,x),braking(s,y);i,j=int(np.nanargmin(x['v'])),int(np.nanargmin(y['v']));apart=abs(float(s[i]-s[j]))
    if apart>60:out.append(dict(id='apart',metres=round(apart)))          # they slowed for different things, so their brakes do not compare
    elif p and q:out.append(dict(id='brake' if abs(p[0]-q[0])>=8 else 'brake_same',metres=round(abs(p[0]-q[0])),how='later' if p[0]>q[0] else 'earlier',a=round(p[1]),b=round(q[1])))
    elif p or q:out.append(dict(id='brake_one' if p else 'brake_other',kmh=round((p or q)[1])))
    u,w=float(x['v'][i]),float(y['v'][j]);out.append(dict(id='slow' if abs(u-w)>=2 else 'slow_same',a=round(u),b=round(w)))
    far=np.nan_to_num(np.abs(x['y']-y['y']));k=int(far.argmax())
    if far[k]>=1:out.append(dict(id='path',metres=round(float(far[k]),1),how='right' if x['y'][k]>y['y'][k] else 'left',at=round(float(s[k]-s[i]))))
    f=lambda z:float(np.nanmean(np.maximum(z['front'],z['rear'])))
    if abs(f(x)-f(y))>=4:out.append(dict(id='grip',a=round(f(x)),b=round(f(y))))
    if late is not None:out.append(dict(id='time' if late else 'time_same',seconds=abs(late),how='longer' if late>0 else 'shorter'))
    from learn import place as way
    xz=lambda q:way([[0,p,q['y'][i],0] for i,p in enumerate(s) if not np.isnan(q['y'][i])])
    at=lambda q,k:int((~np.isnan(q['y'][:k])).sum())
    return dict(place=place,xa=xz(x),xb=xz(y),slowest=[at(x,i),at(y,j)],from_=float(s[0]),to=float(s[-1]),facts=out,a=rows(x),b=rows(y),brake=[p and p[0],q and q[0]],road=road(float(s[0]),float(s[-1])))
# ---------- several drives ----------
ENOUGH=3.                                      # km that a drive needs to count here
def trend(shelf):
    """What repeats and what changes. Rates per 10 km or per cent of the time, so that a short drive and a long one can stand side by side."""
    l=[d for d in shelf if d['km']>=ENOUGH and d.get('totals')];out=dict(n=len(l),drives=[dict(when=d['when'],kind=d['kind'],weather=d['weather'],km=d['km'],**rates(d)) for d in l],repeats=[],changes=[])
    if len(l)<2:return out
    places,causes={},{}
    for d in l:
        for p in {m['place'] for m in d['moments']}:places.setdefault(p,[]).append(d['when'])
        for c in {m['cause'] for m in d['moments']}-{'unknown'}:causes.setdefault(c,[]).append(d['when'])
    out['repeats']=[dict(id='place',place=p,times=len(t),n=len(l)) for p,t in sorted(places.items(),key=lambda q:-len(q[1])) if len(t)>1][:3]+[dict(id='cause',cause=c,times=len(t),n=len(l)) for c,t in sorted(causes.items(),key=lambda q:-len(q[1])) if len(t)>1][:2]
    if len(l)>=4:
        k=len(l)//2;old,new=l[:k],l[k:];mean=lambda part,key:(lambda v:sum(a*b for a,b in v)/max(1e-9,sum(b for _,b in v)))([(rates(d)[key],d['km']) for d in part if rates(d)[key] is not None])
        for key,least in (('moments',.5),('close',2.),('blind',2.),('clean',8.)):
            if not any(rates(d)[key] is not None for d in old) or not any(rates(d)[key] is not None for d in new):continue
            a,b=mean(old,key),mean(new,key);same=abs(a-b)<max(least,.25*max(a,b));tidy=lambda x:int(round(x)) if key!='moments' or round(x,1)==round(x) else round(x,1)
            out['changes'].append(dict(id=key,how='same' if same else 'more' if b>a else 'less',before=tidy(a),now=tidy(b),old=len(old),new=len(new)))
    return out
def rates(d):
    t=d['totals'];return dict(moments=round(10*(len(d['moments'])+d.get('more',0))/max(.1,d['km']),1),close=round(100*t['close']/max(1.,t['seconds']),1) if t['met'] else None,blind=round(100*t['blind']/max(1.,t['seconds']),1),clean=round(100*t['clean']/t['stops']) if t['stops'] else None)
