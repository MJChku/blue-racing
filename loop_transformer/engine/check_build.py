"""Build the C++ check harnesses against a fingerprinted snapshot."""
import hashlib
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def native_binary(exe,sources,sanitize,engine):
    physics=engine.parent/"physics"
    cache=exe.parent
    cache.mkdir(parents=True,exist_ok=True)
    flags=['-O1','-g1','-fno-omit-frame-pointer','-fsanitize=address,undefined'] if sanitize else ['-O3']
    linker=['-no-pie'] if sanitize and sys.platform.startswith('linux') else []
    compiler=shutil.which(os.environ.get('CXX','c++'))
    if compiler is None:raise RuntimeError('A C++17 compiler is required for native checks')
    flags=['-std=c++17','-pthread','-ffp-contract=off','-Wall','-Wextra','-Werror',*flags]
    if sys.platform=='darwin':flags.extend(['-arch',platform.machine()])
    fingerprint=hashlib.sha256(repr((compiler,Path(compiler).stat().st_mtime_ns,sys.platform,platform.machine(),flags,linker)).encode())
    fingerprint.update(subprocess.check_output([compiler,'--version']))
    headers=sorted(p for folder in (engine,physics) for p in folder.iterdir() if p.suffix in ('.hpp','.h','.def'))
    for source in headers:
        fingerprint.update(source.relative_to(engine.parent).as_posix().encode()+b'\0'+source.read_bytes())
    # The law executables and the full simulator link the identical law object.
    # The harnesses have their own main(). Publish finished objects atomically.
    objects=[]
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        temp=Path(tmp)
        for group in ('physics','engine','main'):
            files=sorted(src for src in sources if
                         ('main' if src.name.startswith(('test_','check_')) else src.parent.name)==group)
            if not files:continue
            key=fingerprint.copy()
            for src in files:
                key.update(src.name.encode()+b'\0'+src.read_bytes())
            obj=cache/(group+'-'+key.hexdigest()[:24]+'.o')
            if not obj.exists():
                unit=temp/'unit.cpp'
                unit.write_text(''.join(f'#include "{src.relative_to(engine.parent).as_posix()}"\n' for src in files))
                subprocess.run([compiler,*flags,'-I',str(engine.parent),'-c',str(unit),'-o',str(temp/'unit.o')],check=True)
                os.replace(temp/'unit.o',obj)
            objects.append(obj)
        binary_key=hashlib.sha256(repr([p.name for p in objects]).encode()).hexdigest()[:24]
        exe=exe.with_name(exe.name+'-'+binary_key)
        if not exe.exists():
            subprocess.run([compiler,*flags,*linker,*map(str,objects),'-o',str(temp/'test')],check=True)
            os.replace(temp/'test',exe)
    return exe
