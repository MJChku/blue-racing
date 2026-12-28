"""First and second clicks, update detection, and simultaneous imports in a non-ASCII path."""
import ast
import errno
import http.client
import io
from types import SimpleNamespace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import race_launch as launch


class Launch(unittest.TestCase):
    def test_port(self):
        with patch.object(http.client,'HTTPConnection') as constructor:
            conn=constructor.return_value
            conn.request.side_effect=ConnectionRefusedError
            self.assertFalse(launch.existing('new'))
            conn.request.side_effect=None
            reply=conn.getresponse.return_value
            reply.status=200
            for data in ({'service':'blue-racing'},{'service':'blue-racing','release':'old'}):
                reply.read.return_value=json.dumps(data)
                with self.assertRaisesRegex(RuntimeError,'Ctrl-C'):launch.existing('new')
            reply.read.return_value='{"service":"blue-racing","release":"new"}'
            self.assertTrue(launch.existing('new'))
            reply.read.return_value='another service'
            with self.assertRaisesRegex(RuntimeError,'8081'):launch.existing('new')
            conn.request.side_effect=TimeoutError()
            with self.assertRaisesRegex(RuntimeError,'8081'):launch.existing('new')

    def test_host_bind_diagnostics(self):
        import race_server
        for error,expected in [(PermissionError(errno.EPERM, 'denied'),'127.0.0.1:8081'),
                               (OSError(errno.EADDRINUSE,'in use'),'Ctrl-C')]:
            with self.subTest(error=error),patch.object(race_server,'ThreadingHTTPServer',side_effect=error):
                with self.assertRaisesRegex(RuntimeError,expected):race_server.host('test')

    def test_update(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(launch,'ROOT',Path(tmp)):
            js=launch.ROOT/'race/race.js'
            js.parent.mkdir()
            js.write_text('1')
            old=launch.installation()
            js.write_text('2')
            self.assertNotEqual(old,launch.installation())

    def test_updated_page(self):
        from race_server import Console
        def get(path):
            h=object.__new__(Console)
            h.path=path;h.server=SimpleNamespace(release='abc',server_port=8081)
            h.headers={'Host':'127.0.0.1:8081'};h.request_version='HTTP/1.1'
            h.wfile=io.BytesIO();h.log_request=lambda *args:None
            h.do_GET()
            return h.wfile.getvalue().split(b'\r\n\r\n',1)
        headers,page=get('/')
        self.assertIn(b'no-store',headers)
        self.assertIn(b'<base href="/build/abc/">',page)
        self.assertEqual(get('/build/abc/assets/saira.woff2')[1],get('/assets/saira.woff2')[1])
        self.assertIn(b'404',get('/build/old/assets/saira.woff2')[0])

    def test_existing_venv(self):
        with tempfile.TemporaryDirectory(prefix='Blue départ ') as tmp:
            root=Path(tmp)
            command=root/'Race.command'
            shutil.copy2(Path(__file__).with_name(command.name),command)
            python=root/'.venv/bin/python'
            python.parent.mkdir(parents=True)
            failed=subprocess.run([command],capture_output=True,text=True)
            self.assertNotEqual(failed.returncode,0)
            self.assertIn('existing .venv',failed.stderr)
            python.write_text('#!/bin/sh\npwd\necho "$@"\n')
            python.chmod(0o700)
            selected=subprocess.check_output([command],text=True)
            self.assertEqual(selected.splitlines(),[str(root.resolve()),'-B race_launch.py'])

    def test_supported_syntax(self):
        for minor in (10,11,12,13):
            for p in Path(__file__).resolve().parent.glob('*.py'):
                if not p.name.startswith('test_'):
                    ast.parse(p.read_text(),filename=str(p),feature_version=(3,min(minor,sys.version_info.minor)))

    def test_parallel_native_import(self):
        game=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='Blue départ ') as tmp:
            root=Path(tmp)
            shutil.copytree(game/'engine',root/'engine',ignore=shutil.ignore_patterns('.cache','__pycache__'))
            (root/'physics').symlink_to(game/'physics',target_is_directory=True)
            counter=root/'invocations'
            compiler=root/'C++ compiler'
            compiler.write_text('#!/bin/sh\nif [ "$1" != --version ]; then echo compile >> "$COUNT"; fi\nexec "$REAL_CXX" "$@"\n')
            compiler.chmod(0o700)
            env=dict(os.environ,CXX=str(compiler),COUNT=str(counter),REAL_CXX=shutil.which(os.environ.get('CXX','c++')),OPENBLAS_NUM_THREADS='1')
            probe="""import engine,numpy as np
from engine.reference import reference
raw=np.frombuffer(bytearray(8*engine.size(engine.SPEC)+1),offset=1,dtype='float64')
raw[:]=engine.pack(reference())
assert engine.pack(raw).flags.aligned
w=engine.World(); assert w.car_add(raw)==0
print(engine._lib._name)
"""
            processes=[subprocess.Popen([sys.executable,'-B','-c',probe],cwd=root,env=env,
                                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
            try:
                results=[p.communicate(timeout=300) for p in processes]
                self.assertTrue(all(p.returncode==0 for p in processes),results)
                self.assertEqual(results[0][0],results[1][0])
                self.assertEqual(counter.read_text().splitlines(),['compile'])
            finally:
                for p in processes:
                    if p.poll() is None:p.kill()
                    p.wait()


if __name__=='__main__':unittest.main()
