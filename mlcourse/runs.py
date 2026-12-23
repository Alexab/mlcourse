"""Student programs run in persistent copies under the current OS account."""
from __future__ import annotations

import json
from contextvars import copy_context
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid

from . import process_tree
from .journal_schema import exception_name


def _plots(folder):
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in ('.png', '.svg'))


class Jobs:
    def __init__(self,home,store=None):
        self.store=store
        self.home=Path(home)
        self.items={}
        self.lock=threading.Lock()

    def start(self,key,aid,source,check='',attempt=None):
        with self.lock:
            if any(j['status']=='running' for j in self.items.values()):
                raise ValueError('Уже идёт вычисление. Дождитесь окончания или остановите его.')
            jid=uuid.uuid4().hex
            folder=self.home/'results'/key/jid
            folder.mkdir(parents=True)
            (folder/'solution.py').write_text(source,encoding='utf8')
            script='solution.py'
            if check:
                script='check.py'
                (folder/script).write_text(check,encoding='utf8')
            env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUTF8='1',MPLBACKEND='Agg',
                     OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                     PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            exe=Path(sys.executable)
            if exe.name.lower()=='pythonw.exe':exe=exe.with_name('python.exe')
            process=subprocess.Popen([str(exe),'-u',script],cwd=folder,env=env,stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=os.name!='nt',
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            process_tree.attach(process)
            item=dict(id=jid,unit=key,attempt=aid,status='running',output='',process=process,folder=folder,
                      checking=bool(check),source=source,start=time.monotonic())
            if self.store and attempt:
                try:self.store.start_run(item,attempt,check)
                except Exception:
                    process_tree.stop(process)
                    process.wait()
                    process.stdout.close()
                    raise
            self.items[jid]=item
            item['worker']=threading.Thread(target=copy_context().run,args=(self.worker,item),daemon=True)
            item['worker'].start()
            return self.public(jid)

    def worker(self,item):
        p=item['process']
        def timeout():
            if p.poll() is None:
                item['reason']='timeout'
                process_tree.stop(p)
        timer=threading.Timer(60 if item['unit'].startswith('P.') else 20,timeout)
        timer.daemon=True
        timer.start()
        try:
            buf=b''
            while data:=p.stdout.read1(8192):
                buf=(buf+data)[-65536:]
                item['output']=buf.decode('utf-8','replace')
            rc=p.wait()
            status=item.get('reason') or ('ok' if rc==0 else 'error')
        except OSError as err:
            item['output']+=str(err)
            status='error'
        finally:
            timer.cancel()
            process_tree.close_descendants(p)
            p.stdout.close()
        item['duration']=round(time.monotonic()-item['start'],3)
        # Remain busy until the durable result is visible, even with no polling tab.
        try:
            item['plots']=_plots(item['folder'])
            result=dict(self.public(item['id']),status=status)
            if self.store:
                self.store.finish_run(result)
                self.store.log(item['unit'],'run',item['duration'])
            (item['folder']/'output.txt').write_text(item['output'],encoding='utf8')
            (item['folder']/'run.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
            item.update(result)
        except Exception as exc:
            item.update(status='error',output='Ошибка записи результата: '+str(exc),write_error=True)
        if self.store and self.store.journal:
            code=None
            # A completed interpreter process may still yield a failed assessment.
            if status=='error' or item.get('write_error'):
                line=(item['output'].strip().splitlines() or [''])[-1]
                code='OSError' if item.get('write_error') else exception_name(line.partition(':')[0])
            self.store.journal.write('run',unit=item['unit'],status=status,duration=item['duration'],
                                     checking=item['checking'],job=item['id'],code=code)

    def public(self,jid):
        item=self.items[jid]
        out={k:v for k,v in item.items() if k not in ('process','folder','source','start','worker')}
        out.setdefault('plots',[])
        return out

    def stop(self,jid):
        j=self.items[jid]
        if j['process'].poll() is None:
            j['reason']='cancelled'
            process_tree.stop(j['process'])
        return self.public(jid)

    def close(self):
        # Flush the last output and status before the tray process exits.
        with self.lock:
            for jid in list(self.items):self.stop(jid)
            for item in self.items.values():
                if item['worker'].is_alive():item['worker'].join(timeout=3)
