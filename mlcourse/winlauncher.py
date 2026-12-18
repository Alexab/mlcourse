"""Shared Windows launcher for Setup, checkout and plain wheel installs."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile

SHARED = Path(__file__).resolve().parent / 'windows'


def compile_app(target, files, resources=()):
    compiler = Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    args = [compiler, '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001',
            '/r:System.Web.Extensions.dll', '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll',
            '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/win32manifest:'+str(SHARED/'app.manifest'),
            '/win32icon:'+str(SHARED/'app.ico'), '/resource:'+str(SHARED/'app.ico')+',app.ico', '/out:'+str(target)]
    for path, name in resources:
        args.append('/resource:'+str(path)+','+name)
    proc=subprocess.run([*args,'/utf8output',*files],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.stdout:
        print(proc.stdout.decode('utf-8','replace'),flush=True)
    proc.check_returncode()


def managed():
    exe = Path(sys.executable).absolute()
    for parent in list(exe.parents)[:5]:
        meta = parent/'install.json'
        if meta.is_file() and (parent/'launcher.exe').is_file():
            try:
                record=json.loads(meta.read_text(encoding='utf-8-sig'))
                if record['product']=='MLCourse' and exe==Path(record['python_exe']):
                    return parent/'launcher.exe', record.get('user_dir')
            except (OSError,ValueError,TypeError,KeyError):
                continue
    return None, None


def local_launcher():
    # Build once per source revision. Standard .NET Framework is sufficient.
    digest=hashlib.sha256()
    for path in sorted(SHARED.glob('*')):
        if path.is_file():
            digest.update(path.read_bytes())
    folder=Path(os.environ['LOCALAPPDATA'])/'MLCourse'/'launchers'/digest.hexdigest()[:16]
    folder.mkdir(exist_ok=True,parents=True)
    target=folder/'launcher.exe'
    if not target.is_file():
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            binary=Path(temp)/target.name
            compile_app(binary,sorted(SHARED.glob('*.cs')))
            try:
                binary.rename(target)
            except FileExistsError:
                pass  # Concurrent first launch.
    return target


def launch(home,fragment,installed):
    args=([installed,'learn'] if installed else
          [local_launcher(),'source',sys.executable,SHARED.parents[1]])
    subprocess.Popen([*args,str(home.resolve()),fragment],close_fds=True,
                     creationflags=subprocess.CREATE_NO_WINDOW)
