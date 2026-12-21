"""Conceptual multiple-choice questions with an explanation for every option.

The bank lives in course/choices/*.toml (core modules 01..08, 11 and extra modules 00, X). Options are
shuffled per attempt; the correct option and the explanations stay on the server until an answer arrives.
"""
import hashlib
import random
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent/'course'


def _load():
    bank = {}
    items = [q for path in sorted((ROOT/'choices').glob('*.toml'))
             for q in tomllib.loads(path.read_text(encoding='utf8'))['q']]
    for item in items:
        options = [(o['text'], bool(o.get('correct', False)), o['why']) for o in item['options']]
        bank.setdefault(item['lesson'], []).append((item['question'], options))
    return bank


BANK = _load()


def version(key):
    return hashlib.sha256(repr(BANK.get(key, [])).encode()).hexdigest()[:12]


def _order(key, seed, i):
    options = BANK[key][i][1]
    order = list(range(len(options)))
    random.Random(f'choice/{key}/{seed}/{i}').shuffle(order)
    return order


def public(key, seed):
    """Questions and shuffled option texts, without the answer."""
    out = []
    for i, (question, options) in enumerate(BANK.get(key, [])):
        out.append(dict(question=question, options=[options[j][0] for j in _order(key, seed, i)]))
    return out


def correct(key, seed):
    """Shuffled positions of the correct options: used by tests and examples."""
    return {str(i): _order(key, seed, i).index(next(j for j, o in enumerate(opts) if o[1]))
            for i, (_, opts) in enumerate(BANK.get(key, []))}


def check(key, seed, answers):
    """Verdicts and the explanation of every chosen option."""
    verdict, why = [], []
    answers = answers if isinstance(answers, dict) else {}
    for i, (_, options) in enumerate(BANK.get(key, [])):
        order = _order(key, seed, i)
        val = answers.get(str(i))
        try:
            if isinstance(val, bool):
                raise TypeError
            pos = int(val)
            if pos < 0:
                raise IndexError
            picked = options[order[pos]]
        except (TypeError, ValueError, IndexError):
            verdict.append(False)
            why.append('Выберите вариант ответа.')
            continue
        verdict.append(picked[1])
        why.append(picked[2])
    return verdict, why
