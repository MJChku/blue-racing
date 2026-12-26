"""Agent SDK. Run this file for a local transport test, or supply your policy to drive()."""
import base64
from getpass import getpass
import json
import time
from urllib.request import Request, urlopen

def drive(policy,key,url="http://127.0.0.1:8081/arena",interval=.15):
    def post(op,**values):
        payload=json.dumps(dict(op=op,key=key,**values)).encode()
        with urlopen(Request(url,payload,{'Content-Type':'application/json'}),timeout=10) as r:
            return json.load(r)
    previous=0
    while True:
        observation=post('observe')
        if observation['car']['finish'] is not None:return observation
        observation['jpeg']=base64.b64decode(observation.pop('image'))
        observation['new_messages']=[m for m in observation['messages'] if m['seq']>previous]
        if observation['jpeg']:
            action=policy(observation)
            if action is not None:
                post('action',**action)
                if observation['messages']:previous=observation['messages'][-1]['seq']
        time.sleep(interval)

if __name__=='__main__':
    def transport_test(view):
        print(view['clock'],view['car']['section'],len(view['jpeg']),view['new_messages'])
        return {'line':0,'pace':.95,'mode':'Balanced'}
    drive(transport_test,getpass("Private driver key: "))
