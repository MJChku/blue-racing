"""Writable host storage. RACE_DATA_HOME selects a private installation-independent root."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile


def data_path(legacy, name):
    legacy = Path(legacy)
    override = os.environ.get('RACE_DATA_HOME')
    if override:
        return Path(override).expanduser() / name
    parent = legacy
    while not parent.exists():
        parent = parent.parent
    if os.access(parent, os.W_OK) and os.access(parent if parent.is_dir() else parent.parent, os.W_OK):
        return legacy
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'blue-racing'/name


def database_path(legacy):
    """Seed the writable database once, including committed SQLite WAL pages."""
    target = data_path(legacy, legacy.name)
    if target == legacy or target.exists() or not legacy.is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent)
    os.close(fd)
    try:
        with closing(sqlite3.connect(legacy.resolve().as_uri()+'?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(tmp)) as dst:
                src.backup(dst)
        try:
            os.link(tmp, target)
        except FileExistsError:
            pass
    finally:
        os.unlink(tmp)
    return target


def host_engine():
    """Import the native package with writable build storage on a read-only host.

    The standalone binding locates both sources and its cache beside __file__.
    Give it a private package directory with links to the installed sources.
    Its own compiler/ABI/source fingerprint still governs each library build.
    """
    import hashlib
    import importlib
    import shutil
    import sys
    source = Path(__file__).resolve().parent/'engine'
    legacy = source/'.cache/engine'
    target = data_path(legacy, 'engine')
    if target == legacy or 'engine' in sys.modules:
        return importlib.import_module('engine')
    binding = source/'__init__.py'
    inputs = sorted(p for p in source.iterdir() if p.suffix in ('.py','.h','.hpp','.cpp','.def') and p!=binding)
    # A relocated binding still needs the installed course and height tiles.
    course = [p for p in (source.parent/'circuit.py', source.parent/'race') if p.exists()]
    key = hashlib.sha256(str((str(source),[p.name for p in inputs],[p.name for p in course])).encode()+binding.read_bytes()).hexdigest()[:24]
    package = target/key
    if not package.is_dir():
        target.mkdir(parents=True,exist_ok=True,mode=0o700)
        with tempfile.TemporaryDirectory(dir=target) as tmp:
            stage=Path(tmp)/'package';engine=stage/'engine'
            engine.mkdir(parents=True)
            shutil.copyfile(binding,engine/binding.name)
            for path in inputs:(engine/path.name).symlink_to(path)
            (stage/'physics').symlink_to(source.parent/'physics',target_is_directory=True)
            for p in course:(stage/p.name).symlink_to(p,target_is_directory=p.is_dir())
            try:stage.rename(package)
            except OSError:
                if not package.is_dir():raise
    sys.path.insert(0,str(package))
    try:return importlib.import_module('engine')
    finally:sys.path.remove(str(package))
