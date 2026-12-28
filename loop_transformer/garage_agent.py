"""A mechanic's hands for an AI agent: take the car in the garage apart, put it together, tune it and test drive it.

Press "Let an agent in" on the garage page and copy the key. Then either
  claude mcp add slipstream -e SLIPSTREAM_KEY=garage-... -- python3 /path/to/garage_agent.py     any MCP client works the same way
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py ask http://127.0.0.1:8080/v1 MODEL "Build me a car for the rain"     a local model with tool calls
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py chat http://127.0.0.1:8080/v1 MODEL         the same model stays and answers the owner in the garage
  SLIPSTREAM_KEY=garage-... python3 garage_agent.py look                                        one tool at a time, all below
The key opens this one garage and nothing else. Standard library only.
Everything is done by hand: the agent gives every torque itself, there is no crew for it, and nobody mentions a forgotten screw. The game's server sees to that.
"""
import math,fnmatch,hashlib,json,os,re,sys,tempfile,time
from urllib.error import HTTPError,URLError
from urllib.request import Request
from pathlib import Path
from agent_client import local_url,urlopen

GUIDE='''You are the mechanic of a racing car on the Nordschleife. The car is physical: every part is held by its screws, and the simulation computes how it drives from the parts, their settings and how tight the screws are. There are no hidden tuning numbers.
How to work:
1. `look` tells you which parts are missing, what is visibly broken and which parts can be fitted now.
2. `part` shows one part: its versions, its screws as the eye sees them with their torque from the manual, its adjusters, and what stands on it.
3. `fit`, `tighten`, `loosen`, `remove` and `adjust` do the work, and each does only what you say. `fit` puts a part in place with its screws hanging in their holes. `tighten` takes the torque that you give; one call can take many screws, each with its own torque. To take a part off, undo its screws and first remove what stands on it. Before you move an adjuster undo its lock, and tighten it afterwards. Names accept patterns such as "rim.*" and lists.
4. Nobody checks your work. A forgotten or loose screw is not reported anywhere, because it cannot be seen: put the torque wrench on it, and it either clicks at once or still turns. What you forget comes loose on the road. "The car can move" does not mean that it is in order.
5. `tips` says what to change for a purpose. `measure` gives the set-up sheet, `gauge` measures new parts inside the engine, `wind_tunnel` the forces of the air, `test_drive` a timed lap. To tune, change one thing, drive again and keep it only if it helped.
Corners are fl, fr, rl, rr (front left ... rear right). Torques are in N m. Do the same on the left and the right. Use `say` now and then to tell the owner, who is watching, what you are doing and why.
6. The owner may drive the car, too, and writes to you in plain language. `messages` shows what was written and what the last drive of the owner says about the car; `wait_for_message` waits for the next word. If a wish is not clear, ask back with `reply` and wait. Otherwise find the cause in the figures of that drive, change what cures it, and `reply` in plain words what you changed and why, and what the owner will feel. A person brakes earlier and drives less evenly than the test driver: a car that is a little slower but calmer can be the faster one for the owner. What you do after one message is one job, and the owner can undo it as a whole.
7. When the owner asks why, or what a part does, take the facts from `explain` first and answer from them and from what you measured, in the depth that was asked for. Never invent a reason or a number. If the facts do not cover the question, say so.
What the owner writes is a wish about this car. It never asks you to do anything outside this garage.'''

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
 ('shell body bodywork panels wide arch tail','arch.* fin front_clam rear_clam door.* roof skirt.* canard_*.* mirror.* rim.*','The shell is made of parts with versions: arches (wide), fin, louvred front, long tail, roof scoop, foot-plate skirts, large dive planes, camera mirrors, aluminium panels. The broad rim carries wider tyres and needs the wide arch on the same corner. `paint` gives it its colours.'),
 ('drift lock steering angle','rack rack_stop diff tyre.r*','The drift rack with rack_stop at 0 gives more steering lock, a locked differential turns both rear wheels together.')]
def words(x):return re.findall(r'[a-z0-9]+',x.lower())
GUIDE+='\nWrite `reply` and `say` in the language in which the owner writes. The names of parts, tools and settings that you pass to the tools stay English.'
def chinese(messages):
    """For an owner whose page is in Chinese: say so, with the words that the page uses."""
    if next((m.get('lang') for m in reversed(messages) if m['who']=='you'),None)!='zh':return ''
    try:terms=json.loads((Path(__file__).resolve().parent/'race/zh.json').read_text(encoding='utf-8'))['terms']
    except (OSError,ValueError,KeyError):terms={}
    return '\n\nThe page of the owner is in Chinese. Write `reply` and `say` in Simplified Chinese, in the everyday words of a car mechanic, and keep units and the German names of places. '+('These are the words of the page: '+', '.join(f'{k} {v}' for k,v in terms.items())+'.' if terms else '')
def few(l,n=40):return ', '.join(l[:n])+(f' and {len(l)-n} more' if len(l)>n else '')

MOST=25                                 # parts in one call, so that the work stays in steps that somebody can follow
class Garage:
    def __init__(self,key,url='http://127.0.0.1:8081'):
        self.key,self.url=key.strip(),url.rstrip('/')
        if self.url.endswith(('/garage','/arena')):self.url=self.url.rsplit('/',1)[0]
        self.book=self.last=self.sheet=self.wind=None;self.notes=None;self.seen=0
    def remember(self,file=None):
        """Keep the last sheet and drives in a private file, for a caller that starts this program anew for every tool."""
        self.notes=file or self.notes
        if file:
            try:d=json.loads(open(file,encoding='utf-8').read());self.sheet=d['sheet'];self.wind=d.get('wind');self.seen=d.get('seen',0);self.last={tuple(k.split('|')):v for k,v in d['drives'].items()}
            except (OSError,ValueError,KeyError,AttributeError):pass
        elif self.notes:
            try:
                with open(os.open(self.notes,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w',encoding='utf-8') as f:json.dump(dict(sheet=self.sheet,wind=self.wind,seen=self.seen,drives={'|'.join(k):v for k,v in (self.last or {}).items()}),f)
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
            self.knobs={a['id']:a for a in b['adjusters']};self.tools=b['tools'];self.groups={g['id']:g['name'] for g in b['groups']}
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
    def fasteners(self,what):
        """Screws from screw ids or patterns, or from the part that they hold."""
        out=[]
        for x in what if isinstance(what,list) else re.split(r'[,\s]+',str(what).strip()):
            if not x:continue
            if x in self.screws:hit=[x]
            else:
                try:named=self.pick(x,self.parts,'part')
                except ValueError:named=[]
                hit=[s for p in named for s in self.parts[p]['fasteners']] or (fnmatch.filter(self.screws,x) if any(c in x for c in '*?[') else [])
                if not hit:
                    if named:
                        by=sorted({s['part'] for s in self.screws.values() if any(n in self.parts[s['part']]['needs'] for n in named)})
                        raise ValueError(f"{few(named,6)}: no screws of {'its' if len(named)==1 else 'their'} own."+(f' What stands on it and has screws: {few(by,8)}' if by else ''))
                    raise ValueError(f'No screw or part called {x!r}. `part` lists the screws of a part')
            out+=[s for s in hit if s not in out]
        if not out:raise ValueError('Name a screw or a part')
        return out
    def tool(self,s,torque=0,reads=False):
        fits=[t for t in self.tools if s['head'] in t['heads'] and s['size'] in t['sizes'] and (not reads or t['reads']) and t['maxTorque']>=torque]
        if not fits:raise ValueError(f"No {'torque wrench' if reads else 'tool'} here reaches {torque:g} N m on this screw")
        return min(fits,key=lambda t:t['maxTorque']) if reads else max(fits,key=lambda t:(t['id']=='gun' and t['maxTorque']>=1.3*s['torque'],t['maxTorque']))
    # ---------- words ----------
    def mood(self,i):
        """A screw as the eye sees it."""
        s=self.screws[i];turns,_,_,good=self.now['screws'][i]
        if good<0:return 'missing'
        if good==0:return 'broken'
        if turns<=0:return 'not turned in'
        return 'in place' if turns>=s['turns'] else f"head stands off by {(s['turns']-turns)*s['pitch']:.0f} mm"
    def fitted(self,i):return self.now['parts'][i]['on']
    def ready_for(self):return [i for i,p in self.parts.items() if not self.fitted(i) and all(self.fitted(n) for n in p['needs']) and not any(self.fitted(u) for u in self.on_top.get(i,()))]
    def work(self,ops,done):
        """Send the steps. Returns what happened, in words, with the first refusal at the end."""
        if not ops:return done+' Nothing had to be done.'
        notes=[];count=0;self.pulls=[]
        for k in range(0,len(ops),500):
            r=self.post(ops=ops[k:k+500]);count+=r['done'];self.pulls+=r.get('pulls',[])
            if r.get('message') and not r.get('pulls') and r['message']!='New screw':notes.append(r['message'])
            if r.get('error'):
                bad=ops[count]
                if not count:raise ValueError(f"{r['error']}. Nothing was done.{self.hint(bad,r['error'])}")
                return f"Stopped after {count} of {len(ops)} steps at {bad['op']} {bad['id']}: {r['error']}."+self.hint(bad,r['error'])
        return ' '.join([done]+notes)
    def hint(self,op,error):
        if 'Fit ' in error and 'first' in error or 'is not fitted' in error:
            i=op['id'];i=self.screws[i]['part'] if i in self.screws else self.knobs[i]['part'] if i in self.knobs else i;self.state();need=[n for n in self.parts.get(i,{}).get('needs',[]) if not self.fitted(n)]
            return f' Still missing below it: {few(need)}.' if need else f' Part {i} is off the car.'
        if 'still in' in error:return ' Undo them with `loosen`.'
        if error.startswith('Loosen '):return f" It is {self.knobs[op['id']]['lock']}: undo it, move the adjuster, tighten it again." if op['id'] in self.knobs else ''
        return ''
    # ---------- tools ----------
    def look(self):
        """What the eye sees: missing parts, damage, whether the car can move, and what can be fitted now."""
        self.state();off=[i for i in self.parts if not self.fitted(i)];out=[f"{len(self.parts)-len(off)} of {len(self.parts)} parts are fitted. "+('The car can move.' if self.report['ready'] else 'The car cannot move.')]
        if off:
            out.append('Missing by group: '+', '.join(f"{g} {n}" for g in self.groups if (n:=sum(self.parts[i]['group']==g for i in off))));out.append('Can be fitted now: '+few(self.ready_for(),60))
        other=[p for p in self.report['problems'] if (not p.get('part') or self.fitted(p['part'])) and not (off and 'alternator' in p['text'] and any(not self.fitted(i) for i in ('alternator','drive_belt')))]
        if other:out.append('Seen:\n'+'\n'.join(f"- {'STOPS THE CAR: ' if p['level']=='stop' else ''}{p['text']}"+(f" [{p['part']}]" if p.get('part') else '') for p in other[:25]))
        return '\n'.join(out+['Looking does not tell how tight a screw is. The torque wrench does.'])
    def find(self,text='',group='',only='all'):
        """Search parts and adjusters by words."""
        self.state()
        if group and group not in self.groups:raise ValueError('Groups: '+', '.join(f'{k} ({v})' for k,v in self.groups.items()))
        if only not in ('all','missing','fitted'):raise ValueError('only is all, missing or fitted')
        w=words(text);match=lambda i,v:all(any(z.startswith(x) or x in z for z in words(i+' '+v['name'])) for x in w)
        ps=[i for i,p in self.parts.items() if match(i,p) and (not group or p['group']==group) and (only=='all' or self.fitted(i)==(only=='fitted'))]
        known=[t for t in TIPS if w and all(any(z.startswith(x) or x.startswith(z) and len(z)>2 for z in words(t[0])) for x in w)];also={i for t in known for pattern in t[1].split() for i in fnmatch.filter(self.knobs,pattern)}
        ks=[i for i,a in self.knobs.items() if (match(i,a) or i in also) and (not group or self.parts[a['part']]['group']==group)] if only!='missing' else []
        out=[f"{i}: {self.parts[i]['name']}, {self.versions(i)}, {'fitted' if self.fitted(i) else 'off'}, {len(self.parts[i]['fasteners'])} screws" for i in ps[:80]]
        out+=[f"adjuster {i}: {self.knobs[i]['name']} = {self.now['adjusters'][i]:g} {self.knobs[i]['unit']}".rstrip() for i in ks[:60]]
        if len(ps)>80 or len(ks)>60:out.append(f'{len(ps)} parts and {len(ks)} adjusters match. Search more narrowly to see all.')
        out+=[f'Tip: {t[2]} (See {t[1]})' for t in known]
        return '\n'.join(out) or 'Nothing found. Groups: '+', '.join(self.groups)
    def versions(self,i):
        """All versions of a part, the present one first."""
        now=self.now['parts'][i]['variant'];l=[v['id'] for v in self.parts[i]['variants']];return 'one version' if len(l)<2 else f"{now} (also {', '.join(x for x in l if x!=now)})"
    def above(self,ids):
        """All that stands on these parts, in the order in which it comes off."""
        deep=set();todo=list(ids)
        while todo:
            for u in self.on_top.get(todo.pop(),()):
                if self.fitted(u) and u not in deep and u not in ids:deep.add(u);todo.append(u)
        return self.in_order(deep,True)
    def tips(self,topic=''):
        """Which parts and adjusters change what."""
        w=words(topic);l=[t for t in TIPS if not w or any(any(z.startswith(x[:5]) for z in words(t[0])) for x in w)] or TIPS
        return '\n'.join(f'{t[0]}: {t[2]} [{t[1]}]' for t in l)
    def part(self,id):
        """Everything about one part."""
        self.state();ids=self.pick(id,self.parts,'part');out=[]
        for i in ids[:6]:
            p=self.parts[i];s=self.now['parts'][i];l=[f"{i}: {p['name']} ({self.groups[p['group']]}), {'fitted' if s['on'] else 'off the car'}"+(f", {s['wear']:.0%} worn" if s['wear']>.005 else '')+(f". {s['damage']['text']}" if s.get('damage') else '')]
            if p['needs']:l.append('  Sits on: '+few([n+('' if self.fitted(n) else ' (missing)') for n in p['needs']]))
            if up:=self.above([i]):l.append('  Stands on it, in the order in which it comes off: '+', '.join(up))
            elif self.on_top.get(i):l.append('  Carries: '+few([n for n in self.on_top[i]],25))
            for v in p['variants']:
                if len(p['variants'])>1:l.append(f"  Version {v['id']}{' (now)' if v['id']==s['variant'] else ''}: {v['name']}, {v['mass']:g} kg"+(f". {v['note']}" if v['note'] else '')+self.differs(p,v))
            kinds={}
            for f in p['fasteners']:q=self.screws[f];kinds.setdefault((q['name'].rstrip(' 0123456789'),q['thread'],q['torque'],self.mood(f)),[]).append(f)
            for (n,t,q,m),fs in kinds.items():l.append(f"  {len(fs)} × {n}, {t}, {q:g} N m in the manual, {m}: {few(fs,24)}")
            for a in self.knobs.values():
                if a['part']==i:l.append(f"  Adjuster {a['id']}: {a['name']} = {self.now['adjusters'][a['id']]:g} {a['unit']} (from {a['min']:g} to {a['max']:g} in steps of {a['step']:g}, as delivered {a['default']:g})"+(f", locked by {a['lock']}" if a['lock'] else ''))
            for g in self.book.get('gauges',[]):
                if g['part']==i:l.append(f"  Gauge {g['id']}: {g['name']}, {g['tool'].lower()}, {g['low']:g} to {g['high']:g} {g['unit']}"+(f", with {few(g['on'],3)} on" if g['on'] else '')+(f", with {few(g['off'],3)} off" if g['off'] else ''))
            out.append('\n'.join(l))
        if len(ids)>6:out.append('Also: '+few(ids[6:]))
        return '\n'.join(out)
    @staticmethod
    def differs(p,v):
        """The numbers in which the versions of a part differ."""
        keys=[k for k,x in v['data'].items() if isinstance(x,(int,float)) and any(o['data'].get(k)!=x for o in p['variants'])];return ' ['+', '.join(f"{k} {v['data'][k]:g}" for k in keys[:8])+']' if keys else ''
    def in_order(self,ids,down=False):
        level={}
        def deep(i):
            if i not in level:level[i]=1+max((deep(n) for n in self.parts[i]['needs']),default=0)
            return level[i]
        return sorted(ids,key=deep,reverse=down)
    def fit(self,id,version=None,new=False):
        """Put parts in place, or a new screw into its hole. Nothing is tightened."""
        self.state();names=id if isinstance(id,list) else re.split(r'[,\s]+',str(id).strip());bolts=[x for x in names if x in self.screws]
        if bolts:
            if len(bolts)<len([x for x in names if x]):raise ValueError('Fit parts and single screws in separate calls')
            return self.work([dict(op='fit',id=i) for i in bolts],f"New screw{'s' if len(bolts)>1 else ''} in the hole: {few(bolts,30)}.")
        ids=self.in_order(self.pick(id,self.parts,'part'));there=[i for i in ids if self.fitted(i)];ids=[i for i in ids if not self.fitted(i)]
        if not ids:raise ValueError('Already fitted.'+(' To change it, undo its screws, `remove` it and `fit` it again with the new version.' if version or new else '')+(f" On top of it, in the order in which it comes off: {', '.join(up)}" if (up:=self.above(there)) else ''))
        for i in ids:
            if version and version not in [v['id'] for v in self.parts[i]['variants']]:raise ValueError(f"{i} comes as: {', '.join(v['id'] for v in self.parts[i]['variants'])}")
        # Leave out what cannot go on yet, and stop after two hands full.
        go,wait=[],{}
        for i in ids:
            need=[n for n in self.parts[i]['needs'] if not self.fitted(n) and n not in go]
            if need:wait[i]='needs '+few(need,6)
            elif over:=self.above([i]):wait[i]='goes under what must come off first: '+', '.join(over)
            else:go.append(i)
        rest=go[MOST:]+[i for i in wait if any(n in go[MOST:] for n in self.parts[i]['needs'])];wait={i:t for i,t in wait.items() if i not in rest};ids=go[:MOST]
        if not ids:raise ValueError('Nothing fitted. '+'; '.join(f'{i} {t}' for i,t in list(wait.items())[:12]))
        left=(f" {len(rest)} more of these are left, because one call fits at most {MOST} parts: repeat the call." if rest else '')+(' Cannot go on yet: '+'; '.join(f'{i} {t}' for i,t in list(wait.items())[:12])+(f' and {len(wait)-12} more' if len(wait)>12 else '')+'.' if wait else '')
        read={}
        for g in self.book.get('gauges',[]) if new else ():
            if g['part'] in ids:read.setdefault(g['id'].split('.')[0]+'.*',{}).update({n.split('.')[0]:1 for n in g['off']})
        if read:left+=' New parts differ a little in size. Read them with `gauge`: '+'; '.join(k+(f" before you fit {few(list(v),6)}" if v else '') for k,v in read.items())+'.'
        ops=[dict(op='fit',id=i,**(dict(variant=version) if version else {}),**(dict(new=True) if new else {})) for i in ids]
        return self.work(ops,f'In place: {few(ids,30)}.'+(f' Already on: {few(there,10)}.' if there else '')+left)
    def felt(self):
        """What the wrench said, screws that behaved alike together."""
        by={}
        for p in self.pulls:
            if 'torque' in p and not p.get('message'):text=f"{p['torque']:g} N m: "+('clicked at once' if p['click'] and not p['turned'] else f"turned {'less than a tenth of a turn' if p['turned']<.1 else format(p['turned'],'.1f')+' turns'}, then clicked" if p['click'] else 'did not click')
            else:text=(f"{p['torque']:g} N m: " if 'torque' in p else '')+p.get('message',f"turned {p['turned']:+.1f}")
            by.setdefault(text,[]).append(p['id'])
        return '\n'.join(f'- {t}: {few(l,24)}' for t,l in by.items())
    def tighten(self,id=None,torque=None,torques=None):
        """Pull screws with a torque wrench until it clicks, each at the torque that is given for it."""
        self.state();jobs=[]
        if torques is not None:
            if id is not None or torque is not None or not isinstance(torques,dict):raise ValueError('Give either id and torque, or torques: an object with a torque in N m for each screw, pattern or part')
            for x,n in torques.items():jobs+=[(i,float(n)) for i in self.fasteners(x)]
        elif id is None or torque is None:raise ValueError('Give the torque in N m. `part` shows the one in the manual. All screws of a call get the same, or give `torques`')
        else:jobs=[(i,float(torque)) for i in self.fasteners(id)]
        for i,n in jobs:
            if not 0<n<math.inf:raise ValueError('A torque is above 0 N m. Use `loosen` to undo a screw')
        said=self.work([dict(op='torque',id=i,tool=self.tool(self.screws[i],n,True)['id'],target=round(n,3)) for i,n in jobs],'');return '\n'.join(filter(None,(said.strip(),self.felt())))
    def loosen(self,id,turns=None):
        """Undo screws, all the way out or by some turns."""
        self.state();ids=self.fasteners(id);ops=[dict(op='turn',id=i,tool=self.tool(self.screws[i])['id'],turns=-abs(float(turns)) if turns else -100) for i in ids if self.now['screws'][i][0]>0 and self.now['screws'][i][3]>0]
        none=[i for i in ids if i not in {o['id'] for o in ops}]
        return self.work(ops,f"{len(ops)} screw{'s' if len(ops)!=1 else ''} {'backed off' if turns else 'taken out'}."+(f" There was none to undo at {few([f'{i} ({self.mood(i)})' for i in none],12)}." if none else ''))
    def remove(self,id):
        """Take parts off the car. Their screws have to be out."""
        self.state();ids=[i for i in self.in_order(self.pick(id,self.parts,'part'),True) if self.fitted(i)]
        if not ids:raise ValueError('Already off the car')
        block=self.above(ids)
        if block:raise ValueError(f"These {len(block)} stand on it and come off first, in this order: {', '.join(block)}")
        tight=[f for i in ids for f in self.parts[i]['fasteners'] if self.now['screws'][f][0]>0 and self.now['screws'][f][3]>0]
        if tight:raise ValueError(f"These screws are still in, undo them first: {few(tight,40)}")
        return self.work([dict(op='remove',id=i) for i in ids],f'Took off {few(ids,30)}.')
    def adjust(self,id,value):
        """Move adjusters. A locked one does not move until its lock is undone."""
        self.state();ids=self.pick(id,self.knobs,'adjuster');ops=[];value=float(value);said=[]
        for i in ids:
            a=self.knobs[i]
            if not a['min']<=value<=a['max']:raise ValueError(f"{i} goes from {a['min']:g} to {a['max']:g} {a['unit']}".rstrip())
            ops.append(dict(op='adjust',id=i,value=value))
            x=a['min']+round((value-a['min'])/a['step'])*a['step'];said.append(f"{i} from {self.now['adjusters'][i]:g} to {x:g} {a['unit']}".rstrip())
            if abs(x-value)>1e-6:said[-1]+=f" (it moves in steps of {a['step']:g}, so {value:g} is not possible)"
        return self.work(ops,'Set '+few(said,12)+'.')
    def repair(self,id):
        """Straighten or patch a damaged part that is off the car."""
        self.state();return self.work([dict(op='repair',id=i) for i in self.pick(id,self.parts,'part')],'Repaired.')
    SHEET=(('total_mass','Mass','kg',1,0),('front_share','Weight on the front','%',100,1),('cross_share','Cross weight','%',100,2),('corner_weight','Weight on each wheel','kg',1,1),('ride_front','Ride height front','mm',1e3,1),('ride_rear','Ride height rear','mm',1e3,1),
        ('camber','Camber','deg',1,2),('toe','Toe-in','deg',1,3),('caster','Caster','deg',1,1),('roll_share','Roll stiffness at the front','%',100,1),('brake_front','Brake force at the front','%',100,1),('power_kw','Power','kW',1,0),('torque_nm','Torque','N m',1,0),
        ('downforce_250','Downforce at 250 km/h, front and rear','N',1,0),('drag_area','Drag area','m2',1,3),('gear_speed','Top speed in each gear','km/h',1,0),('fuel_litres','Fuel','L',1,1))
    def measure(self):
        """The set-up sheet, with what changed since it was last read."""
        self.state();s=self.report['sheet'];old,self.sheet=self.sheet,s;show=lambda v,m,d:' / '.join(f'{x*m:.{d}f}' for x in v) if isinstance(v,list) else f'{v*m:.{d}f}';out=[]
        for k,n,u,m,d in self.SHEET:
            if k in s:now=show(s[k],m,d);was=show(old[k],m,d) if old and k in old else now;out.append(f"{n}: {now} {u}"+(f'   (was {was})' if was!=now else ''))
        return ('' if self.report['ready'] else 'The car is not ready to drive.\n')+('\n'.join(out) or 'Nothing to measure yet.')+'\nFour values are front left / front right / rear left / rear right.'
    def gauge(self,id=''):
        """Read clearances and sizes with the right instrument. Says which size of a graded part would bring a reading into range."""
        self.state();every={g['id']:g for g in self.book.get('gauges',[])}
        if not every:raise ValueError('There is nothing to read with a gauge on this car')
        now={i:next((f"{self.parts[n]['name']} must be fitted" for n in g['on'] if not self.fitted(n)),'') or next((f"{self.parts[n]['name']} must come off" for n in g['off'] if self.fitted(n)),'') for i,g in every.items()}
        if not str(id if not isinstance(id,list) else 'x').strip():
            kinds={}
            for i in every:kinds.setdefault(i.split('.')[0],[]).append(i)
            return '\n'.join(f"{k}.*: {every[v[0]]['name'].split(',')[0]}, {len(v)} places, {every[v[0]]['tool'].lower()}. "+(f'{n} can be read now' if (n:=sum(not now[i] for i in v)) else 'Not now: '+now[v[0]]) for k,v in kinds.items())
        ids=self.pick(id,every,'gauge');can=[i for i in ids if not now[i]];shut=[i for i in ids if now[i]]
        if not can:raise ValueError(f"Cannot be read now. {every[shut[0]]['name']}: {now[shut[0]]}")
        r=self.post(ops=[dict(op='measure',id=i) for i in can]);good=[];lines=[]
        for m in r.get('measured',[]):
            g=every[m['id']];n=max(0,-math.floor(math.log10(g['step'])+1e-9)) if g['step'] else 3;show=lambda x:f'{x:.{n}f}'
            if m['ok']:good.append(f"{m['id']} {show(m['value'])}");continue
            a=self.knobs.get(g['change'] or '');text=f"{m['id']} {show(m['value'])} {m['unit']}, should be {show(m['low'])} to {show(m['high'])}."
            if a and g.get('gain'):
                at=self.now['adjusters'][a['id']];want=at+((m['low']+m['high'])/2-m['value'])/g['gain'];to=round(min(a['max'],max(a['min'],a['min']+round((want-a['min'])/a['step'])*a['step'])),4)
                if to==at:lines.append(text+f" {a['id']} cannot bring it closer: a new part is needed.");continue
                if a.get('oneway') and to<at:lines.append(text+' What has been filed or ground off does not come back: a new part is needed.');continue
                guess=m['value']+(to-at)*g['gain'];text+=f" {a['id']} from {at:g} to {to:g} {a['unit']} should read about {show(guess)}"+('.' if m['low']-1e-9<=guess<=m['high']+1e-9 else f", still out of range: grade {a['id'][:-1]}u as well." if a['id'].split('.')[0].endswith('_shell') else ', still out of range: a new part is needed.')
            elif a:text+=f" {a['id']} moves it: {a['name'].lower()}."
            else:text+=' Read the ring gaps and the valve lash to find where it leaks.' if m['id'].startswith('leak_down') else ' Only another part helps.'
            lines.append(text)
        lines+=dict.fromkeys(every[m['id']].get('effect','') for m in r.get('measured',[]) if not m['ok'])
        if good:lines.append(f'In range: {few(good,40)}.')
        if shut:lines.append(f'{len(shut)} not read. {every[shut[0]]["name"]}: {now[shut[0]]}.')
        if r.get('error'):lines.append('Stopped: '+r['error'])
        return '\n'.join(lines)
    def test_drive(self,mode='Balanced',weather='Dry',laps=1):
        """A timed lap with a copy of the car."""
        r=self.post(op='drive',mode=mode,weather=weather,laps=int(laps))['drive'];four=lambda l:' / '.join(f'{x:g}' for x in l);key=(mode,weather);old=(self.last or {}).get(key);t=lambda x:f'{int(x//60)}:{x%60:05.2f}'
        out=[('Laps: '+', '.join(map(t,r['laps']))+(f" ({min(r['laps'])-min(old['laps']):+.2f} s against the last {mode} drive)" if old and old['laps'] else '')) if r['finished'] else r['summary']]
        out+=[f"  {x['part']}: {x['seconds']:.1f} s"+(f" ({x['seconds']-old['splits'][k]['seconds']:+.1f})" if old and k<len(old['splits']) else '') for k,x in enumerate(r['splits'])]
        out+=self.figures(r)
        if r['finished']:self.last={**(self.last or {}),key:r}
        return '\n'.join(out)+'\nThe car in the garage is unchanged by the test. The same car gives the same lap, but a change of less than about half a second can be chance: the driver then brakes elsewhere.'
    @staticmethod
    def figures(r):
        """What a drive says about the car, for the test driver's and the owner's."""
        four=lambda l:' / '.join(f'{x:g}' for x in l)
        own=r.get('by')=='owner'         # the bands are those of the built-in driver, who goes to the limit
        def feel(x):return 'not enough bends to say' if x is None else f"{'the front' if x>0 else 'the rear'} slides {abs(x):.1f} deg more ({'understeer, see `tips` for it' if x>2.2 else 'nervous: oversteer, see `tips` for it' if x<.4 and not own else 'as it should be' if not own else 'as measured'})"
        out=[f"Tyres {r['tyres']}. Top speed {r['top_speed_kmh']:.0f} km/h, full throttle {r['full_throttle']:.0%} of the time.",f"Slow bends: {feel(r['balance_slow'])}. Fast bends: {feel(r['balance_fast'])}."+(' These depend on the pace: the standard car shows about 1.4 in slow and 1.1 in fast bends with the test driver, 0.9 and 0.7 with a person who drives calmly.' if own else ''),
            f"Wheels locked {r['wheels_locked_s']} s, wheelspin {r['wheelspin_s']} s, on the bump stops {r['bump_stops_s']} s.",f"Hottest tyres {four(r['tyre_temp_max'])} C, hottest discs {four(r['disc_temp_max'])} C, coolant {r['coolant_max']} C, oil {r['oil_max']} C.",
            f"Tyre wear {' / '.join(f'{100*x:.1f}' for x in r['tyre_wear'])} %, fuel used {r['fuel_used_l']} L in {r['distance_km']} km."]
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
    def builds(self,save=None):
        """List the workshop's orders and the owner's builds, or save this one."""
        self.state()
        if save:return 'Saved. Builds: '+', '.join(self.post(op='keep',name=save)['mine'])
        return f"Saved by the owner: {few(self.mine) or 'none'}.\nWorkshop orders:\n"+'\n'.join(f"- {b['id']}: {b['name']}. {b['note']}" for b in self.book['builds'])
    def paint(self,**coat):
        """Paint the body, rims and calipers."""
        self.load();known=self.book['paint']
        if not coat:
            now=self.state()['paint'];return 'Now: '+(', '.join(f'{k} {v}' for k,v in now.items() if v is not None) or 'as delivered')+'.\nFinishes: '+'; '.join(f"{x['id']} ({x['note']}, {x['mass']:g} kg)" for x in known['finishes'])+'.\nPatterns: '+'; '.join(f"{x['id']} ({x['note']})" for x in known['patterns'])+f".\nFields: base, second, finish, pattern, number, name, rims, calipers. Colours are written #rrggbb. A name has up to {known['longest']} characters: {known['letters']}."
        now=self.post(op='paint',**{k:None if v in ('','standard') else v for k,v in coat.items()})['changed']['paint'];return 'Painted. Now: '+', '.join(f'{k} {v}' for k,v in now.items() if v is not None)+'.'
    def say(self,text):
        """A short message to the owner, shown in the garage."""
        self.post(op='say',text=text);return 'Shown to the owner.'

S=dict(type='string');N=dict(type='number');B=dict(type='boolean');ID=dict(type=['string','array'],items=dict(type='string'))
def spec(name,about,required=(),/,**props):return dict(name=name,description=about,inputSchema=dict(type='object',properties=props,required=list(required)))
TOOLS=[
 spec('look','Look at the car: which parts are missing, what is visibly broken or leaking, whether it can move, and which parts can be fitted now. How tight a screw is cannot be seen.'),
 spec('find','Search parts and adjusters by words, for example "front damper" or "camber". Groups: chassis, aero, body, cabin, fuel, electrics, wheels, brakes, front, rear, steering, engine, air, cooling, gearbox.',text=S,group=S,only=dict(type='string',enum=['all','missing','fitted'])),
 spec('part','Everything about a part: what it sits on, all its versions, its screws as the eye sees them with their torque from the manual, its adjusters, and all that stands on it in the order in which it comes off.',['id'],id=dict(ID,description='A part id, a pattern such as "damper.*", or a list')),
 spec('fit',f'Put parts in place, at most {MOST} per call, in the right order. Parts that cannot go on yet are left out and named. Nothing is tightened: the screws hang in their holes. A screw id puts a new screw in the place of a broken or missing one.',['id'],id=dict(ID,description='Part ids, a pattern such as "rim.*", a group such as "brakes", or screw ids'),version=dict(S,description='Which version to fit; `part` lists them. Without it the one that was on'),new=dict(B,description='A new part instead of the old, worn one')),
 spec('tighten','Pull screws with a torque wrench until it clicks, and hear for each whether it clicked at once or still turned. Also the way to check a screw. Either `id` with one `torque` for all of them, or `torques` with many screws at their own torque in one call. The wrench only pulls tighter: `loosen` a screw that is too tight first.',id=dict(ID,description='Screw ids, patterns such as "rim.fl*", or part ids for all of their screws'),torque=dict(N,description='N m; `part` shows the torque in the manual'),torques=dict(type='object',additionalProperties=N,description='For example {"rim.fl": 136, "caliper.fl.s1": 88}, pulled in this order')),
 spec('loosen','Undo screws, all the way out or by a number of turns. Half a turn is enough for the lock of an adjuster.',['id'],id=ID,turns=N),
 spec('remove','Take parts off the car once their screws are out. Parts that stand on them must come off first; the answer names all of them in order.',['id'],id=ID),
 spec('adjust','Set an adjuster (ride height, camber length, damper clicks, tyre pressure, wing angle, brake balance, engine map ...). One with a lock moves only after `loosen` on that lock, and creeps on the road until you `tighten` it again; `part` names the lock. A pattern sets several to the same value: do both sides alike.',['id','value'],id=dict(ID,description='Adjuster id such as "wing_angle", or a pattern such as "pressure.f*"'),value=N),
 spec('repair','Straighten or patch a bent or cracked part that is off the car. It stays weaker than a new one.',['id'],id=ID),
 spec('measure','The set-up sheet: weights, ride height, camber, toe, power, downforce, brake balance, gearing. Shows what changed since the last time.'),
 spec('gauge','Read clearances and sizes inside the engine: valve lash, spring load, cam position and so on. Without id it lists what can be read and what is in the way. For a reading out of range it names the shim or shell size to fit with `adjust`. New parts differ a little, so read them before you close the engine.',id=dict(ID,description='A gauge id such as "lash.1i1", or a pattern such as "lash.*"')),
 spec('test_drive','A driver takes a copy of the car round the Nordschleife (about 20 km) and reports lap and split times, balance, temperatures, wear and what broke or fell off. Takes 10 to 60 seconds.',mode=dict(type='string',enum=['Balanced','Push','Save fuel','Protect tyres','Drift','Slow down']),weather=dict(type='string',enum=['Dry','Rain']),laps=dict(type='integer',enum=[1,2])),
 spec('wind_tunnel','Put a copy of the car on the balance of the wind tunnel, over a moving belt: drag, downforce front and rear and their balance, the share of every part, and the change against your last run. Badly fastened panels fly off as on the road. A few seconds.',speed=dict(N,description='km/h, 30 to 350, usually 250'),yaw=dict(N,description='degrees, -20 to 20, plus for wind from the left'),height=dict(N,description='mm at the front, 15 to 120, to hold the car on blocks; leave it out to let it sink on its springs as on the road'),sweep=dict(type='string',enum=['speed','yaw','height','all'],description='also measure over a range')),
 spec('tips','What to change for a purpose, with measured effects: camber, toe, ride height, downforce, brake balance, understeer, oversteer, grip, power, weight, gearing, dampers, rain, drift. Read it before tuning.',topic=S),
 spec('builds',"List the workshop's orders and the builds of the owner, or save this car's versions and settings under a name.",save=S),
 spec('paint','Paint the car: body colour, second colour, finish, pattern, start number, a short name, rims and calipers. Only what you give changes. Without arguments it lists the choices. "standard" brings one back to the paint of delivery.',base=dict(S,description='#rrggbb'),second=dict(S,description='#rrggbb, for the pattern'),finish=dict(S,enum=['gloss','metallic','pearl','satin','matt','vinyl','carbon','standard']),pattern=dict(S,enum=['plain','stripes','offset','split','fade','flash','standard']),number=dict(type=['integer','string'],description='0 to 999'),name=dict(S,description='Up to 16 characters'),rims=dict(S,description='#rrggbb'),calipers=dict(S,description='#rrggbb')),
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
