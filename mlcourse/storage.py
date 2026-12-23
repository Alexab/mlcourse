from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from .courseware import UNITS, revision, code, questions
from .problems import BANK
from . import prep, prep_store
from .state_lock import StateLock


def fingerprint(s):
    return hashlib.sha256(s.encode('utf8')).hexdigest()


HISTORY=json.loads((Path(__file__).parent/'course'/'history.json').read_text(encoding='utf8'))


def topic(key):
    # Frozen identity in catalog.toml survives renumbering.
    return UNITS[key]['topic']


def model_version(key):
    from .courseware import model
    import inspect
    m=model(key)
    return fingerprint(inspect.getsource(m.calc)+repr((m.steps,m.controls)))[:16]


class Store:
    def __init__(self,home, journal=None):
        self.journal=journal
        self.home=Path(home).resolve()
        for d in ['progress','projects','experiments','results','reports','backups']:
            (self.home/d).mkdir(parents=True,exist_ok=True)
        self.lock=StateLock(self.home/'progress'/'state.lock')
        self.file=self.home/'progress'/'learn-v6.sqlite'
        with self.db() as db:
            schema=db.execute('PRAGMA user_version').fetchone()[0]
            if (schema<4 or not db.execute("SELECT 1 FROM sqlite_master WHERE name='prep_slots'").fetchone()) and db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
                # Copy the committed database (including WAL) before any DDL.
                label='before-v4' if schema<4 else 'before-prep'
                target=self.home/'backups'/f'{label}-{time.time_ns()}.sqlite'
                backup=sqlite3.connect(target)
                try:db.backup(backup)
                finally:backup.close()
            db.executescript("""
            CREATE TABLE IF NOT EXISTS identity (
                id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT NOT NULL, generation INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS drafts (
                attempt INTEGER PRIMARY KEY, version INTEGER NOT NULL, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS executions (
                job TEXT PRIMARY KEY, attempt INTEGER, unit TEXT, revision TEXT,
                seed INTEGER, hash TEXT, source TEXT, checking INTEGER, status TEXT,
                test_version TEXT, result TEXT, pid INTEGER);
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY, unit TEXT, revision TEXT, seed INTEGER,
                created INTEGER, state TEXT DEFAULT '{}', answers TEXT DEFAULT '{}',
                hints TEXT DEFAULT '{}', note TEXT DEFAULT '', phase INTEGER DEFAULT 0,
                job TEXT DEFAULT '', active INTEGER DEFAULT 1, code_pass TEXT DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY, unit TEXT, created INTEGER, label TEXT, state TEXT, metrics TEXT);
            CREATE TABLE IF NOT EXISTS events (
                created INTEGER, unit TEXT, action TEXT, duration REAL);
            CREATE TABLE IF NOT EXISTS case_runs (
                id INTEGER PRIMARY KEY, created INTEGER, type TEXT DEFAULT 'compare',
                name TEXT, kind TEXT DEFAULT '', split TEXT DEFAULT '',
                params TEXT DEFAULT '{}', metrics TEXT DEFAULT '{}',
                answers TEXT DEFAULT '{}', verdict TEXT DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS diagnostic (
                id INTEGER PRIMARY KEY, created INTEGER,
                score INTEGER DEFAULT 0, total INTEGER DEFAULT 0,
                recommended TEXT DEFAULT '', summary TEXT DEFAULT '',
                breakdown TEXT DEFAULT '{}', answers TEXT DEFAULT '{}',
                completed INTEGER DEFAULT 0);
            """)
            db.executescript(prep_store.SCHEMA)
            ver=db.execute('PRAGMA user_version').fetchone()[0]
            cols={r[1] for r in db.execute('PRAGMA table_info(attempts)').fetchall()}
            if 'code_pass' not in cols:
                db.execute("ALTER TABLE attempts ADD COLUMN code_pass TEXT DEFAULT '{}'")
            dcols={r[1] for r in db.execute('PRAGMA table_info(diagnostic)').fetchall()}
            for col,ddl in [('total','INTEGER DEFAULT 0'),('summary',"TEXT DEFAULT ''"),('breakdown',"TEXT DEFAULT '{}'"),('answers',"TEXT DEFAULT '{}'"),('completed','INTEGER DEFAULT 0')]:
                if col not in dcols:
                    db.execute(f'ALTER TABLE diagnostic ADD COLUMN {col} {ddl}')
            db.execute("INSERT OR IGNORE INTO identity VALUES(1,?,0)",(secrets.token_hex(16),))
            for table, names in [('attempts',('title','topic','accepted_job')),('snapshots',('engine','title','topic'))]:
                existing={r[1] for r in db.execute('PRAGMA table_info('+table+')')}
                for field in names:
                    if field not in existing:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {field} TEXT DEFAULT ''")
            for row in db.execute("SELECT id,unit,revision FROM attempts WHERE title=''").fetchall():
                k,rev=row['unit'],row['revision']
                title=HISTORY.get(f'{k}/{rev}','Прежняя редакция')
                same=k in UNITS and revision(k)==rev and title==UNITS[k]['title']
                db.execute('UPDATE attempts SET title=?,topic=? WHERE id=?',
                           (title,topic(k) if same else 'legacy/'+k+'/'+rev,row['id']))
            for row in db.execute("SELECT job,pid FROM executions WHERE status='running'").fetchall():
                if not Path('/proc').exists() and os.name=='nt':
                    import ctypes
                    handle=ctypes.windll.kernel32.OpenProcess(0x1000,False,row['pid'])
                    if handle:
                        ctypes.windll.kernel32.CloseHandle(handle)
                        continue
                elif Path('/proc',str(row['pid'])).exists():continue
                db.execute("UPDATE executions SET status='interrupted' WHERE job=?",(row['job'],))
            if ver<4:db.execute('PRAGMA user_version=4')

    @contextmanager
    def db(self):
        with self.lock:
            con=sqlite3.connect(self.file,timeout=10)
            con.row_factory=sqlite3.Row
            try:
                with con:yield con
            finally:con.close()

    @staticmethod
    def owner(db):
        who,gen=db.execute("SELECT owner,generation FROM identity").fetchone()
        return f'{who}.{gen}'

    def draft(self,a,change=None):
        with self.db() as db:
            owner=self.owner(db)
            row=db.execute('SELECT version,body FROM drafts WHERE attempt=?',(a['id'],)).fetchone()
            version,body=(row[0],json.loads(row[1])) if row else (0,{})
            if change is not None:
                dbrow=db.execute('SELECT unit,revision,active FROM attempts WHERE id=?',(a['id'],)).fetchone()
                if change.get('owner')!=owner or not dbrow or tuple(dbrow)!=(a['unit'],a['revision'],1):
                    raise ValueError('Профиль или попытка изменились. Скопируйте свой текст и откройте курс заново.')
                desired=change['draft']
                if not isinstance(desired,dict):raise ValueError('Проверьте содержимое черновика.')
                if desired!=body:
                    if version!=change.get('version'):
                        return dict(conflict=True,version=version,draft=body)
                    version+=1
                    body=desired
                    db.execute('INSERT OR REPLACE INTO drafts VALUES(?,?,?)',(a['id'],version,json.dumps(body,ensure_ascii=False)))
                    if 'note' in body:
                        # An observation is editable after a quiz. A submitted lab or
                        # reflection keeps its graded text until explicit resubmission.
                        db.execute("UPDATE attempts SET note=? WHERE id=? AND (phase<3 OR ?)",
                                   (str(body['note'])[:6000],a['id'],a['unit'] in BANK or bool(prep.exercises(a['unit']))))
            return dict(owner=owner,version=version,draft=body)

    def prep_counts(self):
        with self.db() as db:return prep_store.summary(db)

    def prep_open(self,a,item=None,new_slot=None):
        with self.db() as db:
            a['prep']=prep_store.select(db,a,item,new_slot)
            history=db.execute("""SELECT 1 FROM attempts WHERE unit=? AND id<>?
                UNION ALL SELECT 1 FROM prep_slots WHERE attempt=? AND current=0 LIMIT 1""",
                (a['unit'],a['id'],a['id'])).fetchone()
            return dict(slot=a['prep']['slot'],exercises=prep_store.exercises(db,a['id']),history=bool(history))

    def prep_history(self,a):
        # Local read-only recovery, separate from both export paths. Do not call
        # workfile here: a missing file in an archived attempt must stay missing.
        with self.db() as db:
            return prep_store.history(db,a,self.home)

    def prep_slot(self,a,slot):
        with self.db() as db:a['prep']=prep_store.get(db,a,slot)
        return a['prep']

    def start_run(self,item,a,check):
        with self.db() as db:
            db.execute("INSERT INTO executions VALUES (?,?,?,?,?,?,?,?,'running',?,NULL,?)",
                       (item['id'],a['id'],a['unit'],a['revision'],a['seed'],fingerprint(item['source']),
                        item['source'],item['checking'],fingerprint(check),os.getpid()))

            if a.get('prep'):
                slot=a['prep']['slot']
                prep_store.get(db,a,slot)
                db.execute('INSERT INTO prep_runs VALUES(?,?)',(item['id'],slot))
                if check:
                    db.execute('UPDATE prep_slots SET last_check=? WHERE slot=?',(item['id'],slot))

    def finish_run(self,result):
        learning=None
        with self.db() as db:
            r=db.execute('SELECT * FROM executions WHERE job=?',(result['id'],)).fetchone()
            if not r or r['status']!='running':return
            if r['checking'] and prep.exercises(r['unit']):
                learning=prep_store.finish(self,db,r,result)
            elif result['status']=='ok' and r['checking']:
                aid=r['attempt']
                cp=dict(status='ok',job=r['job'],hash=r['hash'],
                        output=(result['output'].strip().splitlines() or [''])[-1])
                sql="UPDATE attempts SET code_pass=?"
                if r['unit'].startswith('P.'):
                    sql+=",phase=MAX(phase,2)"
                db.execute(sql+' WHERE id=? AND seed=? AND revision=?',
                           (json.dumps(cp,ensure_ascii=False),aid,r['seed'],r['revision']))
                if r['unit'].startswith('P.'):
                    result.update(passed=True,phase=db.execute('SELECT phase FROM attempts WHERE id=?',(aid,)).fetchone()[0])
            db.execute('UPDATE executions SET status=?,result=? WHERE job=?',
                       (result['status'],json.dumps(result,ensure_ascii=False),r['job']))

        if learning:
            a,category,complete=learning
            if complete:self.log(a['unit'],'pass')
            if self.journal:
                slot=a['prep']
                outcome='correct' if category=='ok' else 'technical' if category in ('cancelled','technical') else 'wrong'
                self.journal.learning('assessment',a['unit'],a,item=slot['item'],skill='python',outcome=outcome,
                                      category=category,required=bool(slot['required']),level=a['hint_level'],
                                      job=r['job'],variant=slot['slot'])
                if complete:self.journal.learning('completion',a['unit'],a,outcome='correct')

    def result(self,jid,aid):
        with self.db() as db:
            r=db.execute('SELECT * FROM executions WHERE job=? AND attempt=?',(jid,aid)).fetchone()
            if not r:raise ValueError('Запуск этой попытки не найден.')
            return json.loads(r['result']) if r['result'] else dict(id=jid,unit=r['unit'],attempt=aid,status=r['status'],plots=[],output='')

    def attempt(self,key,new=False):
        assert key in UNITS
        rev=revision(key)
        with self.db() as db:
            r=db.execute('SELECT * FROM attempts WHERE unit=? AND active=1 ORDER BY id DESC LIMIT 1',(key,)).fetchone()
            if new or not r or r['revision']!=rev or r['topic']!=topic(key):
                seed=secrets.randbelow(2**30)
                if r and UNITS[key]['route']=='core':
                    old=questions(key,r['seed'])
                    for delta in range(128):
                        test=questions(key,seed+delta)
                        if all((x['story'],x['question'])!=(y['story'],y['question']) for x,y in zip(old,test)):
                            seed+=delta
                            break
                db.execute('UPDATE attempts SET active=0 WHERE unit=?',(key,))
                aid=db.execute('INSERT INTO attempts(unit,revision,seed,created,topic,title) VALUES(?,?,?,?,?,?)',
                    (key,rev,seed,int(time.time()),topic(key),UNITS[key]["title"])).lastrowid
                r=db.execute('SELECT * FROM attempts WHERE id=?',(aid,)).fetchone()
            result=dict(r)
            for k in ['answers','hints','state','code_pass']:result[k]=json.loads(result.get(k) or '{}')
            return result

    def update(self,a,**fields):
        assert set(fields)<={'answers','state','note','hints','phase','job','code_pass','accepted_job'}
        args=[json.dumps(v,ensure_ascii=False) if isinstance(v,dict) else v for v in fields.values()]
        query='UPDATE attempts SET '+','.join(k+'=?' for k in fields)+' WHERE id=? AND active=1'
        with self.db() as db:
            if db.execute(query,args+[a['id']]).rowcount!=1:
                raise ValueError('Открыта другая попытка. Обновите занятие.')

    def progress(self):
        with self.db() as db:
            rows=db.execute('SELECT unit,revision,phase,created,topic FROM attempts ORDER BY id').fetchall()
        out={}
        for r in rows:
            key=r['unit']
            if key not in UNITS:continue
            phase=r['phase'] if revision(key)==r['revision'] and r['topic']==topic(key) else -1
            if key not in out or phase==3 or (out[key]!=3 and phase!=0):
                out[key]=phase
        return out

    def workfile(self,a):
        folder=self.home/'projects'/a['unit']/f"v6-{a['id']}-{a['seed']}"
        slot=a.get('prep')
        if slot:
            folder=folder/f"{slot['item']}-{slot['variant']}"
        folder.mkdir(parents=True,exist_ok=True)
        p=folder/'main.py'
        with self.lock:
            if not p.exists():
                source=prep.TASKS[slot['item']].template(slot['variant']) if slot else code(a['unit'],a['seed'])
                p.write_text(source,encoding='utf8')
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
            db.execute('INSERT INTO snapshots(unit,created,label,state,metrics,engine,title,topic) VALUES(?,?,?,?,?,?,?,?)',
                (key,int(time.time()),label[:90],json.dumps(scene['state']),json.dumps(scene['metrics']),model_version(key),UNITS[key]['title'],topic(key)))

    def pins(self,key):
        with self.db() as db:
            rows=db.execute('SELECT * FROM snapshots WHERE unit=? ORDER BY id DESC',(key,)).fetchall()
        return [dict(dict(r),state=json.loads(r['state']),metrics=json.loads(r['metrics']),
                     archived=not r['engine'] or key not in UNITS or r['topic']!=topic(key) or r['engine']!=model_version(key)) for r in rows]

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

    def record_case(self,entry_type,name,kind='',split='',params=None,metrics=None,answers=None,verdict=None):
        with self.db() as db:
            return db.execute(
                'INSERT INTO case_runs(created,type,name,kind,split,params,metrics,answers,verdict) VALUES(?,?,?,?,?,?,?,?,?)',
                (int(time.time()),entry_type,name,kind,split,
                 json.dumps(params or {},ensure_ascii=False),
                 json.dumps(metrics or {},ensure_ascii=False),
                 json.dumps(answers or {},ensure_ascii=False),
                 json.dumps(verdict or {},ensure_ascii=False))
            ).lastrowid

    def case_runs(self,name=None):
        with self.db() as db:
            if name:
                rows=db.execute('SELECT * FROM case_runs WHERE name=? ORDER BY id DESC',(name,)).fetchall()
            else:
                rows=db.execute('SELECT * FROM case_runs ORDER BY id DESC').fetchall()
        out=[]
        for r in rows:
            d=dict(r)
            for k in ('params','metrics','answers','verdict'):
                d[k]=json.loads(d[k] or '{}')
            out.append(d)
        return out

    def save_diagnostic(self,score,total,recommended,answers,breakdown=None,summary='',completed=True):
        with self.db() as db:
            db.execute(
                'INSERT INTO diagnostic(created,score,total,recommended,summary,breakdown,answers,completed) VALUES(?,?,?,?,?,?,?,?)',
                (int(time.time()),int(score),int(total),str(recommended),str(summary),
                 json.dumps(breakdown or {},ensure_ascii=False),
                 json.dumps(answers or {},ensure_ascii=False),1 if completed else 0)
            )
        return self.diagnostic()

    def diagnostic(self):
        with self.db() as db:
            r=db.execute('SELECT * FROM diagnostic ORDER BY id DESC LIMIT 1').fetchone()
        if not r:return None
        d=dict(r)
        for k in ('breakdown','answers'):
            d[k]=json.loads(d.get(k) or '{}')
        d['completed']=bool(d.get('completed'))
        return d

    def report(self,include_code=False):
        with self.db() as db:
            rows=[]
            for r in db.execute('SELECT unit,id,revision,created,phase,hints,note,seed,answers,code_pass,title,topic,accepted_job FROM attempts ORDER BY id DESC'):
                d=dict(r)
                d['answers']=json.loads(d.get('answers') or '{}')
                d['code_pass']=json.loads(d.get('code_pass') or '{}')
                key=d['unit']
                d['archived']=key not in UNITS or d['topic']!=topic(key) or d['revision']!=revision(key)
                if prep.exercises(key):
                    d['exercises']=prep_store.exercises(db,d['id'],include_code,report=True)
                    if d['exercises']:d['prepCounts']=prep_store.counts(d['exercises'])
                if d['accepted_job']:
                    accepted=db.execute('SELECT hash,source,test_version FROM executions WHERE job=? AND attempt=?',
                                        (d['accepted_job'],d['id'])).fetchone()
                    if accepted:
                        d['accepted_hash']=accepted['hash']
                        d['test_version']=accepted['test_version']
                        if include_code:d['code']=accepted['source']
                rows.append(d)
            pin_keys=[r[0] for r in db.execute('SELECT DISTINCT unit FROM snapshots')]
            events=[dict(r) for r in db.execute('SELECT * FROM events ORDER BY created')]
        if include_code:
            for a in rows:
                if a.get('accepted_job'):continue
                if a['phase']==3 and (a['unit'].startswith('P.') or a['code_pass']):continue
                path=self.home/'projects'/a['unit']/f"v6-{a['id']}-{a['seed']}"/'main.py'
                if path.exists():a['code']=path.read_text(encoding='utf-8-sig',errors='replace')[:100000]
        return dict(profile=self.profile(),progress=self.progress(),attempts=rows,
                    pins=[s for k in pin_keys for s in self.pins(k)],
                    events=events,caseRuns=self.case_runs(),diagnostic=self.diagnostic())

    def reset(self):
        path=self.home/'backups'/f'progress-{time.time_ns()}.sqlite'
        with self.db() as db:
            backup=sqlite3.connect(path)
            try:db.backup(backup)
            finally:backup.close()
            db.execute('UPDATE attempts SET active=0')
            db.execute('UPDATE identity SET generation=generation+1')
            db.execute('DELETE FROM prep_runs')
            db.execute('DELETE FROM prep_slots')
            db.execute('DELETE FROM drafts')
            db.execute('DELETE FROM executions')
            db.execute('DELETE FROM attempts')
            db.execute('DELETE FROM snapshots')
            db.execute('DELETE FROM events')
            db.execute('DELETE FROM case_runs')
            db.execute('DELETE FROM diagnostic')
        return str(path)
