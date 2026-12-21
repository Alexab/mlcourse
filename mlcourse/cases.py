"""Independent, reproducible cross-validation demonstrations on the local tables."""
from functools import lru_cache
import warnings
from scipy.linalg import LinAlgWarning

import numpy as np
from sklearn.base import clone
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis,QuadraticDiscriminantAnalysis
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold,StratifiedKFold,TimeSeriesSplit
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

from .datasets import table,xy
from .experiments import clean


CASES={
    'ai4i':('AI4I · отказы','01.02 01.07 03.08 03.10 06.02 08.08',
            'Можно ли снизить стоимость диагностики при падении accuracy? Сначала оцените молчание, затем сравните пороги. Тип оборудования кодируется тремя индикаторами. Идентификаторы и признаки видов отказа исключены. Это синтетические данные.'),
    'robot2':('Робот · 2 датчика','01.06 01.08 02.03 05.05',
              'Вычислите число повторов измерений. Сравните дерево глубины 3 со схемами по группам и по порядку строк. Ни одна из них не воспроизводит поездку по новому коридору.'),
    'robot4':('Робот · 4 датчика','01.02 02.03 05.05',
              'Те же наблюдения представлены четырьмя расстояниями. Измените представление, оставив способ контроля и модель прежними.'),
    'robot24':('Робот · 24 датчика','02.01 02.02 05.05 05.08',
               'Проверьте, выигрывает ли kNN от увеличения размерности. Повторите для дерева. Объясните различие в используемых признаках.'),
    'meter':('Расходомер D','01.07 03.11 06.07 06.08 06.09',
             'У прибора 43 признака и 180 наблюдений. Сопоставьте регуляризованные LDA и QDA. Найдите класс с наибольшей долей пропусков.'),
    'iot':('Industrial IoT','01.05 01.06 05.08 08.08',
           'Сначала обучите постоянное правило. Сопоставьте его с лесом на тех же блоках. Укажите, какое значение качества относится к обучению и что можно заключить из проверки.')
}


@lru_cache(maxsize=24)
def estimate(name,kind,split,depth):
    x,y=xy(name)
    if name=='ai4i':
        # The three categories are specified by the design of the dataset.
        v=x.pop('Type')
        for category in 'LMH':x[category]=(v==category).astype(float)
    names=list(x.columns)
    unique=len(x.drop_duplicates())
    X=x.to_numpy(dtype=float)
    y=y.to_numpy()
    classes=np.unique(y)
    if name.startswith('robot') and split=='group':
        ids=np.unique(X,axis=0,return_inverse=True)[1]
        sets=GroupKFold(5).split(X,y,ids)
    elif name.startswith('robot') and split=='time':
        sets=TimeSeriesSplit(5).split(X)
    elif split=='random':
        sets=StratifiedKFold(5,shuffle=True,random_state=42).split(X,y)
    else:raise ValueError('Недоступная схема контроля')
    base={
        'const':DummyClassifier(strategy='most_frequent'),
        'knn':make_pipeline(StandardScaler(),KNeighborsClassifier(5)),
        'tree':DecisionTreeClassifier(max_depth=depth,random_state=42),
        'logit':make_pipeline(StandardScaler(),LogisticRegression(max_iter=1500,random_state=42)),
        'forest':RandomForestClassifier(n_estimators=60,random_state=42,n_jobs=1),
        'lda':make_pipeline(StandardScaler(),LinearDiscriminantAnalysis(solver='lsqr',shrinkage='auto')),
        'qda':make_pipeline(StandardScaler(),QuadraticDiscriminantAnalysis(reg_param=.2))
    }[kind]
    blocks=[]
    low_rank=False
    rules=''
    for i,(tr,va) in enumerate(sets):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always',LinAlgWarning)
            clf=clone(base).fit(X[tr],y[tr])
            low_rank|=any(issubclass(w.category,LinAlgWarning) for w in caught)
            for w in caught:
                if not issubclass(w.category,LinAlgWarning):warnings.warn(w.message,w.category)
        def outputs(idx):
            f=clf.predict_proba(X[idx])[:,1] if name=='ai4i' else clf.predict(X[idx])
            return y[idx],f
        blocks.append((outputs(tr),outputs(va)))
        if i==0 and kind=='tree':
            rules=export_text(clf,feature_names=names,max_depth=3,decimals=4)
    return blocks,classes,unique,rules,low_rank


def compare(name,kind='const',split='random',depth=5,threshold=.5,cost=8):
    if name not in CASES:raise ValueError('Неизвестная выборка')
    depth=max(1,min(10,int(depth)))
    threshold=max(0,min(1,float(threshold)))
    cost=max(1,min(100,int(cost)))
    blocks,classes,unique,rules,low_rank=estimate(name,kind,split,depth)
    rows=[]
    confusion=np.zeros((len(classes),len(classes)),dtype=int)
    for i,parts in enumerate(blocks):
        scores=[]
        for y,p in parts:
            answer=(p>=threshold).astype(int) if name=='ai4i' else p
            scores.append(accuracy_score(y,answer))
        rows.append([i+1,len(parts[0][0]),len(y),*scores,f1_score(y,answer,average='macro',labels=classes,zero_division=0)])
        confusion+=confusion_matrix(y,answer,labels=classes)
    stats=dict(zip(['Обучение','Контроль','Macro-F1'],np.mean(np.array(rows)[:,3:],axis=0)))
    stats['Уникальных строк X']=unique
    if name=='ai4i':
        tn,fp,fn,tp=confusion.ravel()
        data=table(name)
        stats.update({'Recall отказов':tp/(tp+fn),'FP':fp,'FN':fn,'Стоимость':fp+cost*fn,
                      'Расхождений с суммой':int((data.iloc[:,9:].sum(axis=1)!=data.iloc[:,8]).sum()),
                      'Расхождений меток':int((data.iloc[:,9:].any(axis=1)!=data.iloc[:,8]).sum())})
    return clean(dict(metrics=stats,rows=rows,matrix=confusion,classes=classes.tolist(),rules=rules,
                      lowRank=low_rank,source='robot' if name.startswith('robot') else name))


CASE_QUESTIONS={
    'ai4i':[
        {
            'id':'q1',
            'type':'number',
            'prompt':'Сколько записей в выборке AI4I имеют расхождение между общей меткой отказа и индикатором «хотя бы один вид отказа»?',
            'expected':27.0,
            'tol':0.01,
            'why':'Логическое ИЛИ даёт 27 расхождений. Сумма индикаторов даёт 51. В 24 строках отмечено несколько видов отказа, поэтому сумма превышает единицу.',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'Почему для случайного леса снижение порога тревоги с 0,5 до 0,2 уменьшает стоимость диагностики с 1268 до 701, хотя accuracy снижается?',
            'options':[
                'Один пропуск отказа (FN) стоит в 8 раз дороже ложной тревоги (FP), поэтому рост recall окупает дополнительные ложные тревоги',
                'При снижении порога деревья переобучаются реже и глубина уменьшается',
                'Порог 0,2 отключает стандартное масштабирование и обнуляет все ошибки FN',
            ],
            'expected':0,
            'why':'При цене пропуска 8 выгоднее поймать больше реальных отказов ценой нескольких ложных тревог.',
        },
    ],
    'robot2':[
        {
            'id':'q1',
            'type':'number',
            'prompt':'Сколько уникальных векторов признаков X содержится в наборе «Робот · 2 датчика»?',
            'expected':5177.0,
            'tol':0.5,
            'why':'В наборе 5177 уникальных строк X при общем числе измерений 5456.',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'Почему случайное разбиение завышает оценку обобщения на данных робота по сравнению с групповым и временным контролем?',
            'options':[
                'Повторные измерения одного положения попадают одновременно в обучение и контроль (утечка)',
                'При групповом контроле дерево обучается только на одном датчике',
                'Случайное разбиение усредняет больше пяти блоков',
            ],
            'expected':0,
            'why':'Повторяющиеся наблюдения одного состояния должны оставаться в одном блоке, иначе модель запоминает конкретные точки.',
        },
    ],
    'robot4':[
        {
            'id':'q1',
            'type':'number',
            'prompt':'Сколько уникальных векторов признаков X в наборе «Робот · 4 датчика»?',
            'expected':5406.0,
            'tol':0.5,
            'why':'При 4 датчиках число уникальных строк X возрастает до 5406.',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'Как меняется качество QDA на контроле при переходе от 2 датчиков к 4 (случайное разбиение)?',
            'options':[
                'Accuracy контроля растёт с 0,760 до 0,864 благодаря дополнительным направлениям',
                'QDA выдаёт вырожденную ковариацию (lowRank) и опускается ниже константы',
                'Accuracy падает из-за равенства уникальных строк в обучении и контроле',
            ],
            'expected':0,
            'why':'Дополнительные два датчика дают разделяющую геометрию классов для квадратичной границы.',
        },
    ],
    'robot24':[
        {
            'id':'q1',
            'type':'number',
            'prompt':'Какова accuracy контроля для 5 соседей (kNN) на 24 датчиках (округлите до двух знаков, например 0,86)?',
            'expected':0.86,
            'tol':0.015,
            'why':'На 24 датчиках 5-NN даёт accuracy контроля около 0,860 (против 0,987 на 2 датчиках).',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'Почему при переходе от 2 к 24 датчикам точность kNN падает заметнее, чем у случайного леса?',
            'options':[
                'Евклидовы расстояния сближаются с ростом размерности, а лес выбирает информативные пороги по отдельным датчикам',
                'kNN в сравнении не стандартизует признаки перед вычислением расстояний',
                'Случайный лес игнорирует схему разбиения и обучается на всех строках',
            ],
            'expected':0,
            'why':'Проклятие размерности размывает расстояния для метрических методов, тогда как деревья используют отбор признаков.',
        },
    ],
    'meter':[
        {
            'id':'q1',
            'type':'choice',
            'prompt':'Почему QDA выводит предупреждение о вырожденности ковариации (lowRank) на наборе «Расходомер D»?',
            'options':[
                'В классах меньше независимых наблюдений (23–55 строк, ранг 23–35), чем 43 признака, поэтому выборочные ковариации вырождены',
                'LDA и QDA применимы только для задач с двумя классами',
                'В выборке расходомера отсутствуют числовые признаки',
            ],
            'expected':0,
            'why':'При 43 признаках и 23–55 наблюдениях на класс ранг меньше размерности, и без сильной регуляризации оценка ковариации неустойчива.',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'Какая дискриминантная модель устойчивее на «Расходомере D» и почему?',
            'options':[
                'LDA со сжатием (shrinkage="auto") и общей ковариацией: ~0,883 на контроле против ~0,617 у QDA',
                'QDA с добавкой 0,2 всегда превосходит LDA при малом числе наблюдений',
                'Константное правило точнее LDA из-за высокой размерности',
            ],
            'expected':0,
            'why':'Общая матрица ковариации с автоматическим сжатием оценивается по всем обучающим примерам сразу и не вырождается.',
        },
    ],
    'iot':[
        {
            'id':'q1',
            'type':'number',
            'prompt':'Какую долю верных ответов на контроле показывает случайный лес (60 деревьев) на наборе Industrial IoT?',
            'expected':0.56,
            'tol':0.01,
            'why':'На контроле случайный лес получает ровно 0,56 (ниже константного правила 0,609).',
        },
        {
            'id':'q2',
            'type':'choice',
            'prompt':'О чём говорит сочетание accuracy обучения 1,00 и контроля 0,56 у случайного леса (ниже константы 0,609)?',
            'options':[
                'О сильном переобучении: лес запоминает обучающие блоки, но не переносит правило на контроль',
                'О недообучении: 60 деревьев недостаточно для запоминания обучающих данных',
                'Об идеальном обобщении благодаря низкой дисперсии ансамбля',
            ],
            'expected':0,
            'why':'Нулевая ошибка на обучении при провале на контроле — классический признак переобучения на шумных признаках.',
        },
    ],
}


def public_questions():
    out={}
    for name,items in CASE_QUESTIONS.items():
        rows=[]
        for q in items:
            item={'id':q['id'],'type':q['type'],'prompt':q['prompt']}
            if q['type']=='choice':
                item['options']=list(q['options'])
            rows.append(item)
        out[name]=rows
    return out


def check_questions(name,answers):
    if name not in CASES:
        raise ValueError('Неизвестная выборка')
    if not isinstance(answers,dict):
        raise ValueError('Ожидается словарь ответов')
    items=CASE_QUESTIONS[name]
    verdict=[]
    why=[]
    for q in items:
        raw=answers.get(q['id'],'')
        if q['type']=='number':
            try:
                val=float(str(raw).strip().replace(',','.'))
                ok=np.isfinite(val) and abs(val-q['expected'])<=q['tol']
            except (TypeError,ValueError):
                ok=False
        else:
            ok=False
            if isinstance(raw,int) and not isinstance(raw,bool):
                ok=(raw==q['expected'])
            else:
                s=str(raw).strip()
                if s.isdigit():
                    ok=(int(s)==q['expected'])
                elif s in q['options']:
                    ok=(q['options'].index(s)==q['expected'])
        verdict.append(bool(ok))
        why.append(q['why'] if ok else 'Проверьте расчёт на вкладке кейсов и пересчитайте ответ.')
    return {'name':name,'verdict':verdict,'why':why,'passed':all(verdict)}
