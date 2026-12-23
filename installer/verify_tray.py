"""Black-box check of the actual Windows launcher against a disposable student profile."""
from pathlib import Path
import tempfile
import json
import re
import subprocess
import time
import urllib.request
import urllib.error
import sys

BASE=Path(__file__).resolve().parents[1]


def wait(check, timeout=30):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        result=check()
        if result:
            return result
        time.sleep(.15)
    raise TimeoutError('No response from test launcher')


def icon_registered(pid):
    """Ask the Windows shell for the NotifyIcon belonging to this launcher only."""
    import ctypes as c
    from ctypes import wintypes as w
    class Icon(c.Structure):
        _fields_=[('size',w.DWORD),('window',w.HWND),('uid',w.UINT),('guid',c.c_byte*16)]
    rect=w.RECT()
    found=[]
    user32=c.WinDLL('user32')
    shell=c.WinDLL('shell32')
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def inspect(hwnd,_):
        owner=w.DWORD()
        user32.GetWindowThreadProcessId(w.HWND(hwnd),c.byref(owner))
        if owner.value==pid:
            for uid in range(1,5):
                ident=Icon(c.sizeof(Icon),hwnd,uid)
                if shell.Shell_NotifyIconGetRect(c.byref(ident),c.byref(rect))>=0:
                    found.append((rect.left,rect.top,rect.right,rect.bottom))
                    return False
        return True
    user32.EnumWindows(inspect,0)
    return found


def verify(target):
    launcher=target/'launcher.exe'
    with tempfile.TemporaryDirectory(prefix='MLCourse тест ') as name:
        home=Path(name)
        log=home/'logs/learn-launcher.log'
        def send(command):
            return subprocess.run([launcher,command,home],timeout=15,creationflags=subprocess.CREATE_NO_WINDOW).returncode
        def page():
            if child.poll() is not None:
                raise RuntimeError(f'launcher exit {child.returncode}: '+(log.read_text(encoding="utf-8-sig") if log.exists() else 'no log'))
            if log.is_file():
                return re.search(r'http://127\.0\.0\.1:\d+/',log.read_text(encoding='utf-8-sig'))

        for cycle in range(2):
            if log.exists():log.rename(log.with_name('before.log'))
            child=subprocess.Popen([launcher,'background',home],creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                url=wait(page).group(0)
                print('Shell NotifyIcon',wait(lambda:icon_registered(child.pid),5),flush=True)
                html=urllib.request.urlopen(url,timeout=10).read().decode()
                session=re.search('name="session" content="([^"]+)',html)[1]
                def api(op,**b):
                    req=urllib.request.Request(url+'api/'+op,json.dumps(b).encode(),{'X-MLCourse':session})
                    return json.load(urllib.request.urlopen(req,timeout=15))
                try:
                    import tomllib
                except ModuleNotFoundError:  # Python 3.10
                    import tomli as tomllib
                catalog=tomllib.loads((BASE/'mlcourse/course/catalog.toml').read_text(encoding='utf8'))
                course=api('course')
                assert [u['id'] for u in course['units']]==[u['id'] for u in catalog['unit']] and course['tray']
                assert send('background')==0
                assert log.read_text(encoding='utf-8-sig').count('http://127.0.0.1:')==1
                assert session not in log.read_text(encoding='utf-8-sig')
                if cycle:
                    api('shutdown')
                else:
                    key='00.01'
                    opened=api('open',unit=key)
                    b=dict(unit=key,aid=opened['attempt']['id'],slot=opened['prep']['slot'])
                    saved=api('save',**b,text='import time\nprint(1)\ntime.sleep(17)\n',hash=opened['source']['hash'])
                    job=api('run',**b,hash=saved['hash'])
                    assert job['status']=='running'
                    try:
                        api('reset',confirm='СБРОС')
                        raise AssertionError('reset during active work')
                    except urllib.error.HTTPError as e:
                        assert e.code==400
                    assert send('stop')==0
                    wait(lambda:api('job',job=job['id'],**b)['status']=='cancelled',10)
                    assert send('exit')==0
                assert child.wait(timeout=20)==0
                assert list((home/'projects').rglob('main.py'))
            finally:
                if child.poll() is None:
                    send('exit')
                    child.wait(timeout=20)
        print('Tray OK: readiness, duplicate, running/reset guard, stop, exit, relaunch, browser shutdown')


if __name__=='__main__':
    verify(BASE/'artifacts'/('MLCourse Класс № 3 '+(sys.argv[1] if len(sys.argv)>1 else 'Offline')))
