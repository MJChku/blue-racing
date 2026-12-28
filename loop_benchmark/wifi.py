"""A bad Wi-Fi between a guest and the game: python3 wifi.py LISTEN_PORT TO_PORT, and on standard input lines such as
    0.008 0.01 4 0.2      delay and mean jitter in each direction, and a stall about every 4 s for about 0.2 s, in seconds
    down                  nothing arrives any more, and nobody is told
It listens on 127.0.0.2."""
import asyncio,random,socket,sys,time
class Air:
    delay=.003;jitter=0.;every=0.;stall=0.;down=False;until=0.;next=0.
    def say(self,line):
        words=line.split()
        if words==['down']:self.down=True
        elif words:self.delay,self.jitter,self.every,self.stall=map(float,words);self.down=False;self.next=time.monotonic()+self.every
    async def weather(self):
        while True:
            now=time.monotonic()
            if self.every and now>self.next:self.until=now+random.uniform(.5,1.5)*self.stall;self.next=now+random.expovariate(1/self.every)
            await asyncio.sleep(.01)
    async def carry(self,r,w):
        """One direction of a connection. Bytes stay in their order, as TCP keeps them."""
        on_the_way=asyncio.Queue()
        async def arrive():
            while True:
                due,data=await on_the_way.get()
                while self.down or (left:=max(due,self.until)-time.monotonic())>0:await asyncio.sleep(.02 if self.down else left)
                if data is None:w.close();return
                w.write(data);await w.drain()
        async def send():
            due=0.;data=b'x'
            while data:
                try:data=await r.read(65536)
                except OSError:data=b''
                due=max(due,time.monotonic()+self.delay+(random.expovariate(1/self.jitter) if self.jitter else 0.));on_the_way.put_nowait((due,data or None))
        try:await asyncio.gather(send(),arrive())
        except OSError:w.close()
async def main(port,to):
    air=Air()
    async def line(r,w):
        try:R,W=await asyncio.open_connection('127.0.0.1',to)
        except OSError:w.close();return
        for x in (w,W):x.get_extra_info('socket').setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        await asyncio.gather(air.carry(r,W),air.carry(R,w))
    s=await asyncio.start_server(line,'127.0.0.2',port);print('ready',flush=True);sky=asyncio.create_task(air.weather());loop=asyncio.get_running_loop()
    while words:=await loop.run_in_executor(None,sys.stdin.readline):air.say(words)
    s.close();sky.cancel()
if __name__=='__main__':
    try:asyncio.run(main(int(sys.argv[1]),int(sys.argv[2])))
    except KeyboardInterrupt:pass
