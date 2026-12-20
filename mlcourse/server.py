"""Loopback-only HTTP transport for the local course."""
from __future__ import annotations

from collections import OrderedDict
import copy
import json
import mimetypes
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import __version__,problems,labs,transfer,choices
from .courseware import LEADS,SLIDE_INDEX,DETAILS,UNITS,SOURCES,GLOSSARY,GLOSSARY_FORMS,WIDGETS,BASE,ROUTES,lesson,model,code
from .storage import Store,fingerprint
from .journal import Journal
from .runs import Jobs
from .cases import CASES,compare,public_questions,check_questions

UI=BASE/'ui'


class Service:
    def __init__(self,home):
        self.tray=False
        self.journal=Journal(home)
        self.store=Store(home,self.journal)
        self.journal.started(__version__,self.store.home,self.store.profile())
        self.jobs=Jobs(home)
        self.session=secrets.token_urlsafe(32)
        self.lock=threading.RLock()
        self._scene_lock=threading.Lock()
        self._scene_cache=OrderedDict()
        self._scene_inflight={}

    def _scene(self,key,raw_state):
        exp=model(key)
        canonical=exp.restore(raw_state or {})
        ck=(key,json.dumps(canonical,sort_keys=True,separators=(',',':')))
        with self._scene_lock:
            cached=self._scene_cache.get(ck)
            if cached is not None:
                self._scene_cache.move_to_end(ck)
                return copy.deepcopy(cached)
            slot=self._scene_inflight.get(ck)
            if slot is None:
                slot={'event':threading.Event(),'result':None,'error':None}
                self._scene_inflight[ck]=slot
                leader=True
            else:
                leader=False
        if not leader:
            slot['event'].wait()
            if slot['error'] is not None:raise slot['error']
            return copy.deepcopy(slot['result'])
        try:
            res=exp.evaluate(canonical)
            with self._scene_lock:
                self._scene_cache[ck]=res
                self._scene_cache.move_to_end(ck)
                if len(self._scene_cache)>64:
                    self._scene_cache.popitem(last=False)
                slot['result']=res
            return copy.deepcopy(res)
        except Exception as exc:
            slot['error']=exc
            raise
        finally:
            with self._scene_lock:
                self._scene_inflight.pop(ck,None)
            slot['event'].set()

    def api(self,op,b):
        db=self.store
        key=b.get('unit','')
        if op=='course':
            return dict(units=[dict(u,lead=LEADS.get(k,'')) for k,u in UNITS.items()],sources=SOURCES,glossary=GLOSSARY,
                        glossaryForms=GLOSSARY_FORMS,slides=SLIDE_INDEX,
                        detailTitles={k:[d['title'] for d in v] for k,v in DETAILS.items()},widgets=WIDGETS,
                        progress=db.progress(),tray=self.tray,version=__version__,routes=ROUTES,cases=CASES,
                        caseQuestions=public_questions(),caseRuns=db.case_runs(),
                        pilot=(db.home/'progress'/'pilot.on').is_file(),
                        profile=db.profile(),run=self.journal.run)
        if op=='profile':
            if 'name' in b:
                with self.lock:profile=db.profile(name=b.get('name',''),email=b.get('email',''))
                self.journal.write('profile',learner=profile['name'],email=profile['email'])
            return dict(profile=db.profile())
        if op=='journal':
            action=b.get('action','add')
            if action=='add':return dict(kept=self.journal.client(b.get('tab'),b.get('events')))
            if action=='info':return dict(bytes=self.journal.size(),folder=str(self.journal.folder),canOpen=os.name=='nt')
            if action=='export':return dict(text=self.journal.export())
            if action=='folder' and os.name=='nt':
                os.startfile(str(self.journal.folder))
                return dict(ok=True)
            raise ValueError('Неизвестное действие журнала')
        if op=='case':
            with self.lock:
                res=compare(**b)
                params={k:b[k] for k in ('depth','threshold','cost') if k in b}
                res['runId']=db.record_case('compare',b.get('name',''),kind=b.get('kind','const'),
                                            split=b.get('split','random'),params=params,metrics=res.get('metrics',{}))
                return res
        if op=='case_check':
            with self.lock:
                res=check_questions(b.get('name',''),b.get('answers',{}))
                db.record_case('check',res['name'],answers=b.get('answers',{}),
                               verdict={'verdict':res['verdict'],'passed':res['passed']})
                res['caseRuns']=db.case_runs()
                return res
        if op=='report':return db.report(b.get('code') is True)
        if op=='stop-active' or (op=='reset' and b.get('confirm')=='СБРОС'):
            with self.lock:
                running=next((k for k,j in self.jobs.items.items() if j['status']=='running'),None)
                if op=='stop-active':
                    if running is None:raise ValueError('Нет активного задания')
                    self.jobs.stop(running)
                    return dict(stopped=True)
                if running is not None:raise ValueError('Дождитесь окончания задания перед сбросом.')
                return dict(backup=db.reset())
        if op=='storage':
            with db.db() as conn:
                protected={r[0] for r in conn.execute('SELECT job FROM attempts WHERE job!=""')}
                for (cp_raw,) in conn.execute('SELECT code_pass FROM attempts WHERE code_pass!="" AND code_pass!="{}"'):
                    try:
                        cp_job=json.loads(cp_raw).get('job')
                        if cp_job:protected.add(cp_job)
                    except ValueError:pass
            root=db.home/'results'
            candidates=[]
            for row in root.glob('*/*/run.json'):
                path=row.parent
                if path.name in protected or root not in path.resolve().parents:continue
                size=sum(p.stat().st_size for p in path.iterdir() if p.is_file())
                candidates.append([path,size])
            summary=[[p.parent.name,p.name,s] for p,s in candidates]
            if b.get('delete') and summary==b.get('preview'):
                # Only app-produced files from the exact reviewed list are eligible.
                for folder,_ in candidates:
                    for name in ('output.txt','run.json','solution.py','check.py'):
                        (folder/name).unlink(missing_ok=True)
                    for p in list(folder.iterdir()):
                        if p.is_file() and p.suffix.lower() in ('.png','.svg'):
                            p.unlink(missing_ok=True)
                return dict(deleted=len(candidates))
            return dict(preview=summary)
        if key not in UNITS:raise ValueError('Неизвестное занятие')
        exp=model(key)
        if op=='scene':
            return self._scene(key,b.get('state',{}))
        if op=='demo':
            return dict(unit=lesson(key,0),attempt={'id':0,'state':{},'seed':0,'phase':0,'note':'','answers':{},'hints':{}},pins=[],source={'text':code(key,0)})
        with self.lock:
            a=db.attempt(key,op=='new')
            if op in ('open','new'):
                db.log(key,op)
                src=db.source(a)
                cp=a.get('code_pass') or {}
                code_passed=bool(key in problems.CODE and cp.get('status')=='ok' and cp.get('hash')==src['hash'])
                return dict(unit=lesson(key,a['seed']),attempt=a,pins=db.pins(key),source=src,
                            progress=db.progress(),codePassed=code_passed)
            if b.get('aid')!=a['id']:
                raise ValueError('Попытка изменилась. Откройте занятие заново.')
            if op=='activity':
                db.log(key,b['action'],min(15,max(0,float(b.get('duration',0)))))
                return dict(ok=True)
            if op=='remember':
                state=exp.restore(b['state']) if UNITS[key].get('interactive',True) else {}
                fields=dict(state=state,note=b.get('note','')[:6000])
                if key in labs.LABS and isinstance(b.get('summary'),dict):
                    fields['answers']={**a['answers'],'summary':b['summary']}
                db.update(a,**fields)
                return dict(ok=True)
            if op=='pin':
                db.pin(key,b['label'],exp.evaluate(b['state']))
                return dict(pins=db.pins(key))
            if op=='source':return db.source(a)
            if op=='folder' and os.name=='nt':
                folder=db.workfile(a).parent
                if b.get('job'):
                    j=self.jobs.items[b['job']]
                    if j['attempt']!=a['id']:raise ValueError('Другая попытка')
                    folder=j['folder']
                os.startfile(str(folder))
                return dict(ok=True)
            if op=='save':return db.save(a,b['text'],b['hash'])
            if op=='run':
                check=labs.harness(key,a['seed']) if key in labs.LABS and b.get('checking') else ''
                if key in problems.CODE:check=problems.harness(key,a['seed'])
                return self.jobs.start(key,a['id'],db.source(a)['text'],check)
            if op in ('job','stop'):
                jid=b['job']
                if self.jobs.items[jid]['attempt']!=a['id']:raise ValueError('Другая попытка')
                j=self.jobs.stop(jid) if op=='stop' else self.jobs.public(jid)
                if j['status']!='running' and not self.jobs.items[jid].get('recorded'):
                    db.log(key,'run',j.get('duration',0))
                    self.journal.write('run',unit=key,status=j['status'],duration=j.get('duration'),checking=j.get('checking'),
                                       out=len(j.get('output','')),code=len(self.jobs.items[jid].get('source','')))
                    self.jobs.items[jid]['recorded']=True
                if key in labs.LABS and j['status']=='ok' and j['checking'] and db.source(a)['text']==self.jobs.items[jid]['source']:
                    if a['phase']<2:db.log(key,'check')
                    new_phase=max(a['phase'],2)
                    db.update(a,phase=new_phase,job=jid)
                    j['passed']=True
                    j['phase']=new_phase
                if key in problems.CODE and j['status']!='running' and db.source(a)['text']==self.jobs.items[jid]['source']:
                    if j['status']=='ok':
                        last_line=(j.get('output','').strip().splitlines() or [''])[-1]
                        cp={'job':jid,'hash':fingerprint(self.jobs.items[jid]['source']),'output':last_line,'status':'ok'}
                        db.update(a,code_pass=cp,job=jid)
                    else:
                        db.update(a,code_pass={})
                return j
            if op=='reflection' and UNITS[key]['route']=='extra':
                note=b['note'].strip()
                if len(note)<20:raise ValueError('Запишите наблюдение и его причину. Нужно хотя бы 20 знаков.')
                db.update(a,phase=3,note=note[:6000])
                return dict(progress=db.progress())
            if op=='reflection' and key in labs.LABS:
                if a['phase']<2:
                    raise ValueError('Сначала проверьте функцию solve кнопкой «Проверить функцию».')
                note=str(b.get('note','')).strip()
                if len(note)<50:
                    raise ValueError('Запишите наблюдения и выводы по результатам работы (не менее 50 знаков).')
                summary=b.get('summary')
                if isinstance(summary,str):
                    try:summary=json.loads(summary)
                    except ValueError:summary=None
                if not isinstance(summary,dict) or sum(1 for v in summary.values() if str(v).strip())<2:
                    raise ValueError('Заполните структурированную сводку метрик (минимум 2 поля).')
                clean_summary={str(k)[:60]:str(v).strip()[:500] for k,v in summary.items() if str(k).strip()}
                db.update(a,phase=3,note=note[:6000],answers={**a['answers'],'summary':clean_summary})
                if a['phase']<3:db.log(key,'pass')
                return dict(progress=db.progress(),phase=3,summary=clean_summary)
            if op=='transfer':
                return transfer.check(key,a['seed'],b.get('values',[]),self._scene(key,b.get('state',{})))
            if op=='hint':
                i=int(b['stage'])
                levels=a['hints']
                k=str(i)
                hints=problems.problem(key,a['seed'],i)[2]
                ex=problems.problem(key,a['seed'],i,example=True)[0]
                hints=[hints[1],hints[0],hints[2]]+[ex['story']+' '+ex['question']+'\n'+ex['code']+' → '+ex['answer']]
                levels[k]=min(levels.get(k,0)+1,len(hints))
                db.update(a,hints=levels)
                db.log(key,'hint')
                return dict(hint=hints[levels[k]-1],level=levels[k])
            if op in ('review','check') and key in problems.BANK:
                verdict=[]
                reasoning=[]
                phase=0
                answers=b['answers']
                src_info=db.source(a)
                for i in range(3):
                    q,expected,hints,_=problems.problem(key,a['seed'],i)
                    reasoning.append(hints[0])
                    ok=problems.matches(answers.get(str(i),''),expected)
                    if i==2 and q['codeRequired']:
                        run=self.jobs.items.get(b.get('job'),{})
                        if run:
                            ok=(run.get('status')=='ok' and run.get('attempt')==a['id'] and
                                run['source']==src_info['text'] and
                                problems.matches((run['output'].strip().splitlines() or [''])[-1],expected))
                        else:
                            cp=a.get('code_pass') or {}
                            ok=(cp.get('status')=='ok' and cp.get('hash')==src_info['hash'] and
                                (not b.get('job') or cp.get('job')==b.get('job')) and
                                problems.matches(cp.get('output',''),expected))
                    verdict.append(bool(ok))
                    if ok and i==phase:phase+=1
                diagnose_fn=getattr(problems,'diagnose',None)
                diagnostics=['' if ok else (diagnose_fn(key,a['seed'],i,answers.get(str(i),'')) if diagnose_fn else '')
                             for i,ok in enumerate(verdict)]
                # Conceptual questions are part of the lesson: all must be right to finish it.
                picked=b.get('choices',{})
                concept,why=choices.check(key,a['seed'],picked)
                feedback=dict(verdict=verdict,reasoning=reasoning,diagnostics=diagnostics,choices=concept,why=why)
                if op=='review':return feedback
                if not all(concept):phase=min(phase,2)
                answers={**answers,**{'c'+k:v for k,v in picked.items()}}
                db.log(key,'pass' if phase==3 else 'check')
                self.journal.write('check',unit=key,verdict=verdict,choices=concept,phase=phase)
                fields=dict(answers=answers,phase=max(a['phase'],phase))
                if phase==3 and key in problems.CODE:
                    fields['job']=b.get('job') or (a.get('code_pass') or {}).get('job','')
                if a['phase']<3 or phase==3:db.update(a,**fields)
                return dict(**feedback,progress=db.progress(),phase=fields['phase'])
        raise ValueError('Неизвестное действие')


def create_server(home,port=0):
    service=Service(home)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def send(self,data,status=200,ctype='application/json; charset=utf-8'):
            if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type',ctype)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store' if 'json' in ctype or 'html' in ctype else 'private, max-age=3600')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            try:self.wfile.write(data)
            except (ConnectionAbortedError,BrokenPipeError,ConnectionResetError):pass

        def local(self):
            return self.headers.get('Host') in [f'{h}:{self.server.server_port}' for h in ('127.0.0.1','localhost')]

        def do_GET(self):
            if not self.local():return self.send({},403)
            path=urlsplit(self.path).path
            if path=='/':
                data=(UI/'index.html').read_text(encoding='utf8').replace('__SESSION__',service.session)
                return self.send(data.encode(),ctype='text/html; charset=utf-8')
            if path=='/notices':
                return self.send((BASE/'THIRD_PARTY_NOTICES.md').read_bytes(),ctype='text/plain; charset=utf-8')
            if path.startswith('/job-files/'):
                parts=path[len('/job-files/'):].split('/')
                if len(parts)!=3 or not all(parts):return self.send({},404)
                unit_id,jid,fname=[unquote(p) for p in parts]
                if (any(c in x for x in (unit_id,jid,fname) for c in '/\\') or
                    any(x in ('.','..') for x in (unit_id,jid,fname))):
                    return self.send({},403)
                if unit_id not in UNITS:return self.send({},404)
                ext=Path(fname).suffix.lower()
                if ext not in ('.png','.svg'):return self.send({},403)
                results_root=(service.store.home/'results').resolve()
                expected_dir=(results_root/unit_id/jid).resolve()
                if expected_dir.parent.parent!=results_root:return self.send({},403)
                target=(expected_dir/fname).resolve()
                if target.parent!=expected_dir or results_root not in target.parents:return self.send({},403)
                if not target.is_file():return self.send({},404)
                mime={'.png':'image/png','.svg':'image/svg+xml'}[ext]
                return self.send(target.read_bytes(),ctype=mime)
            target=(UI/path.lstrip('/')).resolve()
            if UI not in target.parents or not target.is_file():return self.send({},404)
            mime={'.js':'text/javascript','.css':'text/css','.woff2':'font/woff2'}.get(target.suffix,mimetypes.guess_type(str(target))[0] or 'text/plain')
            return self.send(target.read_bytes(),ctype=mime)

        def do_POST(self):
            if (not self.local() or not self.path.startswith('/api/') or
                self.headers.get('X-MLCourse')!=service.session or
                self.headers.get('Origin',f'http://{self.headers.get("Host")}')!=f'http://{self.headers.get("Host")}'):
                return self.send({},403)
            op,unit,start=self.path[5:],None,time.perf_counter()
            journal=service.journal
            def note(ok,msg=None):
                # Polling of a running job and the journal's own batches would only add noise.
                if op=='journal' or (op=='job' and ok and msg=='running'):return
                journal.write('api',op=op,unit=unit,ms=round(1000*(time.perf_counter()-start),1),ok=ok,
                              msg=None if msg=='running' else msg)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if size<0 or size>1_000_000:raise ValueError('Слишком большой запрос')
                if op=='shutdown':
                    self.server.stop_reason='shutdown'
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return self.send({})
                body=json.loads(self.rfile.read(size))
                unit=body.get('unit') if isinstance(body,dict) else None
                result=service.api(op,body)
                note(True,result.get('status') if op=='job' and isinstance(result,dict) else None)
                self.send(result)
            except (ValueError,TypeError,KeyError,IndexError,OSError) as exc:
                note(False,str(exc)[:500] if op=='scene' else type(exc).__name__)
                self.send({'error':str(exc)},400)
            except Exception as exc:
                import traceback
                traceback.print_exc()
                journal.crash('api '+op,exc)
                note(False,'500')
                self.send({'error':'Не удалось выполнить операцию. Проверьте параметры эксперимента.'},500)

    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.service=service
    return server


def serve(home,port,launch,fragment,launcher_ready=False):
    http=create_server(home,port)
    journal=http.service.journal
    journal.install_hooks()
    url=f'http://127.0.0.1:{http.server_port}/#{fragment}'
    if launcher_ready:
        http.service.tray=True
        print('MLCOURSE_READY\t'+json.dumps(dict(url=url.split('#',1)[0],token=http.service.session)),flush=True)
    else:
        print(url,flush=True)
    if launch:webbrowser.open(url)
    try:http.serve_forever()
    except KeyboardInterrupt:http.stop_reason='keyboard'
    except BaseException as exc:
        journal.crash('serve',exc)
        raise
    finally:
        journal.write('stop',why=getattr(http,'stop_reason','exit'))
        http.service.jobs.close()
        http.server_close()
