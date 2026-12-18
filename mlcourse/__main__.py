import argparse
import json
import os
from pathlib import Path

def home_path():
    root=Path.home()/'Documents'
    if os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                root=Path(os.path.expandvars(winreg.QueryValueEx(k,'Personal')[0]))
        except OSError:pass
    return root/'MLCourse'


def main():
    parser=argparse.ArgumentParser(description='MLCourse · локальная лаборатория машинного обучения')
    from . import __version__
    parser.add_argument('--version',action='version',version=f'mlcourse {__version__}')
    parser.add_argument('action',nargs='?',default='ui',choices=['ui','demo','doctor','status','pilot','report','list','help'])
    parser.add_argument('option',nargs='?',default='')
    parser.add_argument('--home',type=Path)
    parser.add_argument('--launcher-ready',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--no-tray',action='store_true',help='Работать в терминале без значка Windows')
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    ns=parser.parse_args()
    fragment={'demo':'demo/01.06','help':'help'}.get(ns.action,ns.option)
    if os.name=='nt':
        from .winlauncher import managed,launch
        installed,profile=managed()
        if profile and ns.home is None: ns.home=Path(profile)
    if ns.home is None:ns.home=home_path()
    if (os.name=='nt' and ns.action in ('ui','demo','help') and not ns.port
            and not (ns.no_browser or ns.no_tray or ns.launcher_ready)):
        import subprocess
        try:
            launch(ns.home,fragment,installed)
            return
        except (OSError,subprocess.CalledProcessError) as exc:
            print('Запуск без значка Windows.',exc)
    from .courseware import validate,UNITS
    if ns.action=='list':
        for k,v in UNITS.items():print(k,v['title'])
    elif ns.action=='doctor':
        errors=validate()
        for error in errors:print(error)
        print(f'{len(UNITS)} занятий. Замечаний: {len(errors)}')
        if errors:raise SystemExit(1)
    elif ns.action in ('status','pilot','report'):
        from .storage import Store
        db=Store(ns.home)
        if ns.action=='status':print(db.progress())
        if ns.action=='report':print(json.dumps(db.report(),ensure_ascii=False))
        if ns.action=='pilot':
            file=db.home/'progress'/'pilot.on'
            if ns.option=='on':file.touch()
            if ns.option=='off':file.unlink(missing_ok=True)
            if ns.option=='export':print(json.dumps(db.report()['events'],ensure_ascii=False))
            else:print('on' if file.exists() else 'off')
    else:
        from .server import serve
        serve(ns.home,ns.port,not ns.no_browser and not ns.launcher_ready,fragment,ns.launcher_ready)

if __name__=='__main__':main()
