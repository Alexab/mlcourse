"""Short-lived barrier between the installed tray, browser tabs and setup."""
import secrets
import threading
import time
from contextlib import contextmanager


class UpdateBarrier:
    def __init__(self):
        self.lock=threading.RLock()
        self.token=secrets.token_urlsafe(32)
        self.pages={}
        self.pending=''
        self.deadline=0
        self.closing=False
        self.active=0

    def expire(self):
        if self.pending and not self.closing and time.monotonic()>self.deadline:
            self.pending=''
            self.pages=dict.fromkeys(self.pages,'')

    def visit(self,b):
        with self.lock:
            self.expire()
            tab=b['tab']
            if b.get('leave'):
                self.pages.pop(tab,None)
            else:
                self.pages[tab]=b.get('ack','') if self.pending else ''
            return dict(request=self.pending,closing=self.closing)

    @contextmanager
    def operation(self,op):
        with self.lock:
            self.expire()
            if self.closing or self.pending and op in ('new','run','reset','save','check','reflection','diagnostic','compare','profile','storage'):
                raise ValueError('Идёт подготовка обновления. Подождите или отмените обновление в мастере.')
            self.active+=1
        try:yield
        finally:
            with self.lock:self.active-=1

    def prepare(self,action,request,jobs):
        with self.lock:
            self.expire()
            if not request or (self.pending and self.pending!=request) or self.closing:return 'busy'
            if action=='cancel':
                self.pending=''
                self.pages=dict.fromkeys(self.pages,'')
                return 'cancelled'
            if action=='prepare' and not self.pending:self.pending=request
            if self.pending!=request:return 'expired'
            self.deadline=time.monotonic()+8
            if self.active or any(j['status']=='running' for j in jobs.items.values()):return 'busy'
            if any(j.get('write_error') for j in jobs.items.values()):return 'write'
            if 'conflict' in self.pages.values():return 'conflict'
            if any(v!=request for v in self.pages.values()):return 'waiting'
            if action=='commit':self.closing=True
            return 'ready'
