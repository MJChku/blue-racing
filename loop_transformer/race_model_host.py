"""One lazy Metal process. The room clock has its own interpreter and never waits for inference."""
import multiprocessing
import os
import signal
from threading import Lock

MODES = ["Balanced", "Push", "Save fuel", "Slow down", "Protect tyres"]
FIELDS = ("speed","fuel","remaining","life","temp","stress","lap","laps","range","grip","tyreLaps")


def load():
    import mlx.core as mx
    if not mx.metal.is_available():
        raise RuntimeError('Metal is unavailable to this Python. Use a native arm64 Python on Apple Silicon.')
    from race_inference import LiveDriver
    mx.set_cache_limit(64*1024*1024)
    return LiveDriver()


def worker(incoming,outgoing,factory):
    # A busy tokenizer must yield CPU time to the race and the browser.
    signal.signal(signal.SIGINT,signal.SIG_IGN)  # the server coordinates Ctrl-C
    if hasattr(os,'nice'):os.nice(1)
    os.environ['VECLIB_MAXIMUM_THREADS']='1'
    os.environ['OPENBLAS_NUM_THREADS']='1'
    send=outgoing.send
    try:
        model=factory()
        send(('ready',(model.id,model.version,model.racer.prefix_bytes)))
        while True:
            op,args=incoming.recv()
            try:
                if op=='decide':
                    data,learning=args
                    result=model.decide(data,lambda mode:send(('mode',mode)),
                                        lambda turn:send(('turn',turn)),learning)
                elif op=='encode':
                    result=model.encode(*args)
                elif op=='generate':
                    for token in model.generate(*args):send(('token',model.token_bytes(token)))
                    result=None
                else:raise ValueError('Unknown model operation')
                send(('done',result))
            except Exception as exc:
                send(('invalid' if isinstance(exc,ValueError) else 'error',str(exc)))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as exc:
        send(('error',str(exc)))
    finally:
        incoming.close()
        outgoing.close()


class ModelHost:
    def __init__(self,factory=load,stopping=None):
        ctx=multiprocessing.get_context('spawn')
        incoming,self.commands=ctx.Pipe(duplex=False)
        self.answers,outgoing=ctx.Pipe(duplex=False)
        self.lock=Lock()
        self.process=ctx.Process(target=worker,args=(incoming,outgoing,factory),daemon=True,name='race-model')
        try:
            self.process.start()
        finally:
            incoming.close()
            outgoing.close()
        try:
            while stopping is not None and not self.answers.poll(.2):
                if stopping.is_set():raise RuntimeError('Server closing')
            kind,info=self.receive()
            if kind!='ready':raise RuntimeError(info)
            self.id,self.version,self.prefix_bytes=info
        except BaseException:
            self.close()
            raise

    def receive(self):
        try:return self.answers.recv()
        except (EOFError,OSError) as exc:
            raise RuntimeError('The local model stopped. Check available memory and restart the server.') from exc

    def exchange(self,op,args):
        with self.lock:
            try:self.commands.send((op,args))
            except (BrokenPipeError,OSError) as exc:raise RuntimeError('The local model is unavailable. Restart the server.') from exc
            ended=False
            try:
                while True:
                    kind,value=self.receive()
                    ended=kind in ('done','invalid','error')
                    if kind=='invalid':raise ValueError(value)
                    if kind=='error':raise RuntimeError(value)
                    yield kind,value
                    if ended:return
            finally:
                # A disconnected stream or superseded control can leave replies in the pipe.
                # Consume this request to its boundary before admitting another client.
                while not ended and self.process.is_alive():
                    kind,_=self.receive()
                    ended=kind in ('done','invalid','error')

    def decide(self,data,apply_strategy,apply_turn,learning):
        from contextlib import closing
        with closing(self.exchange('decide',(data,learning))) as replies:
            for kind,value in replies:
                if kind=='mode':apply_strategy(value)
                elif kind=='turn':apply_turn(value)
                else:return value

    def encode(self,messages):
        return list(self.exchange('encode',(messages,)))[0][1]

    def generate(self,*args):
        from contextlib import closing
        with closing(self.exchange('generate',args)) as replies:
            for kind,value in replies:
                if kind=='token':yield value

    @staticmethod
    def token_bytes(token):
        return token

    def close(self):
        self.commands.close()
        self.process.join(timeout=1)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join()
        self.answers.close()
