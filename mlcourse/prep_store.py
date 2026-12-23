"""Module 00 variants and accepted programs. Caller holds the Store transaction."""
import json

from . import prep

SCHEMA = """
CREATE TABLE IF NOT EXISTS prep_slots (
    slot INTEGER PRIMARY KEY, attempt INTEGER NOT NULL, item TEXT NOT NULL,
    revision TEXT NOT NULL, variant INTEGER NOT NULL, title TEXT NOT NULL,
    required INTEGER NOT NULL, selected INTEGER DEFAULT 0, current INTEGER DEFAULT 1,
    last_check TEXT DEFAULT '', accepted_job TEXT DEFAULT '',
    UNIQUE(attempt,item,revision,variant));
CREATE TABLE IF NOT EXISTS prep_runs (job TEXT PRIMARY KEY, slot INTEGER NOT NULL);
"""


def select(db, attempt, item=None, new_slot=None):
    """Select an exercise, or change just its variant. Never discard an old solution."""
    tasks=prep.exercises(attempt['unit'])
    aid=attempt['id']
    if item is not None and item not in {q.item for q in tasks}:
        raise ValueError('Упражнение из другого занятия.')
    rows={r['item']:r for r in db.execute('SELECT * FROM prep_slots WHERE attempt=? AND current=1',(aid,))}
    for q in tasks:
        old=rows.get(q.item)
        replace=new_slot is not None and item==q.item
        if replace and (not old or old['slot']!=new_slot or old['revision']!=q.revision):
            raise ValueError('Вариант уже изменился. Откройте задачу заново.')
        if old and old['revision']==q.revision and not replace:
            continue
        if old:
            db.execute('UPDATE prep_slots SET current=0, selected=0 WHERE slot=?',(old['slot'],))
        db.execute("""INSERT INTO prep_slots(attempt,item,revision,title,required,variant)
                      SELECT ?,?,?,?,?,COALESCE(MAX(variant),0)+1 FROM prep_slots WHERE attempt=? AND item=?""",
                   (aid,q.item,q.revision,q.title,q.required,aid,q.item))
    if item is None:
        item=next((k for k,r in rows.items() if r['selected'] and k in prep.TASKS),tasks[0].item)
    db.execute('UPDATE prep_slots SET selected=(item=?) WHERE attempt=? AND current=1',(item,aid))
    return dict(db.execute('SELECT * FROM prep_slots WHERE attempt=? AND selected=1 AND current=1',(aid,)).fetchone())


def get(db, attempt, slot):
    row=db.execute('SELECT * FROM prep_slots WHERE slot=? AND attempt=? AND current=1',(slot,attempt['id'])).fetchone()
    if not row or row['revision']!=prep.TASKS[row['item']].revision:
        raise ValueError('Вариант изменился. Скопируйте свой текст и откройте упражнение заново.')
    return dict(row)


def history(db, a, home):
    rows=db.execute("""SELECT a.id,a.seed,a.title,p.slot,p.item,p.variant,p.title AS task,d.body
        FROM attempts a LEFT JOIN prep_slots p ON a.id=p.attempt
        LEFT JOIN drafts d ON d.attempt=a.id
        WHERE a.unit=? AND (a.id<>? OR p.current=0) ORDER BY a.id DESC,p.slot DESC""",
        (a['unit'],a['id']))
    records=[]
    for row in rows:
        body=json.loads(row['body'] or '{}')
        folder=home/'projects'/a['unit']/f"v6-{row['id']}-{row['seed']}"
        if row['slot'] is None:
            title=row['title']+' · прежняя редакция'
            editor=body.get('editor')
        elif row['item'] in prep.TASKS:
            title=f"{row['task']} · вариант {row['variant']}"
            editor=body.get('editors',{}).get(str(row['slot']))
            folder=folder/f"{row['item']}-{row['variant']}"
        else:
            continue
        saved=folder/'main.py'
        if editor and isinstance(editor.get('text'),str):
            records.append(dict(title=title+' · черновик',text=editor['text']))
        if saved.is_file() and (home/'projects') in saved.resolve().parents:
            records.append(dict(title=title+' · файл',text=saved.read_text(encoding='utf-8-sig',errors='replace')))
    return records


def exercises(db, aid, include_code=False, report=False):
    """For prior variants keep the credit and identify which one was accepted."""
    rows=db.execute("""SELECT p.*,e.hash,e.test_version,e.source FROM prep_slots p
                       LEFT JOIN executions e ON p.accepted_job=e.job AND p.attempt=e.attempt
                       WHERE p.attempt=? ORDER BY p.slot""",(aid,)).fetchall()
    result=[]
    for r in rows:
        item=r['item']
        q=prep.TASKS.get(item)
        if report:
            obj=dict(id=item,title=r['title'],required=bool(r['required']),revision=r['revision'],
                     variant=r['variant'],archived=not q or q.revision!=r['revision'],current=bool(r['current']))
        elif not r['current'] or not q or q.revision!=r['revision']:
            continue
        else:
            obj=dict(q.show(r['variant']),slot=r['slot'],checked=bool(r['last_check']))
        obj['attempted']=bool(r['last_check'])
        obj['accepted_job']=r['accepted_job']
        if r['accepted_job']:
            obj.update(hash=r['hash'],test_version=r['test_version'])
            if include_code:obj['code']=r['source']
        obj['credited']=any(s['item']==item and s['revision']==r['revision'] and s['accepted_job'] for s in rows)
        result.append(obj)
    if not report:
        result.sort(key=lambda d:list(prep.TASKS).index(d['id']))
    return result


def counts(items):
    valid=[q for q in items if not q.get('archived')]
    return dict(required=len({q['id'] for q in valid if q['required'] and q['credited']}),
                bonus=any(q['credited'] for q in valid if not q['required']),
                tried=any(q['attempted'] for q in valid if not q['required']))


def summary(db):
    result={k:dict(required=0,bonus=False,tried=False) for k in {q.unit for q in prep.TASKS.values()}}
    for r in db.execute("SELECT id,unit,revision FROM attempts WHERE active=1 AND unit LIKE '00.%'"):
        if r['unit'] in result:
            from .courseware import revision
            if r['revision']==revision(r['unit']):
                result[r['unit']]=counts(exercises(db,r['id'],report=True))
    return result


def finish(store,db,execution,result):
    """Only the current variant's latest submitted source can earn new credit."""
    job=execution['job']
    row=db.execute("""SELECT p.*,a.unit,a.seed,a.revision AS lesson_revision,a.phase,a.active,a.hints
                      FROM prep_runs r JOIN prep_slots p USING(slot) JOIN attempts a ON a.id=p.attempt
                      WHERE r.job=?""",(job,)).fetchone()
    if not row:return None
    aid=row['attempt']
    q=prep.TASKS.get(row['item'])
    from .courseware import revision
    a=dict(unit=row['unit'],seed=row['seed'],revision=row['lesson_revision'],id=aid,prep=dict(row))
    a['hint_level']=json.loads(row['hints']).get(f"prep-{row['slot']}",0)
    output=result.get('output','').rstrip('\r\n')
    line=output.splitlines()[-1] if output else ''
    category=line.removeprefix('PREP:') if line.startswith('PREP:') else 'technical'
    if category not in ('ok','syntax','runtime','type','shape','value'):category='technical'
    if line.startswith('PREP:'):
        result['output']=output[:-len(line)]
    if result['status'] in ('timeout','cancelled'):
        category='cancelled' if result['status']=='cancelled' else 'technical'
    if result['status']!='ok' and category=='ok':category='technical'
    if result['status']=='ok' and category!='ok':
        result.update(status='error',output='Проверка не завершена. Повторите запуск.')
    current=(q and row['current'] and row['active'] and row['last_check']==job and
             row['revision']==q.revision and revision(row['unit'])==row['lesson_revision']==execution['revision']
             and row['seed']==execution['seed'] and store.source(a)['hash']==execution['hash'])
    result.update(slot=row['slot'],category=category,stale=not bool(current))
    complete=False
    if current and category=='ok':
        db.execute('UPDATE prep_slots SET accepted_job=? WHERE slot=?',(job,row['slot']))
        count=counts(exercises(db,aid,report=True))['required']
        complete=count==2 and row['phase']<3
        phase=3 if count==2 else count
        db.execute('UPDATE attempts SET phase=MAX(phase,?) WHERE id=?',(phase,aid))
        result.update(passed=True,phase=phase)
    elif not current:
        result.update(status='error',output='Вариант или программа изменились. Проверьте текущий текст ещё раз.')
        category='cancelled'
    return a,category,complete
