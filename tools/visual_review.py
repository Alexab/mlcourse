"""Check the slide ledger against the course and (optionally) the original files."""
import argparse
import csv
import hashlib
import re
import struct
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
from collections import Counter
from pathlib import Path

from .audit_lectures import NUMBERS, ROOT, inspect


def verify(frames=None):
    data = ROOT / 'mlcourse' / 'course'
    units = tomllib.loads((data / 'catalog.toml').read_text(encoding='utf8'))['unit']
    ids = {u['id'] for u in units}
    owners = {page:u['id'] for u in units for page in u['slides']}
    assert len(owners) == sum(len(u['slides']) for u in units) == 706
    matrix = {}
    text = (ROOT / 'docs' / 'COVERAGE.md').read_text(encoding='utf8')
    for no, part in re.findall(r'## (\d\d) ·(.*?)(?=## |\Z)', text, re.S):
        for i, flag, key in re.findall(r'^\|(\d+)\|(да|нет)\|[^|]+\|([^|]+)', part, re.M):
            page = f'{no}/{i}'
            assert page not in matrix and owners[page] == key, page
            matrix[page] = flag == 'да'
    assert matrix.keys() == owners.keys()
    with (data / 'slide_review.tsv').open(encoding='utf8', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    assert [r['slide'] for r in rows] == list(matrix)
    counts = Counter()
    expected = set()
    for r in rows:
        page = r['slide']
        no, pos = page.split('/')
        assert no in NUMBERS and r['unit'] == owners[page], page
        assert r['visible'] == str(int(matrix[page])), page
        assert r['study'] in ids or r['study'] == '-', page
        assert r['topic'].strip() and re.fullmatch('[a-f0-9]{64}', r['png_sha256']), page
        counts['slides'] += 1
        counts['visible' if matrix[page] else 'hidden'] += 1
        counts['context' if r['study'] == '-' else 'topic'] += 1
        if r['study'] not in ('-', r['unit']):
            counts['cross-reference'] += 1
        if frames:
            path = frames / no / f'{int(pos):03d}.png'
            expected.add(path)
            blob = path.read_bytes()
            assert blob.startswith(b'\x89PNG\r\n\x1a\n'), path
            assert struct.unpack('>II', blob[16:24]) == (1440,1080), path
            assert hashlib.sha256(blob).hexdigest() == r['png_sha256'], path
    if frames:
        assert set(frames.glob('[0-9][0-9]/*.png')) == expected
        counts['verified PNG'] = len(expected)
    return dict(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, help='Root of original PPTX decks')
    parser.add_argument('--frames', type=Path, help='Original PowerPoint PNG export folder')
    args = parser.parse_args()
    if args.folder:
        inspect(args.folder)
    print(verify(args.frames))
