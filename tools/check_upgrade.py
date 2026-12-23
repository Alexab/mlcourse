"""Verify an upgrade against a checkout supplied by the tester, never a learner's home."""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def seed(home):
    # Executed under the old interpreter import path, before importing the current package.
    from mlcourse.courseware import UNITS, revision
    from mlcourse.storage import Store
    db = Store(home)
    db.profile(name='Synthetic upgrade')
    for k in ('00.01', '00.02', '01.01', 'P.01'):
        row = db.attempt(k)
        db.update(row, phase=0 if k == '00.02' else 3, note='draft '+k,
                  answers={'summary': {'dataset':'old', 'value':0}} if k=='P.01' else {'0':'0'})
        db.workfile(row).write_text('print("'+k+'")\n', encoding='utf8')
    db.pin('01.01','Synthetic',{'metrics':{'score':0},'state':{'seed':0,'t':0,'params':{}}})
    db.record_case('compare', 'robot2', 'tree', 'random', {'depth': 3}, {'score':0})
    before={'versions':{k:revision(k) for k in UNITS},'report':db.report(True)}
    (home/'before.json').write_text(json.dumps(before),encoding='utf8')


def verify(old):
    from mlcourse.courseware import UNITS, revision
    from mlcourse.storage import Store
    assert (old/'mlcourse'/'storage.py').is_file(), old
    with tempfile.TemporaryDirectory() as tmp:
        original=Path(tmp)/'original'
        original.mkdir()
        subprocess.run([sys.executable,'-I',str(Path(__file__).resolve()),'--seed',str(original),
                        '--old',str(old.resolve())],check=True)
        before=json.loads((original/'before.json').read_text(encoding='utf8'))
        changed={k for k in UNITS if revision(k)!=before['versions'][k]}
        assert changed=={k for k in UNITS if k.startswith('00.')}, changed
        home=Path(tmp)/'copy'
        shutil.copytree(original,home)
        # A writer interrupted before commit must leave the previous schema readable.
        with sqlite3.connect(home/'progress'/'learn-v6.sqlite') as conn:
            conn.execute('BEGIN IMMEDIATE')
            conn.execute('UPDATE attempts SET note="interrupted"')
            conn.rollback()
        conn.close()
        db=Store(home)
        assert list((home/'backups').glob('before-*.sqlite'))
        prev=before['report']
        after=db.report(True)
        assert prev['profile']==after['profile']
        assert prev['caseRuns']==after['caseRuns']
        assert prev['pins']==after['pins']
        assert len(prev['attempts'])==len(after['attempts'])
        for a,b in zip(prev['attempts'],after['attempts']):
            assert all(a.get(f)==b.get(f) for f in ('id','unit','created','phase','revision','answers','note','code')),a['unit']
            assert bool(b['archived']) == (a['unit'] in changed)
        for key in ('00.01','00.02'):
            assert db.progress()[key]==-1
            db.attempt(key)
        assert db.progress()['01.01']==db.progress()['P.01']==3
        reopened=Store(home)
        assert db.report(True)['attempts']==reopened.report(True)['attempts']
        for p in (original/'projects').rglob('main.py'):
            assert p.read_bytes()==(home/p.relative_to(original)).read_bytes()
        print(f'Checked {len(UNITS)} revisions. Changed only {sorted(changed)}. Profiles, attempts, files, legacy lab, model and comparison retained.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--old',type=Path,required=True)
    parser.add_argument('--seed',type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.seed:
        sys.path.insert(0,str(args.old))
        seed(args.seed)
    else:
        verify(args.old)
