from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from .courseware import UNITS, revision, code, questions
from .state_lock import StateLock


def fingerprint(s):
    return hashlib.sha256(s.encode('utf8')).hexdigest()


class Store:
    def __init__(self,home, journal=None):
        self.journal=journal
        self.home=Path(home).resolve()
        for d in ['progress','projects','experiments','results','reports','backups']:
            (self.home/d).mkdir(parents=True,exist_ok=True)
        self.lock=StateLock(self.home/'progress'/'state.lock')
        self.file=self.home/'progress'/'learn-v6.sqlite'
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY, unit TEXT, revision TEXT, seed INTEGER,
                created INTEGER, state TEXT DEFAULT '{}', answers TEXT DEFAULT '{}',
                hints TEXT DEFAULT '{}', note TEXT DEFAULT '', phase INTEGER DEFAULT 0,
                job TEXT DEFAULT '', active INTEGER DEFAULT 1);
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY, unit TEXT, created INTEGER, label TEXT, state TEXT, metrics TEXT);
            CREATE TABLE IF NOT EXISTS events (
                created INTEGER, unit TEXT, action TEXT, duration REAL);
            PRAGMA user_version=1;
            """)

    @contextmanager
    def db(self):
        with self.lock:
            con=sqlite3.connect(self.file,timeout=10)
            con.row_factory=sqlite3.Row
            try:
                with con:yield con
            finally:con.close()

    def attempt(self,key,new=False):
        assert key in UNITS
        rev=revision(key)
        with self.db() as db:
            r=db.execute('SELECT * FROM attempts WHERE unit=? AND active=1 ORDER BY id DESC LIMIT 1',(key,)).fetchone()
            if new or not r or r['revision']!=rev:
                seed=secrets.randbelow(2**30)
                if r and UNITS[key]['route']=='core':
                    old=questions(key,r['seed'])
                    for delta in range(128):
                        test=questions(key,seed+delta)
                        if all((x['story'],x['question'])!=(y['story'],y['question']) for x,y in zip(old,test)):
                            seed+=delta
                            break
                db.execute('UPDATE attempts SET active=0 WHERE unit=?',(key,))
                aid=db.execute('INSERT INTO attempts(unit,revision,seed,created) VALUES(?,?,?,?)',
                    (key,rev,seed,int(time.time()))).lastrowid
                r=db.execute('SELECT * FROM attempts WHERE id=?',(aid,)).fetchone()
            result=dict(r)
            for k in ['answers','hints','state']:result[k]=json.loads(result[k])
            return result

    def update(self,a,**fields):
        assert set(fields)<={'answers','state','note','hints','phase','job'}
        args=[json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else v for v in fields.values()]
        query='UPDATE attempts SET '+','.join(k+'=?' for k in fields)+' WHERE id=? AND active=1'
        with self.db() as db:
            if db.execute(query,args+[a['id']]).rowcount!=1:
                raise ValueError('Открыта другая попытка. Обновите занятие.')

    def progress(self):
        with self.db() as db:
            rows=db.execute('SELECT unit,revision,phase,created FROM attempts ORDER BY id').fetchall()
        out={}
        for r in rows:
            key=r['unit']
            if key not in UNITS:continue
            phase=r['phase'] if revision(key)==r['revision'] else -1
            if key not in out or phase==3 or (out[key]!=3 and phase!=0):
                out[key]=phase
        return out

    def workfile(self,a):
        folder=self.home/'projects'/a['unit']/f"v6-{a['id']}-{a['seed']}"
        folder.mkdir(parents=True,exist_ok=True)
        p=folder/'main.py'
        with self.lock:
            if not p.exists():p.write_text(code(a['unit'],a['seed']),encoding='utf8')
        return p

    def source(self,a):
        p=self.workfile(a)
        text=p.read_text(encoding='utf-8-sig')
        return dict(text=text,hash=fingerprint(text),path=str(p))

    def save(self,a,text,base):
        with self.lock:
            p=self.workfile(a)
            if self.source(a)['hash']!=base:
                raise ValueError('Файл изменился в другом редакторе. Скопируйте свой текст и перечитайте файл.')
            tmp=p.with_suffix('.tmp')
            tmp.write_text(text.replace('\r\n','\n'),encoding='utf8')
            tmp.replace(p)
            return self.source(a)

    def pin(self,key,label,scene):
        with self.db() as db:
            db.execute('INSERT INTO snapshots(unit,created,label,state,metrics) VALUES(?,?,?,?,?)',
                (key,int(time.time()),label[:90],json.dumps(scene['state']),json.dumps(scene['metrics'])))

    def pins(self,key):
        with self.db() as db:
            rows=db.execute('SELECT * FROM snapshots WHERE unit=? ORDER BY id DESC',(key,)).fetchall()
        return [dict(dict(r),state=json.loads(r['state']),metrics=json.loads(r['metrics'])) for r in rows]

    def log(self,key,action,duration=0.):
        if key not in UNITS or action not in ('open','run','check','pass','hint','new','active','view','prediction'):return
        if self.journal:self.journal.write('activity',unit=key,action=action,duration=duration)
        if not (self.home/'progress'/'pilot.on').exists():return
        with self.db() as db:
            db.execute('INSERT INTO events VALUES(?,?,?,?)',(int(time.time()),key,action,duration))

    def profile(self,**change):
        """Name and optional e-mail of the learner; kept apart from progress, so a reset keeps them."""
        path=self.home/'progress'/'profile.json'
        try:data=json.loads(path.read_text(encoding='utf8'))
        except (OSError,ValueError):data={}
        if change:
            name=' '.join(str(change.get('name','')).split())
            email=str(change.get('email','')).strip()
            if not 1<=len(name)<=80:raise ValueError('Введите имя: от 1 до 80 знаков.')
            if email and (len(email)>120 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email)):
                raise ValueError('Проверьте адрес почты или оставьте поле пустым.')
            data=dict(name=name,email=email,updated=int(time.time()),created=data.get('created',int(time.time())))
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
            tmp.replace(path)
        return {k:data.get(k,'') for k in ('name','email')}

    def report(self,include_code=False):
        with self.db() as db:
            rows=[dict(r) for r in db.execute('SELECT unit,id,revision,created,phase,hints,note,seed FROM attempts ORDER BY id DESC')]
            events=[dict(r) for r in db.execute('SELECT * FROM events ORDER BY created')]
        if include_code:
            for a in rows:
                path=self.home/'projects'/a['unit']/f"v6-{a['id']}-{a['seed']}"/'main.py'
                if path.exists():a['code']=path.read_text(encoding='utf-8-sig',errors='replace')[:100000]
        return dict(profile=self.profile(),progress=self.progress(),attempts=rows,pins=[s for k in {a['unit'] for a in rows} for s in self.pins(k)],events=events)

    def reset(self):
        path=self.home/'backups'/f'progress-{time.time_ns()}.sqlite'
        with self.db() as db:
            backup=sqlite3.connect(path)
            try:db.backup(backup)
            finally:backup.close()
            db.execute('UPDATE attempts SET active=0')
            db.execute('DELETE FROM attempts')
            db.execute('DELETE FROM snapshots')
            db.execute('DELETE FROM events')
        return str(path)
