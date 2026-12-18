"""Renumber lessons consistently across the course, its engines, UI and tests.

Usage: python -m tools.renumber 01.03=01.04 01.04=01.05 ...
All pairs are applied simultaneously, so permutations are safe.
Planning documents in docs/ are not touched: they already use the target ids.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [*ROOT.glob('mlcourse/*.py'), *ROOT.glob('mlcourse/experiments/*.py'),
         *ROOT.glob('mlcourse/ui/*.js'), *ROOT.glob('mlcourse/course/*'),
         *ROOT.glob('tests/*.py'), *ROOT.glob('tools/*.py')]


def renumber(mapping):
    if not mapping:
        return []
    pattern = re.compile(r'(?<![\w.])(' + '|'.join(re.escape(k) for k in mapping) + r')(?![\w.]|\.\d)')
    changed = []
    for path in FILES:
        if not path.is_file() or path.name == 'renumber.py' or path.suffix in ('.png', '.gz'):
            continue
        text = path.read_text(encoding='utf8')
        new = pattern.sub(lambda m: mapping[m.group(1)], text)
        if new != text:
            path.write_text(new, encoding='utf8', newline='')
            changed.append(path.relative_to(ROOT))
    return changed


if __name__ == '__main__':
    pairs = dict(arg.split('=') for arg in sys.argv[1:])
    for p in renumber(pairs):
        print(p)
