"""Build the two Windows x64 variants from the same pure Python wheel."""
from pathlib import Path
import argparse
import hashlib
from email.parser import BytesParser
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'.installer-cache'
OUT=ROOT/'dist'
SRC=ROOT/'installer'
LOCK=SRC/'requirements-win313.lock'
NAME='cpython-3.13.18+20261201-x86_64-pc-windows-msvc-install_only.tar.gz'
URL='https://github.com/astral-sh/python-build-standalone/releases/download/20261201/'+NAME.replace('+','%2B')
SHA='f8d22ea1ca7274e0f48910911c0082b5b0562b1dd254d1aafa56887a2b4eee10'


def digest(path):
    with open(path,'rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def course_wheel(path=None):
    """Build locally or reuse an explicit file from the same package release."""
    sys.path.insert(0,str(ROOT))
    from mlcourse import __version__
    name=f'mlcourse-{__version__}-py3-none-any.whl'
    if path is None:
        subprocess.run([sys.executable,'-m','build','--wheel','--no-isolation'],cwd=ROOT,check=True)
        path=OUT/name
    path=path.resolve(strict=True)
    if path.name!=name:
        raise ValueError(f'Expected local wheel {name}')
    with zipfile.ZipFile(path) as archive:
        if any(not entry.startswith(('mlcourse/',f'mlcourse-{__version__}.dist-info/')) for entry in archive.namelist()):
            raise ValueError('Unexpected wheel contents. Use a clean build directory.')
        info=BytesParser().parsebytes(archive.read(f'mlcourse-{__version__}.dist-info/METADATA'))
        if info['Name']!='mlcourse' or info['Version']!=__version__:
            raise ValueError('Course wheel metadata mismatch')
        for asset in ('course/catalog.toml','ui/index.html','data/manifest.json','windows/Launcher.cs'):
            archive.getinfo('mlcourse/'+asset)
    target=OUT/name
    if path!=target:
        import shutil
        shutil.copyfile(path,target)
    return target,__version__


def build(path=None):
    if sys.version_info[:2]!=(3,13) or sys.platform!='win32':raise SystemExit('Required: Windows x64, Python 3.13')
    CACHE.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    wheel,version=course_wheel(path)
    runtime=CACHE/NAME
    if not runtime.exists():urllib.request.urlretrieve(URL,runtime)
    if digest(runtime)!=SHA:raise ValueError('Runtime checksum')
    wheels=CACHE/'wheels'
    hashes={l.split('sha256:')[-1] for l in LOCK.read_text().splitlines() if l}
    def selected():return [p for p in wheels.glob('*.whl') if digest(p) in hashes]
    if len(selected())!=len(hashes):
        subprocess.run([sys.executable,'-m','pip','download','--dest',wheels,'--require-hashes','--only-binary=:all:','-r',LOCK],check=True)
    deps=selected()
    if len(deps)!=len(hashes):raise ValueError('Dependencies checksum')
    result=[wheel]
    from mlcourse.winlauncher import SHARED,compile_app
    shared=sorted(SHARED.glob("*.cs"))
    launcher=CACHE/'launcher.exe'
    compile_app(launcher,shared)
    version_src=CACHE/'BuildVersion.cs'
    version_src.write_text('namespace MLCourse.Setup { static class BuildVersion { public const string Text="'
        +version+'", Python="'+NAME.split('-')[1].split('+')[0]+'"; } }',encoding='utf8')
    setup_sources=[p for p in shared if p.name!='Launcher.cs']+sorted((SRC/'windows').glob('*.cs'))+[version_src]
    payload=CACHE/'Payload.zip'
    with tarfile.open(runtime) as tar,zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for member in tar:
            if not member.isfile() or member.name.endswith('.pdb'):continue
            if not member.name.startswith('python/') or '..' in Path(member.name).parts:raise ValueError(member.name)
            with tar.extractfile(member) as f:z.writestr(member.name,f.read())
        z.write(launcher,'launcher.exe')
        z.write(SHARED/'app.ico','mlcourse.ico')
        z.writestr('wheels.sha256',''.join(f'{digest(dep)}  {dep.name}\n' for dep in sorted(deps)))
        z.write(LOCK,'requirements.lock')
        z.write(wheel,wheel.name)
        for doc in ('README.md','THIRD_PARTY_NOTICES.md','docs/TEACHER.md','docs/PILOT.md','docs/PRACTICE_METHODS.ru.md'):
            z.write(ROOT/doc,doc)
    for variant in ('Lite','Offline'):
        setup=OUT/f'MLCourse-{version}-{variant}-x64.exe'
        if variant=='Offline':
            with zipfile.ZipFile(payload,'a') as z:
                for dependency in deps:z.write(dependency,'wheels/'+dependency.name)
        resources=[(payload,'Payload')]
        if variant=='Lite':resources.append((LOCK,'Lite'))
        compile_app(setup,setup_sources,resources)
        result.append(setup)
    (OUT/'SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in result),encoding='ascii')
    for p in result:print(p.name,p.stat().st_size)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wheel',type=Path,help='Existing local mlcourse wheel')
    build(parser.parse_args().wheel)
