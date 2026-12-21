"""Render the production WinForms pages and tray menu without opening UI on the desktop."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import json

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from mlcourse import __version__
out=root/'artifacts'
exe=out/'WizardSmoke.exe'
compiler=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
subprocess.run([compiler,'/target:exe','/nologo','/codepage:65001','/out:'+str(exe),
                root/'installer/tests/WizardSmoke.cs'],check=True)
setup=root/'dist'/f'MLCourse-{__version__}-Offline-x64.exe'
def run(*args):
    p=subprocess.run([exe,setup,*args],timeout=200,creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
    print(p.stdout.decode('utf-8-sig',errors='replace'))
    if p.returncode:
        print(p.stderr.decode('utf-8',errors='replace'))
        p.check_returncode()


if '--upgrade' in sys.argv:
    with tempfile.TemporaryDirectory(dir=out,prefix='Мастер ') as scratch:
        temp=Path(scratch)
        app=temp/'Курс'
        profile=temp/'Студент'
        old=setup
        subprocess.run([old,'/quiet','/local-links',f'/target:{app}'],timeout=160,
                       creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        previous=Path((app/'MLCourse-current.txt').read_text(encoding='utf-8-sig'))
        python=previous/'python/python.exe'
        subprocess.run([python,'-I','-c','from mlcourse.storage import Store; import sys; s=Store(sys.argv[1]); '
                        'a=s.attempt("07.04");s.workfile(a);s.update(a,phase=3,note="saved before upgrade")',
                        profile],check=True)
        db=profile/'progress/learn-v6.sqlite'
        project=next(profile.rglob('main.py'))
        original=db.read_bytes(),project.read_bytes()
        run(app,temp,profile)
        record=json.loads((app/'install.json').read_text(encoding='utf-8'))
        assert Path(record['user_dir'])==profile and not record['registered_arp']
        assert len(record['shortcuts'])==7 and all(Path(link).is_relative_to(temp) for link in record['shortcuts'])
        assert Path(record['runtime_dir'])!=previous and python.is_file()
        assert (db.read_bytes(),project.read_bytes())==original
        print('MLCourse reinstall: files preserved, 6 local menu links and 1 desktop link')
else:
    run(out/'MLCourse Класс № 3 Offline',out)
