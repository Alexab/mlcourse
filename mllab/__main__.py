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
    return root/'MLLab'


def main():
    parser=argparse.ArgumentParser(description='MLLab · локальная лаборатория машинного обучения')
    parser.add_argument('action',nargs='?',default='ui',choices=['ui','demo','doctor','status','pilot','report','list','help'])
    parser.add_argument('option',nargs='?',default='')
    parser.add_argument('--home',type=Path,default=home_path())
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    ns=parser.parse_args()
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
        serve(ns.home,ns.port,not ns.no_browser,{'demo':'demo/01.05','help':'help'}.get(ns.action,ns.option))

if __name__=='__main__':main()
