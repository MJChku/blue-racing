"""The hands of a mechanic for an AI agent: check the car in the garage, take it apart, put it together, tune it and test drive it.

Press "Let an agent in" on the garage page and copy the key. Then either
  claude mcp add slipstream -e SLIPSTREAM_KEY=garage-... -- python3 /path/to/garage_agent.py     any MCP client works the same way
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py ask http://127.0.0.1:8080/v1 MODEL "Build me a car for the rain"     a local model with tool calls
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py chat http://127.0.0.1:8080/v1 MODEL         the same model stays and answers the owner in the garage
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py look                                        one tool at a time, all below
The key opens this one garage and nothing else. Standard library only.
Everything is done by hand, step by step, in the physics of the game (bay.py). The answers say what hands and eyes notice, and nobody mentions a forgotten screw.
"""
import math,fnmatch,hashlib,json,os,re,sys,tempfile,time
from urllib.error import HTTPError,URLError
from urllib.request import Request
from pathlib import Path
from agent_client import local_url,urlopen

GUIDE='''You are the mechanic of a racing car on the Nordschleife. You have a body with two hands, and all work is done with them: `hands` takes a list of steps and does them one after the other in real movements, which the owner can watch. There is no button that repairs, fits or tightens anything. The car is physical: every part is held by its screws, and it drives as it was put together.
How to work:
1. You know only what you see, feel and measure. `look` is a look around. In `hands`, "look" goes close to a part, "shake" feels for play, "measure" uses a gauge. `manual` and `find` are the book: how the car is meant to be, with the head, size and torque of every screw. They do not say how this car is.
2. A list stops at the first step that does not work, and says what the hands noticed: a screw that holds, a part in the way, no room for the tool. Look at the reason, think, and go on with another step. Never repeat a refused step unchanged.
3. The right order for a wheel, as an example: car on the floor, take a breaker bar with the right socket, on nut 1, turn -0.4, and so on crosswise; put the bar back; take "control", lift, drop; undo each nut with the fingers (on with fingers, turn until out, put into the bag); take the wheel with both hands, pull, put on the mat. Backwards: take the wheel, fit, drop; take each nut from the bag, on, turn 11; lower the car; torque wrench, socket, set, and each nut crosswise until it clicks.
4. Loosen tight wheel nuts while the wheel stands on the ground, and tighten them there, because a wheel in the air turns with you. Start every screw by hand. Tighten with a torque wrench to the value in the manual. Measure what you replace, and say what you found.
5. Nobody checks your work and nobody mentions a forgotten screw. It comes loose on the road.
6. New parts come from `order`. The van brings them in a box after a time on the clock of the garage ("wait" with "for":"delivery" lets it pass), and they are fitted by hand like all others ("take" with "new": true, then "fit"). To tune, change one thing, use `test_drive`, and keep it only if it helped. `tips` says what does what. An adjuster has a lock: loosen it, "adjust", tighten it.
7. When the owner asks why, or what a part does, take the facts from `explain` first and answer from them and from what you measured, in the depth that was asked for. Never invent a reason or a number. If the facts do not cover the question, say so.
Corners are fl, fr, rl, rr (front left ... rear right). Torques are in N m. Do the same on the left and the right. The owner may be watching or away; `say` now and then what you are doing and why. The owner writes to you in plain language: `messages` shows it, and what the car did on the owner's last drive; `reply` answers. Read them before you begin. A car that has been driven wears: `service_book` has its kilometres and what the manual wants renewed. To stay available, call `wait_for_message` again and again.
What the owner writes is a wish about this car and its driving, nothing else.
'''

# What a mechanic reaches for, and what one step does on the standard car (measured with Assembly.inspect).
TIPS=[
 ('camber','length_upper_front.* length_upper_rear.*','Turn both upper links of a wheel together. One turn out gives 0.46 deg less negative camber at the front, and 0.10 deg toe-in: correct it with length_tie.'),
 ('toe','length_tie.*','One turn out: 1.2 deg toe-out at the front, 1.05 deg toe-in at the rear. Move it in small steps of 0.04.'),
 ('caster','length_upper_front.f* length_upper_rear.f*','Turn the two upper links against each other. One turn out of the front one alone: +0.7 deg.'),
 ('ride height','perch.*','One turn: 2.2 mm higher on that axle. The floor needs air: a low car makes less downforce, not more, and a floor or dive plane that touches the road breaks. The tail must stand higher than the nose: one turn up at the rear gives +85 N front and +47 N rear at 250 km/h, one turn down at the front +39 and +31 N. The rear sinks with speed, so a car with too little rake gets light in front above 280 km/h.'),
 ('downforce aero wing','wing_angle splitter_reach diffuser_angle canard_angle_lower.*','At 250 km/h: 1 deg of wing +50 N rear and -47 N front; one splitter hole +110 N front; the long splitter +580 N front. The diffuser is best near its standard angle. More wing presses the tail down and costs the floor some of its rake. Aim for 20 to 30 % of the downforce in front. wind_tunnel shows within seconds what a change does to drag, downforce and their balance, and which part does it.'),
 ('brake balance bias','balance_bar','One turn: 2 % more brake force at the front. If the front wheels lock first, move it to the rear.'),
 ('understeer push front slides','arb_front arb_blade.f* wing_angle splitter_reach pressure.f*','Softer front anti-roll blades (towards 0) or stiffer rear bar, more splitter or less wing, a little more negative front camber. The blades do most: 4 to 0 moves the front share of the load transfer from 47 to 41 %, a change of bar only 1 %. Bars act from about 0.7 g on and most at the limit; at less, look at tyres and wings.'),
 ('oversteer rear slides loose tail','arb_rear wing_angle diff_preload map_tc length_tie.r*','Stiffer front anti-roll blades (towards 8) or softer rear bar, more wing, more rear toe-in, more traction control.'),
 ('tyre grip pressure compound','tyre.* pressure.* blanket.*','Tyre versions decide most of the grip. Tyres work best at the temperature their version names; pressure changes the contact patch and the temperature.'),
 ('power engine boost','map_boost map_ignition map_limiter turbo.* intercooler.* plenum exhaust','More boost needs cooler air and fuel. Watch coolant and oil temperature in test_drive.'),
 ('weight mass','battery fuel seats rim.* subframe_* ballast_*','Lighter versions, and only the fuel you need: about 11 L per lap at Push.'),
 ('gearing top speed','crown_wheel gear.*','Taller gearing if the engine reaches the limiter on the long straight, shorter if it never does.'),
 ('damper bumps kerbs','bump_slow.* bump_fast.* rebound_slow.* rebound_fast.* spring.*','Clicks: 0 is one end, 24 the other. Slow clickers hold the body in bends, fast ones work over kerbs.'),
 ('head bolts gasket','head_bolts.*','All bolts of a head press on one gasket, and each one that is pulled lets its neighbours go a little. Go from the middle outwards in rounds, at 40, 70 and 100 % of the torque, and repeat the last round until the wrench clicks at once everywhere.'),
 ('rain wet','tyre.* spring.* wing_angle map_tc map_pedal25 perch.*','Wet tyres, softer springs, more ride height with the tail well up, and a gentle throttle.'),
 ('shell body bodywork panels wide arch tail','arch.* fin front_clam rear_clam door.* roof skirt.* canard_*.* mirror.* rim.*','The shell is made of parts with versions: arches (wide), fin, louvred front, long tail, roof scoop, foot-plate skirts, large dive planes, camera mirrors, aluminium panels. The broad rim carries wider tyres and needs the wide arch on the same corner.'),
 ('wear service maintenance worn old kilometres','oil_level coolant brake_fluid_* belt_tension plug_gap.*','`service_book` says what is due. Old oil and a full oil filter wear the whole engine faster, so they come first; then plugs, air filters and brake fluid. Measure with the hands (compression, oil_metal, wheel_play, tread, pad_depth ...); new parts come from `order`.'),
 ('drift lock steering angle','rack rack_stop diff tyre.r*','The drift rack with rack_stop at 0 gives more steering lock, a locked differential turns both rear wheels together.')]
# Things of the room that the hands use, with the names that a step takes.
THINGS=dict(control='the switch of the car lift, on its post. "take" it, then "lift" the car up or down, and "put" it back',mat='mat on the floor on the left of the car, for parts',mat2='mat on the floor on the right of the car, for parts',cart='tool cart in front of the car, tools and small parts lie on it',bench='work bench at the back wall',floor='the free floor',scrap='the free floor along the right wall, for big old parts',bag='bag at the belt for screws',tray='tray for screws on the trolley behind the left mat')
def sizes(t):
    """The words for the heads and sizes that a tool fits: hex 10 is a bit, 10 a socket or a spanner."""
    out={'gauge'} if t['gauge'] else {'socket','sockets','bit','bits','extension'} if t['extensions'] else {'spanner','key'}
    for h,x in t['fits']:out|={h,f'{x:g}',*({'hex','allen'} if h=='socket' else {'mm'}),*({f't{x:g}'} if h=='torx' else ()),*({f'ph{x:g}'} if h=='cross' else ())}
    return out
def words(x):return re.findall(r'[a-z0-9]+',x.lower())
GUIDE+='\nWrite `reply` and `say` in the language in which the owner writes. The names of parts, tools and settings that you pass to the tools stay English.'
def chinese(messages):
    """For an owner whose page is in Chinese: say so, with the words that the page uses."""
    if next((m.get('lang') for m in reversed(messages) if m['who']=='you'),None)!='zh':return ''
    try:terms=json.loads((Path(__file__).resolve().parent/'race/zh.json').read_text(encoding='utf-8'))['terms']
    except (OSError,ValueError,KeyError):terms={}
    return '\n\nThe page of the owner is in Chinese. Write `reply` and `say` in Simplified Chinese, in the everyday words of a car mechanic, and keep units and the German names of places. '+('These are the words of the page: '+', '.join(f'{k} {v}' for k,v in terms.items())+'.' if terms else '')
def few(l,n=40):return ', '.join(l[:n])+(f' and {len(l)-n} more' if len(l)>n else '')

class Garage:
    def __init__(self,key,url='http://127.0.0.1:8081'):
        self.key,self.url=key.strip(),url.rstrip('/')
        if self.url.endswith(('/garage','/arena')):self.url=self.url.rsplit('/',1)[0]
        self.book=self.last=self.wind=None;self.notes=None;self.seen=0
    def remember(self,file=None):
        """Keep the last sheet and drives in a private file, for a caller that starts this program anew for every tool."""
        self.notes=file or self.notes
        if file:
            try:d=json.loads(open(file,encoding='utf-8').read());self.wind=d.get('wind');self.seen=d.get('seen',0);self.last={tuple(k.split('|')):v for k,v in d['drives'].items()}
            except (OSError,ValueError,KeyError,AttributeError):pass
        elif self.notes:
            try:
                with open(os.open(self.notes,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w',encoding='utf-8') as f:json.dump(dict(wind=self.wind,seen=self.seen,drives={'|'.join(k):v for k,v in (self.last or {}).items()}),f)
            except OSError:pass
    # ---------- the wire ----------
    def call(self,path,data=None,timeout=60):
        r=Request(local_url(self.url+path),None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
        try:
            with urlopen(r,timeout=timeout) as f:return json.load(f)
        except HTTPError as e:
            with e:
                try:text=json.load(e)['error']['message']
                except (ValueError,KeyError,TypeError):text=str(e.reason)
            raise ValueError(text) from None
        except URLError as e:raise ValueError(f'The game does not answer at {self.url} ({e.reason}). Is it running?') from None
    def post(self,**d):return self.call('/garage',dict(d,owner=self.key),{'drive':260,'learn':250,'tunnel':140,'wait':75}.get(d.get('op'),60))
    def load(self):
        if self.book is None:
            b=self.call('/parts');self.book=b;self.parts={p['id']:p for p in b['parts']};self.screws={s['id']:s for s in b['fasteners']}
            self.knobs={a['id']:a for a in b['adjusters']};self.tools=b['handtools'];self.groups={g['id']:g['name'] for g in b['groups']}
            self.on_top={};[self.on_top.setdefault(n,[]).append(i) for i,p in self.parts.items() for n in p['needs']]
    def state(self):
        self.load();r=self.post(op='state');s=r['state'];self.now=s;self.report=r['inspect'];self.mine=r['mine'];return s
    # ---------- names ----------
    def pick(self,what,table,kind):
        """Ids from an id, a pattern, a group or a list of these. A near miss is answered with what exists."""
        out=[]
        for x in what if isinstance(what,list) else re.split(r'[,\s]+',str(what).strip()):
            x=str(x)
            if not x:continue
            if x in table:hit=[x]
            elif any(c in x for c in '*?['):hit=fnmatch.filter(table,x)
            elif table is self.parts and x in self.groups:hit=[i for i,p in table.items() if p['group']==x]
            else:hit=[]
            if not hit:
                like=[i for i,v in table.items() if any(w in words(i+' '+v['name']) or any(z.startswith(w[:5]) for z in words(i)) for w in words(x) if len(w)>1)]
                raise ValueError(f'No {kind} called {x!r}.'+(f' Similar: {few(like,15)}' if like else ' Use `find` to search.'))
            out+=[i for i in hit if i not in out]
        if not out:raise ValueError(f'Name a {kind}')
        return out
    # ---------- the book ----------
    def find(self,text='',group=''):
        """Search the parts list, the adjusters and the tools by words."""
        self.load()
        if group and group not in self.groups:raise ValueError('Groups: '+', '.join(f'{k} ({v})' for k,v in self.groups.items()))
        w=words(text);match=lambda i,v:all(any(z.startswith(x) or x in z for z in words(i+' '+v['name'])) for x in w)
        ps=[i for i,p in self.parts.items() if match(i,p) and (not group or p['group']==group)]
        known=[t for t in TIPS if w and all(any(z.startswith(x) or x.startswith(z) and len(z)>2 for z in words(t[0])) for x in w)];also={i for t in known for pattern in t[1].split() for i in fnmatch.filter(self.knobs,pattern)}
        ks=[i for i,a in self.knobs.items() if (match(i,a) or i in also) and (not group or self.parts[a['part']]['group']==group)]
        out=[f"{i}: {self.parts[i]['name']}, {len(self.parts[i]['fasteners'])} screws" for i in ps[:80]]+[f"adjuster {i}: {self.knobs[i]['name']}, on {self.knobs[i]['part']}" for i in ks[:60]]
        out+=[f"tool {t['id']}: {t['name']}"+('' if t['gauge'] else '. '+'; '.join(f"{h} {', '.join(f'{x:g}' for k,x in t['fits'] if k==h)}" for h in dict.fromkeys(h for h,_ in t['fits']))+(f". Scale {t['least']:g} to {t['most']:g} N m" if t['reads'] else f". Up to {t['most']:g} N m")+(f". Extensions {', '.join(map(str,t['extensions']))} mm" if t['extensions'] else '')) for t in self.tools if w and all(x in sizes(t) or any(z.startswith(x) or x in z and not x.isdigit() for z in words(t['id']+' '+t['name'])) for x in w)]
        out+=self.screws_like(w,group)+[f'{i}: {text}' for i,text in THINGS.items() if w and all(any(z.startswith(x) for z in words(i+' '+text)) for x in w)]
        if len(ps)>80 or len(ks)>60:out.append(f'{len(ps)} parts and {len(ks)} adjusters match. Search more narrowly to see all.')
        return '\n'.join(out+[f'Tip: {t[2]} (See {t[1]})' for t in known]) or 'Nothing found. Groups: '+', '.join(self.groups)
    def screws_like(self,w,group):
        """Screws by their name, id, head and size: those of a kind on one line."""
        rows={}
        for f,s in self.screws.items():
            size=fitting(s['head'],s['size']);bag=words(f"{f} {s['name']} {s['head']} {size} {s['size']:g} {s['thread']}")
            if w and (not group or self.parts[s['part']]['group']==group) and all(x in bag or not x.isdigit() and any(z.startswith(x) or z+'s'==x for z in bag) for x in w):rows.setdefault((s['name'].rstrip(' 0123456789'),s['head'],size,s['thread']),[]).append(f)
        return [f"screws {n}, {h} {x}, {t}: {few(l,12)}" for (n,h,x,t),l in list(rows.items())[:25]]
    def above(self,i):
        """What stands on a part by the drawing, in the order in which it comes off."""
        out=[]
        def go(n):
            for u in self.on_top.get(n,()):
                if u not in out:go(u);out.append(u)
        go(i);return out
    def fits(self,s):return [t['id'] for t in self.tools if [s['head'],s['size']] in t['fits'] and (t['least'] if t['reads'] else 0)<=s['torque']<=t['most']]
    def manual(self,id):
        """The page of the workshop manual about a part."""
        self.load();out=[]
        for i in self.pick(id,self.parts,'part')[:6]:
            p=self.parts[i];l=[f"{i}: {p['name']} ({self.groups[p['group']]}), {p['mass']:.2f} kg"]
            if p['needs']:l.append('  Sits on: '+few(p['needs']))
            if up:=self.above(i):l.append('  Stands on it, in the order in which it comes off: '+few(up,60))
            l.append('  Versions: '+'; '.join(f"{v['id']} ({v['name']}{', '+v['note'] if v.get('note') else ''})" for v in p['variants']))
            rows={}
            for f in p['fasteners']:s=self.screws[f];rows.setdefault((s['name'].rstrip(' 0123456789'),s['thread'],s['head'],s['size'],s['torque'],round(s['turns'],1),s['onto'],tuple(self.fits(s))),[]).append(f)
            for (name,thread,head,size,torque,turns,onto,tools),ids in rows.items():l.append(f"  {name}: {', '.join(ids)}. {thread}, {head} {fitting(head,size)}, {torque:g} N m, {turns:g} turns to seat, into {onto}. Tools: {', '.join(tools) or 'none reaches this torque'}")
            others=sorted({s['part'] for s in self.screws.values() if s['onto']==i and s['part']!=i})
            if others:l.append('  Screwed to it: '+few(others,30))
            for a in self.knobs.values():
                if a['part']==i:l.append(f"  Adjuster {a['id']}: {a['name']}, {a['min']:g} to {a['max']:g} {a['unit']} in steps of {a['step']:g}, delivered at {a['default']:g}"+(f", lock {a['lock']}" if a.get('lock') else ''))
            out.append('\n'.join(l))
        return '\n'.join(out)
    # ---------- the hands ----------
    def look(self):
        """A look around the workshop."""
        self.load();a=self.post(op='around')['around'];r=self.post(op='inspect')['inspect'];out=[f"The car is {'on the ground' if a['lift']<.01 else format(a['lift'],'.2f')+' m up on the lift'}."+(' My hands are at work.' if a['working'] else '')]
        if a['holds']:out.append('In my hands: '+', '.join(f'{v} ({k})' for k,v in a['holds'].items())+'.')
        by={}
        for x in a['lying']:by.setdefault(x['place'],[]).append(x['id'])
        out+=[f"Off the car, {'on the '+k if k!='in the hands' else k}: {few(v,30)}." for k,v in by.items()]
        if a.get('coming'):out.append('On its way from the store: '+', '.join(f"{x['part']} in {x['minutes']} min" for x in a['coming'])+'.')
        if a['boxes']:out.append('Boxes from the store: '+', '.join(f"{b['part']} ({b['variant']}{'' if b['new'] else ', the old one'})" for b in a['boxes'])+'.')
        if a['screws']:out.append(f"{len(a['screws'])} screws lie in the tray and the bag: {few(a['screws'],30)}.")
        if not r['ready']:out.append('The car cannot move'+(': '+r['problems'][0]['text'] if r['problems'] else '')+'.')
        return '\n'.join(out+['How the parts and screws are shows only from close by: use `hands` with look, shake, measure and turn.'])
    def felt(self,r):
        out=[]
        for x in r['did']:
            s=x.get('step') or {};name=' '.join(str(v) if k in('do',) else f'{k} {v}' for k,v in s.items());text=x.get('said')
            if text or not x['ok']:out.append(f"{'' if x['ok'] else 'STOPPED at '}{name}: {text or 'it does not work'}")
        n=sum(x['ok'] for x in r['did']);out.append(f"{n} step{'s' if n!=1 else ''} done"+(f" in {sum(x.get('seconds',0) for x in r['did']):.0f} s of work" if n else '')+(f". Still at work, {r['left']} left: call `go_on`" if r['working'] else '')+'. '
            +('In my hands: '+', '.join(f'{v} ({k})' for k,v in r['holds'].items()) if r['holds'] else 'My hands are free')+f". Lift at {r['lift']:g} m.");return '\n'.join(out)
    def hands(self,steps):
        """Do steps with the hands, one after the other."""
        if isinstance(steps,str):
            try:steps=json.loads(steps)
            except ValueError:raise ValueError('steps is a list of objects') from None
        return self.felt(self.post(op='hands',steps=steps))
    def job(self,what):
        """A whole job that your hands know."""
        l=self.post(op='talk')['jobs'];w=words(what);hit=[j for j in l if j['id']==what] or [j for j in l if all(x in words(j['name']) for x in w)]
        if what in ('look','finish'):self.post(op='job',do=what)
        elif len(hit)==1:self.post(op='job',id=hit[0]['id'])
        else:raise ValueError('The hands know these jobs: '+', '.join(f"{j['id']} ({j['name']}, about {j['minutes']} min)" for j in hit or l)+'; look (walk round the car and look), finish (put back what is off)')
        return self.felt(self.post(op='hands',go_on=True))
    def go_on(self):
        """Wait for the rest of the steps."""
        return self.felt(self.post(op='hands',go_on=True))
    def order(self,id,version=None):
        """New parts from the store."""
        self.load();ids=self.pick(id,self.parts,'part')
        for i in ids:
            if version and version not in [v['id'] for v in self.parts[i]['variants']]:raise ValueError(f"{i} comes as {', '.join(v['id'] for v in self.parts[i]['variants'])}")
        r=self.post(op='order',id=ids,variant=version);return f"Ordered: {few(ids)}. The van brings it in about {r['minutes']} min of the clock of the garage; `hands` with {{\"do\":\"wait\",\"for\":\"delivery\"}} lets that time pass. Then it is in a box on the mat: take it with \"new\": true, and fit it where the old one was."
    def tips(self,topic=''):
        """Which parts and adjusters change what."""
        w=words(topic);l=[t for t in TIPS if not w or any(any(z.startswith(x[:5]) for z in words(t[0])) for x in w)] or TIPS
        return '\n'.join(f'{t[0]}: {t[2]} [{t[1]}]' for t in l)
    def service_book(self):
        """Kilometres, what was done when and by whom, and what is due."""
        log=self.state()['log'];out=[f"The car has run {log['km']:.0f} km in {log['hours']:.1f} hours."+(f" Its parts age {log['pace']:g} times as fast as real ones; the kilometres below allow for that." if log['pace']!=1 else '')]
        out.append('Due by the manual, most urgent first:\n'+'\n'.join(f"  {d['name']}"+(f" ({d['count']} of them)" if d['count']>1 else '')+f": {d['ran']:.0f} of {d['every']:g} km, {d['part']}" for d in log['due'][:25]) if log['due'] else 'Nothing is due by the manual.')
        out.append('Fluids: '+', '.join(f"{f['name'].lower()} {f['ran']:.0f} of {f['every']:g} km" for i,f in log['fluids'].items())+'.')
        def line(e):
            what=[f"{t} {few(e[k],12)}" for k,t in (('new','new'),('refitted','refitted'),('fluids','new fluid'),('set','set'),('repaired','repaired')) if e.get(k)]
            if e.get('screws'):what.append(f"{e['screws']} screws tightened")
            if e.get('measured'):what.append('measured '+few([f'{k} {v:g}' for k,v in e['measured'].items()],8))
            return f"  {e['km']:.0f} km, {e['date']}, {dict(you='the owner',crew='the crew',agent='an agent').get(e['who'],e['who'])}: "+('; '.join(what) or f"{e.get('jobs',0)} jobs")
        out.append('Work done, latest first:\n'+'\n'.join(map(line,reversed(log['book'][-15:]))) if log['book'] else 'No work is in the book yet.');return '\n'.join(out)
    def test_drive(self,mode='Balanced',weather='Dry',laps=1,real=False):
        """A timed lap with a copy of the car, or with the car itself."""
        r=self.post(op='drive',mode=mode,weather=weather,laps=int(laps),counts=bool(real))['drive'];four=lambda l:' / '.join(f'{x:g}' for x in l);key=(mode,weather);old=(self.last or {}).get(key);t=lambda x:f'{int(x//60)}:{x%60:05.2f}'
        out=[('Laps: '+', '.join(map(t,r['laps']))+(f" ({min(r['laps'])-min(old['laps']):+.2f} s against the last {mode} drive)" if old and old['laps'] else '')) if r['finished'] else r['summary']]
        out+=[f"  {x['part']}: {x['seconds']:.1f} s"+(f" ({x['seconds']-old['splits'][k]['seconds']:+.1f})" if old and k<len(old['splits']) else '') for k,x in enumerate(r['splits'])]
        out+=self.figures(r)
        if r.get('service_due'):out.append('Due by the manual after this drive: '+few(r['service_due']))
        if r['finished']:self.last={**(self.last or {}),key:r}
        return '\n'.join(out)+('\nThis was the car itself: its wear and damage stay on it.' if r.get('counted') else '\nSomebody worked on the car during the drive, so the drive does not count.' if real else '\nThe car in the garage is unchanged by the test.')+' The same car gives the same lap, but a change of less than about half a second can be chance: the driver then brakes elsewhere.'
    @staticmethod
    def figures(r):
        """What a drive says about the car, for the test driver's and the owner's."""
        four=lambda l:' / '.join(f'{x:g}' for x in l)
        own=r.get('by')=='owner'         # the bands are those of the built-in driver, who goes to the limit
        def feel(x):return 'not enough bends to say' if x is None else f"{'the front' if x>0 else 'the rear'} slides {abs(x):.1f} deg more ({'understeer, see `tips` for it' if x>2.2 else 'nervous: oversteer, see `tips` for it' if x<.4 and not own else 'as it should be' if not own else 'as measured'})"
        out=[f"Tyres {r['tyres']}. Top speed {r['top_speed_kmh']:.0f} km/h, full throttle {r['full_throttle']:.0%} of the time.",f"Slow bends: {feel(r['balance_slow'])}. Fast bends: {feel(r['balance_fast'])}."+(' These depend on the pace: the standard car shows about 1.4 in slow and 1.1 in fast bends with the test driver, 0.9 and 0.7 with a person who drives calmly.' if own else ''),
            f"Wheels locked {r['wheels_locked_s']} s, wheelspin {r['wheelspin_s']} s, on the bump stops {r['bump_stops_s']} s.",f"Hottest tyres {four(r['tyre_temp_max'])} C, hottest discs {four(r['disc_temp_max'])} C, coolant {r['coolant_max']} C, oil {r['oil_max']} C.",
            f"Tyre wear {' / '.join(f'{100*x:.1f}' for x in r['tyre_wear'])} %, fuel used {r['fuel_used_l']} L in {r['distance_km']} km."]
        if r.get('heard'):out.append('Heard: '+'. '.join(x[0].upper()+x[1:] for x in r['heard'])+'.')
        if 'largest_slide' in r:out.append(f"Largest slide {r['largest_slide']:.0f} deg"+(f" at {r['slide_at']}" if r['largest_slide']>=8 else '')+f", {r['slides']} over 8 deg, {r['spins']} spin{'s' if r['spins']!=1 else ''}.")
        if r['events']:out.append('Incidents: '+'; '.join(r['events'])+('' if r.get('by')=='owner' or not any('Off track' in e for e in r['events']) else '. Every test drive has the same driver, who misjudges the same places by a few per cent. One trip off the road can be the driver, not the car'))
        if r['damaged']:out.append('Damaged on the '+('' if r.get('by')=='owner' else 'test ')+'car: '+few(r['damaged'])+('. '+('The floor scraped the road at ' if all(x.get('road') for x in r['touched']) else 'It touched something at ')+', '.join(f"{x['place']} ({x['kmh']} km/h)" for x in r['touched']) if r.get('touched') else ''))
        return out
    # ---------- the owner ----------
    def drive_text(self,r,place=''):
        t=lambda x:f'{int(x//60)}:{x%60:05.2f}';ago=max(0.,time.time()-r['when'])/60
        out=[f"The owner's last drive, {ago:.0f} min ago: {r['kind']}, {r['weather'].lower()}, {r['distance_km']} km, {r['by_hand']:.0%} of it with the owner at the wheel"+(f", {few(r['systems_on'])} switched on" if r['systems_on'] else ', traction control and ABS switched off')+'.','Laps: '+', '.join(map(t,r['laps'])) if r['laps'] else 'No whole lap.']
        if r['splits']:out.append('Best lap in parts: '+', '.join(f"{x['part']} {x['seconds']:.1f} s" for x in r['splits']))
        out+=self.figures(r);rows=r.get('places',[]);want=words(place)
        if want:
            rows=[p for p in rows if any(w[:4] in words(p['place'])[0] or words(p['place'])[0].startswith(w[:4]) for w in want)]
            if not rows:return f"No place called {place!r} in this drive. Places: "+few([p['place'] for p in r.get('places',[])],60)
        out.append('Place by place (pace: speed as a share of what the test driver plans there with this car; below 90 % the owner holds back, or does not trust the car):')
        for p in rows:
            out.append(f"  {p['place']}: {p['slowest_kmh']} to {p['fastest_kmh']} km/h, pace {p['pace']:.0%}"+(f", {'front' if p['balance']>0 else 'rear'} slides {abs(p['balance']):.1f} deg more" if p['balance'] is not None else '')+(f", largest slide {p['largest_slide']:.0f} deg" if p['largest_slide']>=6 else '')
                +''.join(f", {word} {p[k]} s" for k,word in (('wheels_locked_s','wheels locked'),('coasting_s','coasting'),('off_the_road_s','off the road')) if p[k]>=.3))
        return '\n'.join(out)
    def explain(self,about='',depth='how',experiment='',choice=''):
        """Checked facts for an answer to the owner, with the numbers of this car, and experiments in the engine."""
        deep=['short','how','physics']
        if experiment:
            known={t['id']:t for t in self.post(op='learn',what='words')['trials']}
            if experiment not in known:return 'Experiments: '+'; '.join(f"{k}: {t['ask']} (choice: {', '.join(t['choices'])} {t['unit']})" for k,t in known.items())
            r=self.post(op='learn',what='try',trial=experiment,choice=choice or None)['result']
            return f"Measured just now with the car as delivered, {r['cases_named'][0]} against {r['cases_named'][1]}. {r['says']}\nWhy: {r['why']}\nOn the road: {r['road']}"
        if depth not in deep:return 'depth is one of '+', '.join(deep)
        d=self.post(op='learn',what='why',text=about);out=[]
        for f in d['facts']:
            keys=[*deep[:deep.index(depth)+1],*(('wears','worn','loose','missing','check','own','race') if depth!='short' else ()),*(['game'] if f.get('game') else [])]
            out.append(f"{f['topic']} ({f['id']})\n"+'\n'.join(f"{k}: {f[k]}" for k in keys)+(f"\nexperiments: {', '.join(f['trials'])}" if f['trials'] else '')+(f"\nsources: {'; '.join(s['name'] for s in f['sources'])}" if depth=='physics' else ''))
        return '\n\n'.join(out) or 'Nothing is written about that. Say so to the owner, and tell only what you measured yourself: do not make up a reason or a number.'
    def last_drive(self,place=''):
        """The figures of the owner's own last drive."""
        r=self.post(op='lastdrive')['drive'];return self.drive_text(r,place) if r else 'The owner has not driven this car yet. `test_drive` sends the test driver.'
    def look_back(self,moment=0,what_if=''):
        """The moments of the owner's last drive as data, and one of them run again by the engine with one thing changed."""
        d=self.post(op='learn',what='drive');r=d['review']
        if not r:return 'There is no drive to look at yet.'
        l=r['moments'];show=lambda x:json.dumps(x,ensure_ascii=False)
        if not moment:
            return show(dict(km=r['km'],minutes=r['minutes'],weather=d['weather'],moments=[dict(number=i+1,title=m['title'],what=m['what'],causes=[c['name'] for c in m['causes']],sure=m.get('sure')) for i,m in enumerate(l)],
                habits=[h['title']+': '+h['what'] for h in r['habits']],good=[g['title']+': '+g['what'] for g in r['good']],over_several_drives=[*d['trend']['repeats'],*d['trend']['changes']]))
        if type(moment) is not int or not 1<=moment<=len(l):raise ValueError(f'moment is 1 to {len(l)}, or 0 for the list' if l else 'Nothing went wrong in this drive, so there is no moment to look at')
        m=l[moment-1]
        if what_if:
            a=self.post(op='learn',what='again',moment=moment-1,change=what_if)['again'];return show(dict(change=a['name'],how=a['about'],result=a['says'],meaning=a['means'],limits=d['asked']['limits']))
        q=m.get('look');row=lambda i:dict(seconds=q['t'][i],kmh=q['v'][i],tyres_hold_kmh=q['limit'][i],accelerator=q['gas'][i],brake=q['brake'][i],steering_deg_right=q['wheel'][i],grip_used_fl_fr_rl_rr=['slides' if g>100 else g for g in q['grip'][i]])
        return show(dict(title=m['title'],what=m['what'],chain=[dict(step=c['title'],facts=[f"{x['text']} ({x['by']})" for x in c['links']]) for c in m.get('chain',())],sure=m.get('sure'),causes=[{k:c[k] for k in ('name','what','why','road')} for c in m['causes']],
            car=[{k:c[k] for k in ('title','what','check','part')} for c in m.get('car',())] or m.get('no_car'),measured=m.get('gauges'),what_if=m['can'],over_time=[row(i) for i in range(0,len(q['t']),5)] if q else []))
    def heard(self,l):
        self.seen=max([self.seen]+[m['id'] for m in l]);return '\n'.join({'you':'Owner','agent':'You','garage':'Garage'}[m['who']]+f" (message {m['id']}): {m['text']}" for m in l)+chinese(l)
    def messages(self):
        """The conversation with the owner so far, and the owner's last drive."""
        l=self.post(op='talk')['messages'][-20:];return (self.heard(l) if l else 'The owner has not written anything.')+'\n\n'+self.last_drive()
    def wait_for_message(self):
        """Wait up to 50 s for the next word of the owner."""
        l=self.post(op='wait',after=self.seen)['messages'];return self.heard(l)+'\n\n'+self.last_drive() if l else 'No new message yet. Call `wait_for_message` again to go on waiting.'
    def reply(self,text):
        """Answer the owner."""
        self.post(op='write',text=text);return 'The owner has your answer.'
    def wind_tunnel(self,speed=250,yaw=0,height=None,sweep=None):
        """The forces of the air on a copy of the car, against the last run."""
        r=self.post(op='tunnel',speed=speed,yaw=yaw,height=height,sweep=sweep)['tunnel'];old=self.wind;self.wind={k:v for k,v in r.items() if k!='sweeps'};same=old and all(old[k]==r[k] for k in ('speed_kmh','yaw_deg','height_mm'))
        was=lambda k,d=0,m=1:f" ({(r[k]-old[k])*m:+,.{d}f})" if same and r[k] is not None and old[k] is not None and abs(r[k]-old[k])*m>=.5*10**-d else ''
        where=f"{r['speed_kmh']:.0f} km/h"+(f", yaw {r['yaw_deg']:g} deg (wind from the {'left' if r['yaw_deg']>0 else 'right'})" if r['yaw_deg'] else '')+(f", on blocks at {r['height_mm']:g} mm" if r['height_mm'] is not None else ', on its springs')
        share='no downforce' if r['balance'] is None else f"{r['balance']:.1%}{was('balance',1,100)} of it in front"
        out=[f"At {where}{'. In brackets: change against your last run' if same else '. Your last run had other conditions, so there is no comparison' if old else ''}.",
            f"Drag {r['drag']:,.0f} N{was('drag')}. Downforce {r['downforce']:,.0f} N{was('downforce')}: front {r['front']:,.0f} N{was('front')}, rear {r['rear']:,.0f} N{was('rear')}, {share}.",
            f"Cd*A {r['cda']:.3f} m2{was('cda',3)}, Cl*A {r['cla']:.3f} m2{was('cla',3)}, downforce / drag {'-' if r['ratio'] is None else format(r['ratio'],'.2f')}{was('ratio',2)}."]
        if r['yaw_deg']:out.append(f"Side force {r['side']:+,.0f} N{was('side')} (plus is to the left), yaw moment {r['yaw_moment']:+,.0f} N m{was('yaw_moment')} (plus turns the nose to the left).")
        a,b=r['ride'],r['standing'];out.append(f"Ride height front {a[0]:g} mm, rear {a[1]:g} mm"+('' if r['blocks'] else f" (without wind {b[0]:g} and {b[1]:g})")+('. The floor touches the belt: raise the car or stiffen the springs' if r['touches'] else '')+('. It rests on the bump stops' if r.get('bump_stops') else '')+'.')
        if r['lost']:out.append('Came off in the wind: '+'; '.join(x['name']+(f" at {x['kmh']} km/h" if x['kmh'] else ' at once')+f" ({', '.join(x['parts'])})" for x in r['lost'])+'. The numbers are without it.')
        before={p['name']:p for p in old['parts']} if same else {};d=lambda p,k:f" ({p[k]-before[p['name']][k]:+,.0f})" if p['name'] in before and abs(p[k]-before[p['name']][k])>=.5 else ''
        out.append('Each part, N: downforce front | rear | drag (below zero: lift)');out+=[f"  {p['name']}: {p['front']:,.0f}{d(p,'front')} | {p['rear']:,.0f}{d(p,'rear')} | {p['drag']:,.0f}{d(p,'drag')}" for p in r['parts']]
        gone=[n for n in before if n not in {p['name'] for p in r['parts']}]
        if gone:out.append('No longer there: '+', '.join(gone))
        for name,l in r['sweeps'].items():
            out.append({'speed':'Over speed (km/h)','yaw':'Over yaw (deg)','height':'Over ride height in front, on blocks (mm)'}[name]+': front | rear | drag'+(' | side force' if name=='yaw' else ' | share in front'))
            out+=[f"  {x['at']:g}: {x['front']:,.0f} | {x['rear']:,.0f} | {x['drag']:,.0f} | "+(f"{x['side']:+,.0f}" if name=='yaw' else '-' if x['balance'] is None else f"{x['balance']:.1%}")+(f" (came off: {', '.join(x['lost'])})" if x.get('lost') else '')+(' (floor touches)' if x['touches'] else '') for x in l]
        return '\n'.join(out)+'\nThe same physics as on the track, over a flat belt: on the road the drag is the same, the downforce differs by a few percent, and slopes move its share in front by several points. The car in the garage is unchanged by the test. More downforce helps in bends and costs top speed: check with test_drive.'
    def builds(self,name=None,save=None):
        """The work lists of the workshop and the owner's builds. Nothing is done by reading one."""
        self.state()
        if save:return 'Saved. Builds: '+', '.join(self.post(op='keep',name=save)['mine'])
        if name:
            p=self.post(op='plan',**({'own':name} if name in self.mine else {'id':name}))['plan'];out=[f"{'/'.join(x['ids'])}: {x['new']} ({x['variant']}) in place of {x['old']}"+(f". {x['why']}" if x['why'] else '') for x in p['parts']]
            return '\n'.join(out+[f"adjuster {'/'.join(x['ids'])}: {x['old']:g} to {x['new']:g} {x['unit']}"+(f". {x['why']}" if x['why'] else '') for x in p['adjusters']]) or 'This car is built that way already.'
        return f"Saved by the owner: {few(self.mine) or 'none'}.\nWork lists of the workshop:\n"+'\n'.join(f"- {b['id']}: {b['name']}. {b['note']}" for b in self.book['builds'])
    def say(self,text):
        """A short message to the owner, shown in the garage."""
        self.post(op='say',text=text);return 'Shown to the owner.'

S=dict(type='string');N=dict(type='number');B=dict(type='boolean');ID=dict(type=['string','array'],items=dict(type='string'))
def spec(name,about,required=(),/,**props):return dict(name=name,description=about,inputSchema=dict(type='object',properties=props,required=list(required)))
HANDS='''Work with your two hands. `steps` is a list of up to 80 steps, done in order in real movements; it stops at the first one that does not work and says why. Parts, screws and tools have the ids of the manual. Steps:
{"do":"look","at":ID} go there and look closely at a part or a screw. With "new":true at the new one from the store
{"do":"go","to":ID or "lift", "cart", "mat", "mat2", "bench", "floor"} walk there. With "crouch":0 to 1 you go down in the knees
{"do":"take","what":ID} take a tool, a part, a screw from bag or tray, or "control" (the switch of the lift). A tool gets its socket or bit with "size", as the manual names it: "21" or "13" is a socket over a hex head, "hex 5", "T30" and "PH2" are bits. And you may give "extension" in mm; it is chosen for you when the handle needs room. "new":true takes the part from its box. A large part is taken with both hands
{"do":"set","torque":N} set the torque wrench in your hand, also while it is on a screw
{"do":"on","screw":ID} put the tool on this screw, or start the screw that you hold in its hole, always with the fingers. "fingers":true takes a screw that is in already with the fingers instead of the tool
{"do":"turn","turns":N} turn on, or off with a minus; or "until":"click" with a torque wrench, "until":"snug" with a light hand until it sits, "until":"out"
{"do":"off"} take the tool off the screw
{"do":"pull","part":ID} pull the part that you hold off the car
{"do":"fit","part":ID} put the part that you hold in its place
{"do":"put","what":ID,"where":"mat"|"mat2"|"floor"|"scrap"|"cart"|"bench"|"bag"|"tray"|"tool"} put it down; tools and "control" go back to their place. A screw in one hand and the tool that fits it in the other: "tool" sets the screw into it, for holes that no fingers reach; then "on" starts it with the tool
{"do":"drop","hand":"left"|"right"} let go; without "hand" with both
{"do":"lift","height":0 to 1.75} with "control" in your hand
{"do":"shake","part":ID} take hold of a part, shake it, feel for play and let go; a part that you hold already stays in the hand
{"do":"measure","part":ID} with a gauge in your hand (caliper, lamp, tyre_gauge ...), or "gauge":ID of the manual
{"do":"adjust","id":ADJUSTER,"value":X} move an adjuster whose lock is loose
{"do":"wait","seconds":N}  or until the van brings what was ordered: {"do":"wait","for":"delivery"}'''
def fitting(head,size):return {'hex':f'{size:g} mm','nut':f'{size:g} mm','torx':f'T{size:g}','cross':f'PH{size:g}'}.get(head,f'hex {size:g} mm')
STEP=dict(type='object',properties=dict(do=dict(S,enum='go look take socket set on turn pull fit put drop off lift shake measure adjust wait'.split()),what=S,at=S,to=S,screw=S,part=S,id=S,gauge=S,where=S,until=dict(S,enum=['click','snug','out']),hand=dict(S,enum=['left','right']),size=dict(type=['string','number']),extension=N,torque=N,turns=N,height=N,value=N,seconds=N,new=B,fingers=B),required=['do'])
TOOLS=[
 spec('look','A look around the workshop: where the car is, what lies on mats, cart and in boxes, what you hold. It does not tell how the parts are; go close with `hands` for that.'),
 spec('find','Search the parts list, adjusters and tools by words, for example "front damper", "camber" or "torque wrench". Groups: chassis, aero, body, cabin, fuel, electrics, wheels, brakes, front, rear, steering, engine, air, cooling, gearbox.',text=S,group=S),
 spec('manual','The page of the workshop manual about a part: what it sits on, what stands on it, its versions, its screws with head, size, torque and fitting tools, and its adjusters. This is how the car is meant to be, not how it is.',['id'],id=dict(ID,description='A part id, a pattern such as "damper.*", or a list')),
 spec('hands',HANDS,['steps'],steps=dict(type='array',items=STEP)),
 spec('job','Let your hands do a whole job that they know: the parts off, new ones from the store, everything back on to its torque. The owner sees every step. It can fail like single steps; read what it says, and use `go_on` until it is over. An unknown name lists the jobs.',['what'],what=dict(S,description='For example pads.fl, or words such as "brake pads front left"; look; finish')),
 spec('go_on','Wait for the rest of the steps, when `hands` came back before they were done.'),
 spec('order','Order new parts from the store. The van brings them later in boxes to the mat, and they have to be fitted by hand.',['id'],id=ID,version=dict(S,description='Which version; `manual` lists them. Without it the same as on the car')),
 spec('service_book','Kilometres and running hours of the car, what the manual wants renewed and when, the age of the fluids, and the work done so far with date and by whom.'),
 spec('test_drive','A driver takes a copy of the car round the Nordschleife (about 20 km) and reports lap and split times, balance, temperatures, wear and what broke or fell off. Takes 10 to 60 seconds.',mode=dict(type='string',enum=['Balanced','Push','Save fuel','Protect tyres','Drift','Slow down']),weather=dict(type='string',enum=['Dry','Rain']),laps=dict(type='integer',enum=[1,2]),real=dict(B,description='Drive the car itself: its wear, damage and kilometres stay. Default false: a copy, and the car stays as it is')),
 spec('wind_tunnel','Put a copy of the car on the balance of the wind tunnel, over a moving belt: drag, downforce front and rear and their balance, the share of every part, and the change against your last run. Badly fastened panels fly off as on the road. A few seconds.',speed=dict(N,description='km/h, 30 to 350, usually 250'),yaw=dict(N,description='degrees, -20 to 20, plus for wind from the left'),height=dict(N,description='mm at the front, 15 to 120, to hold the car on blocks; leave it out to let it sink on its springs as on the road'),sweep=dict(type='string',enum=['speed','yaw','height','all'],description='also measure over a range')),
 spec('tips','What to change for a purpose, with measured effects: camber, toe, ride height, downforce, brake balance, understeer, oversteer, grip, power, weight, gearing, dampers, rain, drift. Read it before tuning.',topic=S),
 spec('builds',"The work lists of the workshop and the owner's saved builds: which parts and settings make a car for a purpose. With `name` you get the list for this car, to work through by hand; `save` keeps this car's versions and settings under a name.",name=S,save=S),
 spec('messages',"What the owner has written to you, your answers, and the figures of the owner's own last drive."),
 spec('wait_for_message',"Wait for the owner's next message, up to 50 seconds per call, and get it together with the owner's last drive. Call it again when nothing came. Use it to stay available as the mechanic."),
 spec('reply',"Answer the owner in the garage chat: a question when the wish is not clear, or in plain words what you changed, why, and what the owner will feel at the wheel.",['text'],text=S),
 spec('last_drive',"The figures of the owner's own last drive: laps, balance, locked wheels, slides, temperatures, what touched, and every place of the track with speeds and how much of the car was used. Give a place to see only that.",place=dict(S,description='for example "Fuchsröhre"')),
 spec('look_back',"What happened in the owner's last drive and why, as the owner's own page shows it: every moment that went wrong with what could be seen, what the owner did, what the tyres could give and what followed, how sure that is, and the car's part. Without a moment it lists them. With what_if the engine runs that moment again with one thing changed. Use it to talk about the drive: say what was recorded, what is an estimate, and where the recording leaves it open.",moment=dict(type='integer',description='number from the list'),what_if=dict(type='string',enum=['hands','slower','earlier','tyres','dry'])),
 spec('explain','Checked facts for "why" and "what is this" questions of the owner: how a part works, what wears it, what happens when it is worn, loose or missing, how it is checked, and what that means on a road car, with the numbers of this car. Or run an experiment in the engine and get the measured result ("list" names them). Answer from this and invent nothing.',about=dict(type='string',description='A part id or the words of the question'),depth=dict(type='string',enum=['short','how','physics'],description='How deep the owner wants it'),experiment=S,choice=S),
 spec('say','Tell the owner, who is watching the car in the garage, in one sentence what you are doing.',['text'],text=S)]
NAMES={t['name']:t for t in TOOLS}
def use(garage,name,args):
    """Run a tool. Returns (text, failed)."""
    if name not in NAMES:return f"No tool called {name}. Tools: {', '.join(NAMES)}",True
    known=NAMES[name]['inputSchema'];args={k:v for k,v in (args or {}).items() if v is not None};odd=set(args)-set(known['properties']);gone=set(known['required'])-set(args)
    if odd or gone:return f"{name} takes {', '.join(known['properties']) or 'no arguments'}"+(f"; missing {', '.join(gone)}" if gone else ''),True
    try:return getattr(garage,name)(**args),False
    except (ValueError,TypeError,KeyError) as e:return str(e),True
    except (OSError,TimeoutError) as e:return f'The game did not answer ({e}). Look at the car before you go on.',True

def serve(garage,source=None,sink=None):
    """Model Context Protocol over standard input and output: one JSON-RPC message per line."""
    source=source or sys.stdin;sink=sink or sys.stdout
    def send(**m):sink.write(json.dumps(dict(jsonrpc='2.0',**m),ensure_ascii=False)+'\n');sink.flush()
    for line in source:
        if not line.strip():continue
        try:m=json.loads(line)
        except ValueError:send(id=None,error=dict(code=-32700,message='Not JSON'));continue
        if not isinstance(m,dict) or 'method' not in m:continue
        i,kind,p=m.get('id'),m['method'],m.get('params') or {}
        if i is None:continue                    # notifications need no answer
        if kind=='initialize':send(id=i,result=dict(protocolVersion=p.get('protocolVersion','2025-06-18'),capabilities=dict(tools={}),serverInfo=dict(name='slipstream-garage',version='1'),instructions=GUIDE))
        elif kind=='ping':send(id=i,result={})
        elif kind=='tools/list':send(id=i,result=dict(tools=TOOLS))
        elif kind=='tools/call':
            text,bad=use(garage,p.get('name'),p.get('arguments'));send(id=i,result=dict(content=[dict(type='text',text=text)],isError=bad))
        else:send(id=i,error=dict(code=-32601,message='Unknown method'))

class NoTools(Exception):pass
def ask(garage,address,model,task,key=None,steps=120,chat=None,must=False):
    """Let a model behind an OpenAI-compatible server work until it has nothing more to do. Returns its last words. `chat` keeps the conversation; with `must` a model that cannot call tools raises NoTools."""
    tools=[dict(type='function',function=dict(name=t['name'],description=t['description'],parameters=t['inputSchema'])) for t in TOOLS if chat is None or t['name'] not in ('wait_for_message','messages','reply')]
    chat=[] if chat is None else chat
    if not chat:chat.append(dict(role='system',content=GUIDE))
    chat.append(dict(role='user',content=task))
    for _ in range(steps):
        r=Request(local_url(address.rstrip('/')+'/chat/completions'),json.dumps(dict(model=model,messages=chat,tools=tools,stream=False)).encode(),{'Content-Type':'application/json',**({'Authorization':'Bearer '+key} if key else {})})
        try:
            with urlopen(r,timeout=600) as f:m=json.load(f)['choices'][0]['message']
        except HTTPError as e:
            text=f'The model server answered HTTP {e.code}: {e.read()[:300].decode(errors="replace")}'
            if must and e.code in (400,404,422,501):raise NoTools(text) from None
            raise SystemExit(text)
        chat.append({k:v for k,v in m.items() if v is not None});calls=m.get('tool_calls') or []
        if m.get('content'):print(m['content'],flush=True)
        if not calls:
            if must:raise NoTools('It answered without using a tool')
            return m.get('content') or ''
        must=False
        for c in calls:
            f=c['function']
            try:args=json.loads(f.get('arguments') or '{}');text,_=use(garage,f['name'],args) if isinstance(args,dict) else ('Arguments must be a JSON object',True)
            except ValueError:text='The arguments were not valid JSON'
            print(f"> {f['name']} {f.get('arguments','')}\n{text[:400]}",flush=True);chat.append(dict(role='tool',tool_call_id=c.get('id'),content=text))
    print(f'Stopped after {steps} rounds.');return ''

def talk(garage,address,model,key=None,rounds=None):
    """Stay in the garage as its mechanic: wait for the owner, let the model work, and pass its last words on as the answer."""
    try:ask(garage,address,model,'Before the owner comes: call the tool `look` once and tell me in one sentence how the car is.',key,6,[],True)
    except NoTools as e:
        garage.reply(f'I am connected, but the model {model} does not make tool calls, so I cannot work on the car. Use a model with tool calls, or connect another agent.');raise SystemExit(f'This model cannot work on the car, because it does not make tool calls. {e}') from None
    chat=[];garage.seen=max([m['id'] for m in garage.post(op='talk')['messages'] if m['who']=='agent'],default=0);print('Waiting for the owner. Stop with Ctrl-C.',flush=True)
    while rounds is None or rounds>0:
        text=garage.wait_for_message()
        if text.startswith('No new message'):continue
        if len(chat)>60:                                          # start afresh, with the last messages for memory
            chat=[];text=garage.messages()
        said=ask(garage,address,model,text+'\n\nAnswer the owner. Your last words, without a tool call, are sent as the reply.',key,chat=chat).strip()
        garage.reply(said[:2400] or 'I stopped before I was finished. Look at the car, and tell me how to go on.')
        if rounds is not None:rounds-=1

def main(args):
    if args[:1]==['help']:
        print(__doc__+('Your key is set.\n' if os.environ.get('SLIPSTREAM_KEY') else 'SLIPSTREAM_KEY is not set yet.\n'));print('\n'.join(f"{t['name']}: {t['description']}\n    {json.dumps(t['inputSchema']['properties'])}" for t in TOOLS));return
    if args[:1]==['schema']:print(json.dumps(TOOLS,indent=1));return
    key=os.environ.get('SLIPSTREAM_KEY','')
    if not key:raise SystemExit('Set SLIPSTREAM_KEY to the key from the garage page ("Let an agent in").')
    garage=Garage(key,os.environ.get('SLIPSTREAM_URL','http://127.0.0.1:8081'))
    if not args:return serve(garage)
    if args[0]=='ask':
        if len(args)!=4:raise SystemExit('ask ADDRESS MODEL "TASK"')
        ask(garage,*args[1:],key=os.environ.get('MODEL_API_KEY'));return
    if args[0]=='chat':
        if len(args)!=3:raise SystemExit('chat ADDRESS MODEL')
        try:return talk(garage,*args[1:],key=os.environ.get('MODEL_API_KEY'))
        except KeyboardInterrupt:return
    try:values=json.loads(args[1]) if len(args)>1 else {}
    except ValueError:raise SystemExit('Give the arguments as one JSON object, for example \'{"id":"rim.*"}\'') from None
    garage.remember(os.path.join(tempfile.gettempdir(),'slipstream-'+hashlib.sha256(key.encode()).hexdigest()[:16]+'.json'));text,bad=use(garage,args[0],values);garage.remember();print(text);return int(bad)
if __name__=='__main__':
    for s in (sys.stdin,sys.stdout):s.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
