"""Module 00 checks. Imported only in the learner's subprocess."""
from copy import deepcopy
from math import isclose
from pathlib import Path
from random import Random
import traceback


def cases(item, seed, variant):
    rng = Random(f'{item}/{seed}/{variant}')
    x = rng.randint(2, 8) + variant
    if item == 'py_read':
        for value in (x + .25, -x - .5, 0.):
            yield (f'  {value} C  ',), value
    elif item == 'py_interval':
        for value, expected in ((x, True), (x+2, False), (x-.5, False), (x+1, True)):
            yield (value, x, x+2), expected
    elif item == 'py_ratio':
        for a,b in ((x,x+5),(1,3),(0,17),(12,12)):
            yield (a,b), round(a/b,2)
    elif item in ('py_lengths', 'py_lines'):
        for index, (text, lengths) in enumerate((
            ('прибор\r\n\n'+'a'*x, [6,0,x]), ('', []), ('\n', [0]), ('да\nнет\nокно\n', [2,3,4]))):
            if item == 'py_lengths':
                yield (text,), lengths
            else:
                path = Path(f'показания_{index}.txt')
                path.write_bytes(text.encode('utf8'))
                yield (path, 3), [j+1 for j,length in enumerate(lengths) if length > 3]
    elif item == 'py_zip':
        yield (['C','T','C'],[7,x,3]), {'C':3,'T':x}
        yield (['v','x'],[0,2]), {'v':0,'x':2}
        yield ([],[]), {}
    elif item in ('py_center','py_means','py_pairs'):
        import numpy as np
        for n,d in ((4,3),(3,2),(2,5),(1,2)):
            if item == 'py_pairs':
                a = np.array(rng.sample(range(20),n))
                b = np.array(rng.sample(range(20),n))
                yield (a,b[:,None]), a-b
            else:
                X = np.array(rng.sample(range(-15,20),n*d),dtype=float).reshape(n,d)
                avg = np.sum(X,axis=0)/n
                yield (X,), avg if item=='py_means' else X-avg
    elif item in ('py_columns','py_order','py_ids'):
        import pandas as pd
        for order in ([1,2,0],[0,2,1],[0,1,2]):
            ids = rng.sample(range(11,99),3)
            X = pd.DataFrame({'u':[1,4,0],'v':[5,0,x],'w':[x,7,9]},index=ids)
            y = pd.Series([1,0,1],index=ids,name='label')
            new = [ids[j] for j in order]
            if item == 'py_columns':
                columns = [['v','u'],['u'],['w','v','u']][order.index(1)]
                yield (X, columns), X.loc[:,columns]
            elif item == 'py_order':
                yield (X,y,order), (X.loc[new],y.loc[new])
            else:
                yield (X,y.loc[new]), [i for i in range(len(ids)) if ids[i]!=new[i]]
    else:
        raise ValueError(item)


class Mistake(Exception):
    pass


def compare(got, expected):
    if type(got) is not type(expected):
        raise Mistake('type', f'Верните {type(expected).__name__}. Получен тип {type(got).__name__}.')
    if isinstance(expected, tuple):
        if len(got)!=len(expected):
            raise Mistake('shape','Нужна пара из таблицы и серии.')
        for part, ref in zip(got,expected):
            compare(part,ref)
        return
    if hasattr(expected,'shape'):
        if expected.shape!=got.shape:
            raise Mistake('shape',f'Получена форма {got.shape}. Ожидается {expected.shape}.')
        if hasattr(expected,'equals'):
            if not got.index.equals(expected.index):
                raise Mistake('value',f'Сверьте индексы. Ожидается порядок {expected.index.tolist()}.')
            if hasattr(expected,'columns') and not got.columns.equals(expected.columns):
                raise Mistake('value',f'Сверьте порядок столбцов {expected.columns.tolist()}.')
            ok = got.equals(expected)
        else:
            import numpy as np
            if got.dtype.kind not in 'iuf':
                raise Mistake('type','Элементы массива должны быть числами.')
            ok = np.allclose(got,expected,rtol=1e-6,atol=1e-8)
    elif isinstance(expected,float):
        ok = isclose(got,expected,abs_tol=1e-8)
    else:
        ok = got==expected
    if not ok:
        raise Mistake('value',f'Получено {got!r}.\nОжидается {expected!r}.')


def run(item, seed, variant):
    from .prep import TASKS
    try:
        from solution import solve
    except SyntaxError:
        traceback.print_exc()
        print('PREP:syntax')
        raise SystemExit(1)
    except Exception:
        traceback.print_exc()
        print('PREP:runtime')
        raise SystemExit(1)
    for args,expected in cases(item,seed,variant):
        original = deepcopy(args)
        code = None
        try:
            got = solve(*args)
            compare(got,expected)
            try:
                compare(args,original)
            except Mistake:
                raise Mistake('value','Входные данные изменились. Верните отдельный результат.')
        except Mistake as error:
            code, message = error.args
            print(message)
        except Exception:
            code='runtime'
            traceback.print_exc()
        if code:
            print('Проверочный вход:', *original, sep='\n')
            if item=='py_lines':
                print('Строки:',repr(original[0].read_text(encoding='utf-8')))
            print(TASKS[item].hint)
            print('PREP:'+code)
            raise SystemExit(1)
    print('Проверка пройдена. Форма, значения и исходные данные сверены на других примерах.')
    print('PREP:ok')
