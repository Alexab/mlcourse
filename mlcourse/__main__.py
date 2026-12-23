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
    parser=argparse.ArgumentParser(description='ML Course · локальная лаборатория машинного обучения')
    from . import __version__
    parser.add_argument('--version',action='version',version=f'mlcourse {__version__}')
    parser.add_argument('action',nargs='?',default='ui',choices=['ui','demo','doctor','status','pilot','report','list','help','journal'])
    parser.add_argument('option',nargs='?',default='')
    parser.add_argument('--home',type=Path)
    parser.add_argument('--run',help='Код запуска для журнала')
    parser.add_argument('--since',help='Начало отбора записей журнала в формате ISO 8601')
    parser.add_argument('--until',help='Конец отбора записей журнала включительно')
    parser.add_argument('--file',dest='files',type=Path,action='append',help='Локальный файл JSONL для разбора. Можно указать несколько.')
    parser.add_argument('--include-name',action='store_true',help='Добавить имя при выгрузке журнала')
    parser.add_argument('--include-email',action='store_true',help='Добавить почту при выгрузке журнала')
    parser.add_argument('--launcher-ready',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--no-tray',action='store_true',help='Работать в терминале без значка Windows')
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    ns=parser.parse_args()
    fragment={'demo':'demo/01.07','help':'help'}.get(ns.action,ns.option)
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
    elif ns.action=='journal':
        from .journal import Journal
        log=Journal(ns.home,read_only=True)
        filters=dict(run=ns.run,since=ns.since,until=ns.until,files=ns.files)
        if ns.option=='path':print(log.folder)
        elif ns.option=='export':
            contact={}
            if ns.include_name or ns.include_email:
                if ns.files:parser.error('Контакты нельзя добавлять к внешним файлам')
                profile=json.loads((ns.home/'progress'/'profile.json').read_text(encoding='utf8'))
                if ns.include_name:contact['name']=profile.get('name')
                if ns.include_email:contact['email']=profile.get('email')
            print(log.export(**filters,contact=contact),end='')
        elif ns.option in ('full','technical','off','stop-all'):
            journal=Journal(ns.home)
            print(journal.configure('off' if ns.option=='stop-all' else ns.option,stop_all=ns.option=='stop-all')['mode'])
        elif ns.option=='state':print(json.dumps(log.state()))
        elif ns.option=='analyze':print(json.dumps(log.summary(**filters),ensure_ascii=False,indent=2))
        else:
            s=log.summary(**filters)
            print(f"Журнал · {s['total']} событий · {s['legacy']} в старом формате")
            print('Период',s['first'] or '—','…',s['last'] or '—')
            print('Качество записей',s['quality'],'· без отметки завершения',len(s['unclosed_runs']))
            for run,t in s['runs'].items():print('Запуск',run,t)
            print('События',', '.join(f'{k} {v}' for k,v in sorted(s['counts'].items())))
            print('API',s['api'],'· Python',s['python'])
            for label,stats in s['skills'].items():print(label,dict(stats))
            for r in s['problems']:
                print(r['t'],r['kind'],r.get('op') or r.get('what') or '',r.get('route') or r.get('unit') or '',r.get('code',''))
            for o in s['open']:
                # The last run may still be going: an open section there is not yet a fault.
                print('Открытый раздел',o['route'],'с',o['since'],'последняя запись',o['last'],'последнее действие',o.get('control','—'))
    else:
        from .server import serve
        serve(ns.home,ns.port,not ns.no_browser and not ns.launcher_ready,fragment,ns.launcher_ready)

if __name__=='__main__':main()
