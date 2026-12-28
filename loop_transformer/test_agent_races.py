"""Two full external-agent races. Use --tcp for real loopback sockets, or --memory for HTTP streams."""
import argparse
import base64
from contextlib import ExitStack, contextmanager
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import random
import tempfile
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit
import agent_client
import example_agent
import arena
import weather
import pit
from race_server import Console


# A constant 320 x 192 grayscale JPEG for checking frame ownership and transport.
FRAME=(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIs'
    'IxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCADAAUABAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAAP/EABQQAQAA'
    'AAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
    '/9k='
)


def strategy(water):
    # Leave braking reserve on slicks as the surface wets.
    return dict(mode='Protect tyres' if water>.12 else 'Balanced',
                pace=1.-min(.11,.25*water),line=0.)


class StandIn(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path=='/v1/chat/completions'
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert payload['model']=='crew' and not payload['stream']
        scene=json.loads(payload['messages'][1]['content'])
        assert scene['weather'] and len(scene['car']['tyre_life'])==4
        decision=strategy(scene['water_mm'])
        if scene['radio']:decision.update(reply='Copy, holding the normal line.')
        data=json.dumps({'choices':[{'message':{'content':json.dumps(decision)}}]}).encode()
        self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def log_message(self,*args):pass


@contextmanager
def transport(app,tcp):
    """Use the same request methods, headers, URLs, handlers and JSON in both transports."""
    with ExitStack() as stack:
        ports=[]
        routes={}
        for handler in (Console,StandIn):
            if tcp:
                server=stack.enter_context(ThreadingHTTPServer(('127.0.0.1',0),handler))
                server.arena=app;server.garage=app.garage
                thread=Thread(target=server.serve_forever);thread.start()
                stack.callback(thread.join);stack.callback(server.shutdown)
                ports.append(server.server_port)
            else:
                port=8188+len(ports);ports.append(port)
                routes[port]=handler,SimpleNamespace(arena=app,garage=app.garage,server_port=port)
        if not tcp:
            def dispatch(request,timeout):
                url=urlsplit(request.full_url);handler,server=routes[url.port]
                h=object.__new__(handler)
                h.server=server;h.client_address=('127.0.0.1',1)
                headers=dict(request.header_items(),Host=url.netloc)
                headers['Content-Length']=str(len(request.data))
                head=f'POST {url.path} HTTP/1.0\r\n'+''.join(f'{k}: {v}\r\n' for k,v in headers.items())+'\r\n'
                h.rfile=io.BytesIO(head.encode()+request.data);h.wfile=io.BytesIO()
                h.handle_one_request()
                header,body=h.wfile.getvalue().split(b'\r\n\r\n',1)
                status=int(header.split()[1])
                if status>=400:raise HTTPError(request.full_url,status,'room error',{},io.BytesIO(body))
                return io.BytesIO(body)
            stack.enter_context(patch.object(agent_client,'urlopen',dispatch))
            stack.enter_context(patch.object(example_agent,'urlopen',dispatch))
        yield f'http://127.0.0.1:{ports[0]}/arena',f'http://127.0.0.1:{ports[1]}/v1'


class TestClockArena(arena.Arena):
    # The fixture supplies exactly the regular room ticks between packet receipts.
    def run_room(self,room):pass


def race(root,kind,tcp):
    random.seed(34)
    app=TestClockArena(arena.Journal(root/'history'),arena.Garage(root/'garage'))
    clock=SimpleNamespace(now=100.,monotonic=lambda:clock.now)
    try:
        with transport(app,tcp) as (url,model_url),patch.object(arena,'time',clock),patch.object(
                weather._quiet,'submit',lambda fn,*args:fn(*args)):
            def manager(op,**values):return agent_client.post(url,dict(op=op,**values))
            home=manager('host',weather=kind,name='Slow',external=True)
            guest=manager('join',code=home['room'],name='Fast',external=True)
            room=app.rooms[home['room']]
            agents=[agent_client.Agent(p['agent'],url) for p in (home,guest)]
            model=example_agent.strategist(model_url,'crew')
            assert not agents[0].observe()['jpeg']
            manager('frame',key=guest['manager'],image=FRAME)
            frame=agents[1].observe()
            assert frame['jpeg']==base64.b64decode(FRAME) and frame['car']['image_clock']==0.
            assert not agents[0].observe()['jpeg'] and home['box']!=guest['box']
            manager('message',key=home['manager'],message='Hold the normal line and confirm.')
            manager('start',key=home['manager'])
            arena.futures.wait(room.preparation)
            manager('state',key=home['manager'])
            due=[0.,0.];pending=[None,None];counts=[0,0];peak=0.;reply=False;reconnected=False
            while room.t<1800 and any(c.finish is None for c in room.cars[:2]):
                for i,agent in enumerate(agents):
                    if room.cars[i].finish is not None or room.t+1.e-7<due[i]:continue
                    if pending[i] is None:
                        view=agent.observe()
                        peak=max(peak,view.get('weather',{}).get('water',0.))
                        if i==0:
                            decision=model(view)
                            assert decision is not None and not view['jpeg']
                        else:
                            decision=strategy(view.get('weather',{}).get('water',0.))
                            # The second team runs a fuel-saving strategy. Lift a little more
                            # when following a rival closely on the same part of the road.
                            car=view['car']
                            following=any(0<b['s']-car['s']<max(12.,car['v']*.8)
                                          and abs(b['y']-car['y'])<2.5 for b in view['grid'])
                            if decision['mode']=='Balanced':decision['mode']='Save fuel'
                            decision['pace']*=.90 if following else .96
                            decision['line']=.1
                        pending[i]=(view,decision)
                        due[i]+=1+counts[i]%3 if i==0 else .05
                    else:
                        view,decision=pending[i]
                        result=agent.act(view,decision);assert result['seq']==view['car']['action_seq']+1
                        counts[i]+=1;pending[i]=None;due[i]+=.15 if i==0 else .05
                        if i==0 and counts[i]==1:
                            reply=any('Copy' in e for e in manager('state',key=home['manager'])['events'])
                        if i==0 and counts[i]==4:
                            agents[0]=agent_client.Agent(home['agent'],url)
                            fresh=agents[0].observe();assert fresh['car']['action_seq']==result['seq'] and not fresh['new_messages']
                            reconnected=True
                clock.now+=arena.TICK;room.wall=room.last=clock.now;room.step();app.keep(room)
            finished=[]
            for i,(agent,c) in enumerate(zip(agents,room.cars)):
                obs=agent.observe();car=obs['car'];laps=car['laps_done']
                rank=next(n for n,e in enumerate(obs['grid'],1) if e['id']==car['id'])
                damage=[entry['part'] for entry in car['bill'][:5]]
                print(f"{kind} {c.name}: P{rank}/{len(room.cars)}, {car['note']}, "
                      f"laps {[round(lap,3) for lap in laps]}, actions {counts[i]}, peak water {peak:.3f} mm, "
                      f"fuel {car['fuel']:.2f} L, incidents {car['incidents']}, damage {damage}",flush=True)
                finished.append(car['note']=='Chequered flag' and len(laps)==2 and abs(sum(laps)-car['finish'])<1.e-7)
            assert all(finished),'Both agents must reach the flag'
            assert reply and reconnected and counts[1]>5*counts[0] and (peak>.05)==(kind=='Changing')
    finally:app.shutdown()


def session(root,tcp):
    """A lost response after the live writer accepted an action must be safe to recover."""
    app=arena.Arena(arena.Journal(root/'history'),arena.Garage(root/'garage'))
    try:
        with transport(app,tcp) as (url,model_url):
            host=agent_client.post(url,dict(op='host',external=True,name='Blue',weather='Changing'))
            guest=agent_client.post(url,dict(op='join',external=True,name='Gold',code=host['room']))
            driver=agent_client.Agent(host['agent'],url)
            agent_client.post(url,dict(op='message',key=host['manager'],message='Hold the normal line.'))
            first=driver.observe()
            assert not first['jpeg'] and first['new_messages']
            answer=example_agent.strategist(model_url,'crew')(first)
            assert answer and answer['reply']
            # Discard the actual acknowledgement, as after a dropped connection.
            driver.act(first,answer)
            try:
                driver.act(first,answer)
            except agent_client.RoomError as exc:
                assert 'Stale driver command' in str(exc)
            else:
                raise AssertionError('A duplicate action reached the driver twice')
            resumed=agent_client.Agent(host['agent'],url).observe()
            second=agent_client.Agent(guest['agent'],url).observe()
            assert resumed['car']['action_seq']==first['car']['action_seq']+1
            assert not resumed['new_messages'] and not second['messages']
            assert second['box']!=resumed['box'] and second['car']['action_seq']==-1
            result=agent_client.post(url,dict(op='state',key=host['manager']))
            assert sum(event==answer['reply'] for event in result['events'])==1
            print('Live room: model answered without a frame, discarded acknowledgement recovered, '
                  'duplicate refused, one radio reply, second team independent.',flush=True)
    finally:app.shutdown()


def boxes(root):
    """Drive eight entrants and five rivals from before T13 through one simultaneous call."""
    random.seed(110)
    room=arena.Room(False,arena.Journal(root/'db'))
    for i in range(8):room.join(f'Team{i}',arena.secret(),True)
    room.start()
    for i,car in enumerate(sorted(room.cars,key=lambda c:c.slot)):
        room.world.car_remove(car.car)
        car.car=room.world.car_add(car.spec,arena.LENGTH-520-14*i,(-1)**i*.8,23.)
        for joint,setting in car.joints.items():room.world.car_joint(car.car,joint,setting)
        car.assembly.board(room.world,car.car);car.refresh(room.world);car.swing=car.y-arena.LINE[arena.index(car.s)]
        room.call(car,pit.check(dict(fuel=0,repair=False,tyres=True)))
    served={};max_parallel=0;contacts=set()
    while room.t<240 and any(c.stops!=1 or c.s<arena.LENGTH+310 for c in room.cars):
        room.step()
        working=0
        for c in room.cars:
            contacts.update(h['id'] for h in c.hits if isinstance(h['other'],str))
            if c.stop and c.stop['state']=='work':
                working+=1
                if c.name not in served:
                    assert max(c.many('surface'))==0 and c.speed<.5
                    assert abs(c.s%arena.LENGTH-c.box_s)<2. and abs(c.y-pit.SIDE)<1.1
                    served[c.name]=c.box_s
        max_parallel=max(max_parallel,working)
    waiting=[(c.name,round(c.s-arena.LENGTH,1),round(c.y,1),round(c.speed,1),c.stops,
              c.stop and c.stop['state'],c.exit_station,[arena.joint_group(j) for j in c.lost]) for c in room.cars
             if c.stops!=1 or c.s<arena.LENGTH+310]
    print(f'Boxes: {len(set(served.values()))} distinct stations, {max_parallel} crews working together, '
          f'{len(contacts)} car contacts, {len(room.cars)-len(waiting)} cleared the exit by {room.t:.1f} s',
          flush=True)
    assert max_parallel==13 and len(set(served.values()))==13 and not contacts
    assert not waiting, f'Uncleared (team, station, offset, speed, stops, service, exit station, failed joints): {waiting}'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    transport_args=parser.add_mutually_exclusive_group()
    transport_args.add_argument('--tcp',action='store_true')
    transport_args.add_argument('--memory',action='store_true')
    focused=parser.add_mutually_exclusive_group()
    focused.add_argument('--session',action='store_true',help='only exercise reconnect and live hosted HTTP')
    focused.add_argument('--boxes',action='store_true',help='only run the 13-car pit-lane exercise')
    parser.add_argument('weather',nargs='*',default=['Dry','Changing'])
    args=parser.parse_args()
    if args.boxes:
        with tempfile.TemporaryDirectory() as tmp:boxes(Path(tmp))
    if args.session:
        with tempfile.TemporaryDirectory() as tmp:session(Path(tmp),args.tcp)
    for kind in ([] if args.boxes or args.session else args.weather):
        with tempfile.TemporaryDirectory() as tmp:race(Path(tmp),kind,args.tcp)
