"""Exercise camera and radio concurrently on an isolated local practice profile."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import median
import sys
from time import monotonic, sleep
from urllib.request import Request, urlopen

def request(path, **payload):
    return urlopen(Request('http://127.0.0.1:8081/'+path, json.dumps(payload).encode(),
                           {'Content-Type':'application/json'}), timeout=90)

def post(path, **payload):
    with request(path, **payload) as response:
        return json.load(response)

def check(frames):
    key=post('arena',op='practice',name='Timing probe')['manager']
    latencies=[]
    def frame(i):
        image=base64.b64encode((frames/f'{i%48}.jpg').read_bytes()).decode()
        result=post('drive',key=key,image=image)
        assert result['kv_bytes']==0
        latencies.append(result['ms'])
        return monotonic()

    def radio(message,start):
        deltas=[]
        times=[]
        with request('radio',key=key,message=message) as r:
            for line in r:
                event=json.loads(line)
                assert 'error' not in event,event
                if 'delta' in event:
                    if not deltas:
                        print('First token after',round(monotonic()-start,2),'s',flush=True)
                    times.append(monotonic())
                    deltas.append(event['delta'])
                if event.get('done'):
                    assert deltas and ''.join(deltas).strip()==event['reply']
                    if len(times)>1:
                        print(len(times),'deltas,',round((len(times)-1)/(times[-1]-times[0]),2),
                              'deltas/s after first, longest gap',
                              round(max(b-a for a,b in zip(times,times[1:])),3),'s')
                    print(message,event['mode'],event['reply'],flush=True)
                    assert event['mode']=='Push',event
                    if message.endswith('?'):assert event['field']=='stress',event
                    return monotonic()
        raise AssertionError('Radio stream ended without a reply')

    try:
        deadline=monotonic()+60
        while post('arena',op='state',key=key)['state']!='racing':
            assert monotonic()<deadline,'Practice never started'
            sleep(.1)
        frame(0)
        latencies.clear()
        i=1
        with ThreadPoolExecutor(1) as pool:
            for message in ('Push','Why are you so stressed?'):
                timestamps=[monotonic()]
                reply=pool.submit(radio,message,timestamps[0])
                while not reply.done():
                    sleep(.22)  # browser cadence during radio
                    timestamps.append(frame(i))
                    i+=1
                end=reply.result()
                gaps=[b-a for a,b in zip(timestamps,timestamps[1:])]
                print('Total',round(end-timestamps[0],2),'s, frames before reply',
                      sum(t<end for t in timestamps[1:]),'max gap',round(max(gaps),2),'s',flush=True)
                assert timestamps[1]<end and max(gaps)<3, 'Practice heartbeat missed'
        print('Median concurrent /drive time',median(latencies),'ms')
    finally:
        post('arena',op='leave',key=key)

if __name__=='__main__':
    check(Path(sys.argv[1]))
