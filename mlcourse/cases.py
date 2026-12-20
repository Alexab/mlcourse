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
    'ai4i':('AI4I · отказы','01.02 01.07 03.08 03.10 06.02 08.07',
            'Можно ли снизить стоимость диагностики при падении accuracy? Сначала оцените молчание, затем сравните пороги. Тип оборудования кодируется тремя индикаторами. Идентификаторы и признаки видов отказа исключены. Это синтетические данные.'),
    'robot2':('Робот · 2 датчика','01.06 01.08 02.03 05.05',
              'Вычислите число повторов измерений. Сравните дерево глубины 3 со схемами по группам и по порядку строк. Ни одна из них не воспроизводит поездку по новому коридору.'),
    'robot4':('Робот · 4 датчика','01.02 02.03 05.05',
              'Те же наблюдения представлены четырьмя расстояниями. Измените представление, оставив способ контроля и модель прежними.'),
    'robot24':('Робот · 24 датчика','02.01 02.02 05.05 05.08',
               'Проверьте, выигрывает ли kNN от увеличения размерности. Повторите для дерева. Объясните различие в используемых признаках.'),
    'meter':('Расходомер D','01.07 03.11 06.07 06.08 06.09',
             'У прибора 43 признака и 180 наблюдений. Сопоставьте регуляризованные LDA и QDA. Найдите класс с наибольшей долей пропусков.'),
    'iot':('Industrial IoT','01.05 01.06 05.08 08.07',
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
                      'Расхождений меток':int((data.iloc[:,9:].any(axis=1)!=data.iloc[:,8]).sum())})
    return clean(dict(metrics=stats,rows=rows,matrix=confusion,classes=classes.tolist(),rules=rules,
                      lowRank=low_rank,source='robot' if name.startswith('robot') else name))
