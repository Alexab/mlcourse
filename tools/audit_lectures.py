"""Verify the original deck sequence, visibility and syllabus references locally."""
import argparse
import hashlib
import posixpath
import re
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
NUMBERS='00 01 02 03 04 05 06 07 08 09 11'.split()


def inspect(folder,topics=False):
    catalog=tomllib.loads((ROOT/'mlcourse/course/catalog.toml').read_text(encoding='utf-8'))['unit']
    ref=Counter(slide for u in catalog for slide in u['slides'])
    owners={slide:u for u in catalog for slide in u['slides']}
    names=re.findall(r'([\w.-]+\.pptx) · (\d+) видимых из (\d+)',(ROOT/'docs/COVERAGE.md').read_text(encoding='utf-8'))
    assert len(names)==len(NUMBERS)
    matrix={}
    for no,part in re.findall(r'## (\d\d) ·(.*?)(?=## |\Z)',(ROOT/'docs/COVERAGE.md').read_text(encoding='utf-8'),re.S):
        for i,yes,tag,key in re.findall(r'^\|(\d+)\|([^|]+)\|([^|]+)\|([^|]+)',part,re.M):
            assert f'{no}/{i}' not in matrix
            matrix[f'{no}/{i}']=(yes=='да',tag,key)
    actual=set()
    counts=Counter()
    for no,(name,visible,total) in zip(NUMBERS,names):
        paths=list(folder.rglob(name))
        assert len(paths)==1,paths
        p=paths[0]
        with zipfile.ZipFile(p) as deck:
            slides=ET.fromstring(deck.read('ppt/presentation.xml')).find('{*}sldIdLst')
            rel={r.get('Id'):r.get('Target') for r in ET.fromstring(deck.read('ppt/_rels/presentation.xml.rels'))}
            n=0
            for i,sid in enumerate(slides,1):
                rid=next(v for k,v in sid.attrib.items() if k.endswith('}id'))
                page=ET.fromstring(deck.read(posixpath.normpath(posixpath.join('ppt',rel[rid])).lstrip('/')))
                shown=page.get('show','1').lower() not in ('false','0','off')
                n+=shown
                key=f'{no}/{i}'
                actual.add(key)
                u=owners[key]
                marked,decision,lesson=matrix[key]
                assert ref[key]==1 and lesson==u['id'] and marked==shown,(key,u['id'])
                if shown and no not in ('00','09'):
                    assert u['route']=='core' and lesson.startswith(no+'.'),(key,u['id'])
                    counts['visible core']+=1
                elif shown and no=='09':
                    # Lecture 09 has no module: its slides are distributed over other lessons.
                    assert not lesson.startswith('09.'),(key,u['id'])
                    counts['visible distributed']+=1
                elif shown:
                    assert u['route']=='extra'
                    counts['visible extra']+=1
                else:
                    assert decision in ('Дополнение','Навигация','Обновить'),(key,decision)
                    counts['hidden linked to '+u['route']]+=1
                if topics:
                    title=' '.join(t.text or '' for t in page.iterfind('.//{*}t'))
                    print(key,u['id'],title[:65])
            assert (n,len(slides))==(int(visible),int(total))
        print(no,n,len(slides)-n,len(slides),hashlib.sha256(p.read_bytes()).hexdigest()[:16])
    assert actual==set(ref)==set(matrix)
    print(dict(counts))


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('folder',type=Path)
    arg.add_argument('--topics',action='store_true',help='Print short headings only to the local terminal')
    args=arg.parse_args()
    inspect(args.folder,args.topics)
