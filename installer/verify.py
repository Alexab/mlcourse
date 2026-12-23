"""Verify a pip installation with --package, or install Windows editions in isolation."""
from pathlib import Path
import urllib.request
import subprocess
import sys
import os
import json
import re
import time
import tempfile
import hashlib
import shutil

BASE=Path(__file__).resolve().parents[1]
OUT=BASE/'dist'


def verify(variant):
    sys.path.insert(0,str(BASE))
    from mlcourse import __version__
    installer=OUT/f'MLCourse-{__version__}-{variant}-x64.exe'
    target=BASE/'artifacts'/('MLCourse Класс № 3 '+variant)
    t=time.monotonic()
    profile=target/'Личный профиль'
    previous=(target/'MLCourse-current.txt')
    if previous.is_file():
        last=Path(previous.read_text(encoding='utf-8-sig'))
        versions=list((profile/'projects').rglob('main.py'))
        originals={p:p.read_bytes() for p in versions}
    with installer.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    print(variant,sha,flush=True)
    env=dict(os.environ,PYTHONUTF8='1')
    logfile=BASE/'artifacts'/('setup-'+variant+'.log')
    # Exercise the actual entry point with the Internet-zone mark browsers set.
    # A local build or loading the form via reflection misses startup failures.
    logfile.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='download-',dir=logfile.parent) as tmp:
        download=Path(tmp)/installer.name
        shutil.copyfile(installer,download)
        zone=Path(str(download)+':Zone.Identifier')
        zone.write_bytes(b'[ZoneTransfer]\r\nZoneId=3\r\n')
        rc=subprocess.run([download,'/log='+str(logfile),'/quiet','/local-links',f'/target:{target}'],
                          creationflags=subprocess.CREATE_NO_WINDOW,env=env,timeout=600).returncode
        if rc!=0:
            details=logfile.read_text(encoding='utf-8-sig')[-2200:] if logfile.exists() else 'No setup log'
            raise RuntimeError(f'Exit {rc} (0x{rc & 0xffffffff:08x}) {details}')
        assert b'ZoneId=3' in zone.read_bytes()
    folder=Path((target/'MLCourse-current.txt').read_text(encoding='utf-8-sig'))
    if 'last' in locals():
        assert folder!=last and (last/'python'/'python.exe').is_file()
        assert originals and all(p.read_bytes()==s for p,s in originals.items())
        print('Previous installation and student project files unchanged',flush=True)
    record=json.loads((target/'install.json').read_text(encoding='utf-8-sig'))
    assert record['product']=='MLCourse' and Path(record['runtime_dir'])==folder
    assert not record['registered_arp'] and len(record['shortcuts'])==6
    assert all(Path(p).parent==folder/'Меню' and Path(p).is_file() for p in record['shortcuts'])
    assert (target/'launcher.exe').is_file() and (target/'mlcourse.ico').is_file()
    py=folder/'python'/'python.exe'
    wheel=f'mlcourse-{__version__}-py3-none-any.whl'
    assert (folder/wheel).read_bytes()==(OUT/wheel).read_bytes()
    import zipfile
    from installer.build import validate_course
    with zipfile.ZipFile(folder/wheel) as z:validate_course(z)
    subprocess.run([py,'-I','-m','pip','--version'],cwd=folder,check=True)
    print('setup',round(time.monotonic()-t,1),folder,flush=True)
    verify_package(py,folder,target)


def verify_package(py,folder,target):
    # Isolated mode and an independent working directory rule out source-tree imports.
    env=dict(os.environ,PYTHONUTF8='1')
    run=[py,'-I','-X','utf8','-m','mlcourse']
    subprocess.run([py,'-I','-m','pip','check'],cwd=folder,check=True)
    version=subprocess.check_output([py,'-I','-c',
        "from importlib.metadata import version; print(version('mlcourse'))"],
        cwd=folder,text=True).strip()
    cli=subprocess.check_output(run+['--version'],cwd=folder,env=env,text=True).strip()
    assert cli==f'mlcourse {version}',cli
    print(cli,flush=True)
    subprocess.run(run+['doctor'],cwd=folder,env=env,check=True)
    args=run+['ui','--no-browser','--home',str(target/'Личный профиль')]
    with subprocess.Popen(args,cwd=folder,env=env,stdout=subprocess.PIPE,encoding='utf-8') as app:
        try:
            url=app.stdout.readline().strip().split('#')[0]
            print(url,flush=True)
            index=urllib.request.urlopen(url).read().decode()
            session=re.search('name="session" content="([^"]+)',index)[1]
            def api(op,**b):
                req=urllib.request.Request(url+'api/'+op,json.dumps(b).encode(),{'X-MLCourse':session})
                return json.load(urllib.request.urlopen(req,timeout=40))
            items=api('course')['units']
            from mlcourse.courseware import UNITS
            assert [u['id'] for u in items]==list(UNITS)
            assert api('case',name='iot',kind='forest')['metrics']['Контроль']==.56
            assert api('case',name='meter',kind='qda')['lowRank']
            for u in items:
                z=api('scene',unit=u['id'],state={'seed':42,'t':3})
                assert z['formula']
            opened=api('open',unit='00.04')
            assert len(opened['prep']['exercises'])==3
            b=dict(unit='00.04',aid=opened['attempt']['id'],slot=opened['prep']['slot'])
            j=api('run',**b,hash=opened['source']['hash'],example=True)
            while j['status']=='running':
                time.sleep(.2)
                j=api('job',job=j['id'],**b)
            assert j['status']=='ok',j
            print(len(items),'scenes, Python:',j['output'][-90:])
            api('shutdown')
            assert app.wait(timeout=12)==0
        finally:
            if app.poll() is None:app.terminate()


if __name__=='__main__':
    if sys.argv[1:]==['--package']:
        with tempfile.TemporaryDirectory() as d:
            verify_package(sys.executable,Path(d),Path(d))
    else:
        for name in sys.argv[1:] or ['Offline','Lite']:verify(name)
