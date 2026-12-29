"""Mac double-click entry point. Doing the port check never loads NumPy or MLX."""
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
URL = 'http://127.0.0.1:8081/'
OLD = 'An earlier game or another installation is running. Press Ctrl-C in its server terminal, wait for it to close, then double-click Race.command again.'
BUSY = 'Port 8081 did not answer as this game. Check for an old race terminal or run lsof -nP -iTCP:8081 -sTCP:LISTEN to identify the listener.'


def installation():
    """Identify the code on disk at startup, including uncommitted updates and the selected garage."""
    digest = hashlib.sha256(repr((str(ROOT), sys.prefix, os.environ.get('RACE_DATA_HOME'), sys.version)).encode())
    for directory, patterns in ((ROOT, ('*.py',)), (ROOT/'parts', ('*.py','*.json')),
                                (ROOT/'engine', ('*.cpp','*.h','*.hpp','*.def','*.py','*.json')),
                                (ROOT/'physics', ('*.cpp','*.hpp')), (ROOT, ('Makefile',)), (ROOT/'game', ('**/*.cpp','**/*.hpp')),
                                (ROOT/'race', ('*', 'assets/*', 'shop/*'))):
        for pattern in patterns:
            for path in sorted(directory.glob(pattern)):
                if path.is_file():
                    digest.update(path.relative_to(ROOT).as_posix().encode()+b'\0')
                    digest.update(path.read_bytes())
    return digest.hexdigest()[:20]


def existing(release):
    connection = http.client.HTTPConnection('127.0.0.1', 8081, timeout=2)
    try:
        connection.request('GET','/health')
        response = connection.getresponse()
        if response.status == 200:
            data=json.loads(response.read(4097))
            if isinstance(data,dict) and data.get('service')=='blue-racing':
                if data.get('release')==release:return True
                raise RuntimeError(OLD)
    except ConnectionRefusedError:
        return False
    except (OSError, http.client.HTTPException, ValueError):
        pass
    finally:
        connection.close()
    raise RuntimeError(BUSY)


def browser():
    import subprocess
    try:
        subprocess.run(['/usr/bin/open', URL],check=True)
    except (OSError,subprocess.CalledProcessError):
        print('Open '+URL+' in your browser.', flush=True)


def main():
    if sys.version_info<(3,10):raise RuntimeError('This game needs Python 3.10 or later. Use native Python 3.12 for the built-in driver.')
    release=installation()
    if existing(release):
        browser()
        return
    print('Starting Blue Racing. The first start after an update may compile the engine.',flush=True)
    try:
        from race_server import host
        host(release,browser)
    except ModuleNotFoundError as exc:
        if exc.name=='numpy':
            raise RuntimeError('NumPy is missing in '+sys.executable+'. See the host setup in README.md.') from exc
        raise
    except OSError as exc:
        if exc.errno==errno.EADDRINUSE:raise RuntimeError(BUSY) from exc
        raise


if __name__=='__main__':
    try:main()
    except RuntimeError as exc:sys.exit(str(exc))
