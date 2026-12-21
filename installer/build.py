"""Build the two Windows x64 variants from the same pure Python wheel."""
from pathlib import Path
import argparse
import hashlib
import json
from email.parser import BytesParser
import subprocess
import sys
import tarfile
import shutil
import tempfile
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


def package_files():
    return {p.relative_to(ROOT).as_posix():p for p in (ROOT/'mlcourse').rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('.')
            and p.suffix not in ('.pyc','.pyo')}


def validate_course(archive):
    expected=package_files()
    paths=[k for k in archive.namelist() if k.startswith('mlcourse/')]
    if len(paths)!=len(set(paths)) or set(paths)!=expected.keys():
        raise ValueError(f'Unexpected package inventory: {sorted(set(paths)^expected.keys())}')
    for name,p in expected.items():
        if archive.read(name)!=p.read_bytes():
            raise ValueError(f'Course file mismatch: {name}')


def course_wheel(path=None):
    """Build locally or reuse an explicit file from the same package release."""
    sys.path.insert(0,str(ROOT))
    from mlcourse import __version__
    name=f'mlcourse-{__version__}-py3-none-any.whl'
    if path is None:
        OUT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='mlcourse-build-') as tmp:
            src=Path(tmp)
            for key,source in package_files().items():
                (src/key).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,src/key)
            for key in ('pyproject.toml','README.md','MANIFEST.in','THIRD_PARTY_NOTICES.md'):
                shutil.copyfile(ROOT/key,src/key)
            subprocess.run([sys.executable,'-m','build','--wheel','--no-isolation'],cwd=src,check=True)
            with zipfile.ZipFile(src/'dist'/name) as z:validate_course(z)
            shutil.copyfile(src/'dist'/name,OUT/name)
        path=OUT/name
    path=path.resolve(strict=True)
    if path.name!=name:
        raise ValueError(f'Expected local wheel {name}')
    with zipfile.ZipFile(path) as archive:
        validate_course(archive)
        if any(not entry.startswith(('mlcourse/',f'mlcourse-{__version__}.dist-info/')) for entry in archive.namelist()):
            raise ValueError('Unexpected wheel contents. Use a clean build directory.')
        info=BytesParser().parsebytes(archive.read(f'mlcourse-{__version__}.dist-info/METADATA'))
        if info['Name']!='mlcourse' or info['Version']!=__version__:
            raise ValueError('Course wheel metadata mismatch')
        for asset in ('course/catalog.toml','ui/index.html','data/manifest.json','windows/Launcher.cs'):
            archive.getinfo('mlcourse/'+asset)
    target=OUT/name
    if path!=target:
        shutil.copyfile(path,target)
    return target,__version__


def published_wheel():
    """Fetch exactly the universal wheel shipped for this checkout, never a newer release."""
    sys.path.insert(0,str(ROOT))
    from mlcourse import __version__
    name=f'mlcourse-{__version__}-py3-none-any.whl'
    with urllib.request.urlopen(f'https://pypi.org/pypi/mlcourse/{__version__}/json',timeout=30) as response:
        release=json.load(response)
    files=[f for f in release['urls'] if f['filename']==name and f['packagetype']=='bdist_wheel'
           and not f.get('yanked')]
    if len(files)!=1 or not files[0]['url'].startswith('https://files.pythonhosted.org/packages/'):
        raise ValueError(f'No unique active wheel for {name} on PyPI')
    file=files[0]
    with tempfile.TemporaryDirectory(prefix='mlcourse-pypi-') as tmp:
        path=Path(tmp)/name
        with urllib.request.urlopen(file['url'],timeout=90) as response, path.open('wb') as stream:
            shutil.copyfileobj(response,stream)
        if digest(path)!=file['digests']['sha256']:
            raise ValueError('PyPI wheel checksum mismatch')
        print('PyPI',name,file['digests']['sha256'])
        return course_wheel(path)


def build(path=None, *, local=False):
    if sys.version_info[:2]!=(3,13) or sys.platform!='win32':raise SystemExit('Required: Windows x64, Python 3.13')
    CACHE.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    wheel,version=course_wheel(path) if path is not None or local else published_wheel()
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
    attributes=(f'[assembly: System.Reflection.AssemblyVersion("{version}.0")]\n'
                f'[assembly: System.Reflection.AssemblyFileVersion("{version}.0")]\n'
                f'[assembly: System.Reflection.AssemblyInformationalVersion("{version}")]\n')
    version_src.write_text(attributes+'namespace MLCourse.Setup { static class BuildVersion { public const string Text="'
        +version+'", Python="'+NAME.split('-')[1].split('+')[0]+'"; } }',encoding='utf8')
    setup_sources=[p for p in shared if p.name not in ('Launcher.cs','DpiBootstrap.cs')]+sorted((SRC/'windows').glob('*.cs'))+[version_src]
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
    source=parser.add_mutually_exclusive_group()
    source.add_argument('--wheel',type=Path,help='Use an explicit wheel instead of the release from PyPI')
    source.add_argument('--local',action='store_true',help='Build from unpublished sources instead of PyPI')
    args=parser.parse_args()
    build(args.wheel,local=args.local)
