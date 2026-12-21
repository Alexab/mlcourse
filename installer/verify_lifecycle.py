"""Run from the repo on Windows. Do not touch the user's Start menu or registration."""
import hashlib
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mlcourse import __version__


def verify():
    artifacts=ROOT/'artifacts'
    artifacts.mkdir(exist_ok=True)
    kit=ROOT/'dist'/f'MLCourse-{__version__}-Offline-x64.exe'
    with tempfile.TemporaryDirectory(prefix='Тест ',dir=artifacts) as tmp:
        base=Path(tmp)
        app=base/'Программа'
        profile=base/'Данные'
        report=base/'test.log'
        def setup(*extra,ok=True):
            cmd=[kit,'/quiet','/local-links',f'/dir={app}',f'/log={report}',*extra]
            rc=subprocess.run(cmd,creationflags=subprocess.CREATE_NO_WINDOW,timeout=300).returncode
            assert (rc==0)==ok,(rc,report.read_text(encoding='utf-8-sig')[-1600:])
            print(extra,rc,flush=True)
        def record():
            data=json.loads((app/'install.json').read_text(encoding='utf-8'))
            assert Path(data['user_dir'])==profile
            assert not data['registered_arp']
            assert Path(data['runtime_dir'])==Path((app/'MLCourse-current.txt').read_text(encoding='utf-8-sig'))
            assert all(Path(s).is_relative_to(app) and Path(s).is_file() for s in data['shortcuts'])
            return data
        def snapshot():
            d=record()
            names=['MLCourse-current.txt','install.json','launcher.exe','mlcourse.ico',*d['shortcuts']]
            return [(name,hashlib.sha256((app/name).read_bytes()).digest()) for name in names]
        setup('/action=repair',ok=False)
        assert not app.exists()
        setup('/mode=existing','/python='+sys.executable,'/user='+str(profile),'/desktop=1')
        first=record()
        assert first['python_mode']=='existing' and len(first['shortcuts'])==8
        python=Path(first['python_exe'])
        assert python.is_relative_to(app) and 'venv' in python.parts
        subprocess.run([python,'-I','-c','from mlcourse.storage import Store; import sys; s=Store(sys.argv[1]); '
                        'a=s.attempt("00.01"); s.workfile(a); s.update(a,note="test version",phase=3)',profile],check=True)
        db=profile/'progress/learn-v6.sqlite'
        project=next(profile.rglob('main.py'))
        original=db.read_bytes(),project.read_bytes()
        files=snapshot()
        setup('/action=repair','/mode=own',ok=False)
        setup('/action=modify','/user='+str(app/'Учебные данные'),ok=False)
        assert snapshot()==files
        setup('/action=repair')
        repaired=record()
        assert repaired['install_id']==first['install_id'] and repaired['runtime_dir']!=first['runtime_dir']
        assert repaired['python_mode']=='existing' and python.exists()
        setup('/action=modify','/mode=own','/desktop=0')
        current=record()
        assert len(current['shortcuts'])==6 and current['python_mode']=='own'
        assert (db.read_bytes(),project.read_bytes())==original
        unrelated=app/'другие данные.txt'
        unrelated.write_bytes(b'keep')
        if '--uninstaller' in sys.argv:
            subprocess.run([app/'uninstall.exe','/quiet'],cwd=base,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=90)
            for _ in range(300):
                if not (app/'install.json').exists():break
                time.sleep(.1)
        else:
            setup('/action=uninstall')
        assert unrelated.read_bytes()==b'keep' and not (app/'launcher.exe').exists()
        assert not list(app.glob('app-*')) and not (app/'install.json').exists()
        assert (db.read_bytes(),project.read_bytes())==original
        print('Lifecycle OK: venv, repair, modify, uninstall, previous runtime, profile and unrelated files')


if __name__=='__main__':verify()
