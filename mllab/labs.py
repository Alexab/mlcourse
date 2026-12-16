"""Small independent assignments. Test inputs differ from the demonstration."""
LABS={}


def lab(i,number,task,starter,checks):
    LABS[f'P.{i:02}']=dict(number=number,description=number+' · '+task,starter=starter.strip()+'\n',checks=checks.strip())


def harness(key,seed):
    return '''import numpy as np
from solution import solve
from mllab.datasets import xy
rng=np.random.default_rng(%d)
def same(got,want):
    if got is None: raise ValueError("Заполните функцию solve.")
    if np.shape(got)!=np.shape(want): raise ValueError(f"Форма {np.shape(got)}, ожидалась {np.shape(want)}.")
    np.testing.assert_allclose(got,want,rtol=1e-5,atol=1e-7,err_msg="Проверьте значения и форму ответа.")
'''%seed+LABS[key]['checks']+'\nprint("Проверены новые примеры и форма результата.")\n'


lab(1,'Lab00','Сформируйте в папке работы коллекцию текстовых файлов с воспроизводимыми случайными строками. Функция solve получает пути и возвращает минимум, максимум, среднюю длину и суммарную частоту символа a. Сравните с подсчётом по словарю.',
'''from pathlib import Path
import random

def solve(paths):
    # Прочитайте каждый файл с кодировкой UTF-8.
    return None

if __name__ == "__main__":
    rng = random.Random(12)
    root = Path("образцы")
    root.mkdir(exist_ok=True)
    for i in range(310):
        (root / f"{i}.txt").write_text("".join(rng.choices("abc", k=rng.randint(3,20))), encoding="utf-8")
    print(solve(list(root.glob("*.txt"))))''',
'''from pathlib import Path
for n in (4,13):
    values=["".join(rng.choice(list("aкв"),size=int(rng.integers(1,20)))) for _ in range(n)]
    paths=[Path(f"файл {j}.txt") for j in range(n)]
    for p,s in zip(paths,values):p.write_text(s,encoding="utf-8")
    sizes=list(map(len,values))
    same(solve(paths),[min(sizes),max(sizes),np.mean(sizes),"".join(values).count("a")])''')

lab(2,'Lab01','Реализуйте евклидов kNN на NumPy. Возвращайте массив классов, при ничьей выбирайте меньшую метку. На Iris сравните свой результат с библиотечным. Исследуйте k и веса по кросс-валидации.',
'''import numpy as np
from mllab.datasets import xy

def solve(X, y, Q, k):
    # Для каждого запроса нужны k ближайших строк X.
    return None

if __name__ == "__main__":
    X, y = xy("iris")
    print(solve(X.values[::2], y.values[::2], X.values[1::2], 3))''',
'''from sklearn.neighbors import KNeighborsClassifier
for d,k in [(2,1),(4,5),(5,4)]:
    X=rng.normal(size=(30,d)); y=rng.integers(0,3,len(X)); q=rng.normal(size=(8,d))
    same(solve(X,y,q,k),KNeighborsClassifier(k).fit(X,y).predict(q))''')

lab(3,'Lab_Linear','Реализуйте шаг градиентного спуска по средней логистической потере. Метки −1 и +1. Смещение включено в матрицу, регуляризации нет. Сравните траекторию со SGDClassifier и исследуйте норму весов при разных C в LogisticRegression.',
'''import numpy as np

def solve(X,y,w,eta):
    # Верните обновлённый вектор, усредняя по строкам.
    return None

if __name__=="__main__":
    print(solve(np.array([[1.,2.],[1.,-1.]]),np.array([1,-1]),np.zeros(2),0.1))''',
'''for n,d in [(8,2),(11,5)]:
    x=rng.normal(size=(n,d)); y=rng.choice([-1,1],n); w=rng.normal(size=d)
    expected=w+.15*x.T@(y/(1+np.exp(y*(x@w))))/n
    same(solve(x,y,w,.15),expected)''')

lab(4,'Lab03','Постройте для двух матриц X и Z матрицу RBF-ядра Kij с коэффициентом gamma. Сравните SVC с матрицей ядра и обычным RBF на Iris. Измерьте время fit и predict, исследуйте C и gamma, затем полиномиальное ядро.',
'''import numpy as np

def solve(X,Z,gamma):
    # Выход имеет len(X) строк и len(Z) столбцов.
    return None

if __name__ == "__main__":
    print(solve(np.eye(3),np.ones((2,3)),.5))''',
'''from sklearn.metrics.pairwise import rbf_kernel
for d,g in [(2,.1),(5,1.3)]:
    x=rng.normal(size=(11,d));z=rng.normal(size=(4,d))
    same(solve(x,z,g),rbf_kernel(x,z,gamma=g))''')

lab(5,'Lab04','Для отсортированных различных значений одного признака найдите границу между соседями с максимальным уменьшением Джини. При ничьей возьмите первую. Верните середину интервала и выигрыш. Сравните глубины и число узлов DecisionTreeClassifier на Iris.',
'''import numpy as np

def solve(x,y):
    # Бинарные метки. Разбиения с пустым листом исключены.
    return None

if __name__=="__main__":
    print(solve(np.arange(5),np.array([0,0,1,1,0])))''',
'''for n in (8,13,16):
    x=np.sort(rng.normal(size=n));y=rng.integers(0,2,n)
    def impur(y):return 2*y.mean()*(1-y.mean())
    gain=np.array([impur(y)-(i*impur(y[:i])+(n-i)*impur(y[i:]))/n for i in range(1,n)])
    i=np.argmax(gain.round(12));same(solve(x,y),[(x[i]+x[i+1])/2,gain[i]])''')

lab(6,'Lab02','Реализуйте гауссовский наивный классификатор с эмпирическими долями классов, дисперсией ddof=0 и добавкой 10⁻⁹. Возвращайте метки. Сравните границы с GaussianNB для Iris и синтетических данных. Исследуйте дублирование признака.',
'''import numpy as np
from mllab.datasets import xy

def solve(X,y,Q):
    # Суммируйте логарифмы условных плотностей внутри каждого класса.
    return None

if __name__=="__main__":
    X,y=xy("iris")
    print(solve(X.values[::2],y.values[::2],X.values[1::2]))''',
'''from scipy.stats import norm
for d in (2,4):
    y=np.arange(48)%3;x=rng.normal(size=(48,d))+y[:,None];q=rng.normal(size=(9,d))
    scores=[norm.logpdf(q,x[y==i].mean(0),np.sqrt(x[y==i].var(0)+1e-9)).sum(1) for i in range(3)]
    same(solve(x,y,q),np.argmax(scores,axis=0))''')

lab(7,'Lab06','Напишите один шаг k-средних. Возвращайте новые центры, сохраняя пустые. Используйте функцию для квантования синтетического RGB-изображения. Сравните MSE двух палитр. На digits сопоставьте k-means с тремя методами по ARI и силуэту.',
'''import numpy as np
from mllab.datasets import xy

def solve(X,centers):
    # Сначала зафиксируйте все назначения, затем обновите центры.
    return None

if __name__=="__main__":
    a,b=np.mgrid[0:16,0:16]
    rgb=np.dstack((a*15,b*15,(a+b)*7)).reshape(-1,3)
    print(solve(rgb,rgb[::64].astype(float)))''',
'''from scipy.spatial.distance import cdist
for d in (2,3):
    x=rng.normal(size=(24,d));c=x[:4].copy();c[-1]+=100
    z=cdist(x,c).argmin(1)
    same(solve(x,c),[x[z==i].mean(0) if (z==i).any() else v for i,v in enumerate(c)])''')

lab(8,'Lab05','Верните минимальный по норме вектор МНК без свободного члена. Проверьте случай линейно зависимых столбцов. Исследуйте данные станции power, сравните три регрессора по MSE и R² на общем разбиении.',
'''import numpy as np
from mllab.datasets import xy

def solve(X,y):
    # Используйте сингулярное разложение. Отбросьте нулевые направления.
    return None

if __name__=="__main__":
    X,y=xy("power")
    print(X.describe())
    print(solve(X.values,y.values))''',
'''for d in (2,5):
    x=rng.normal(size=(18,d));y=rng.normal(size=18)
    if d>2:x[:,2]=x[:,0]
    same(solve(x,y),np.linalg.lstsq(x,y,rcond=None)[0])''')

lab(9,'Lab07','Получите псевдометки по матрице вероятностей. Если разность двух наибольших значений строго больше порога, выберите индекс максимума, иначе −1. Сравните объём разметки и число ошибок при трёх порогах.',
'''import numpy as np

def solve(P,tau):
    # В каждой строке одно наблюдение.
    return None

if __name__=="__main__":
    print(solve(np.array([[.2,.8],[.45,.55]]),.3))''',
'''for d in (2,4):
    p=rng.dirichlet(np.ones(d),size=30);p[0]=1/d
    for tau in (0,.25,.6):
        s=np.sort(p,axis=1);same(solve(p,tau),np.where(s[:,-1]-s[:,-2]>tau,p.argmax(1),-1))''')

lab(10,'Lab08','Выполните одно обновление весов AdaBoost. Возвращайте вектор нормированных весов. Метки и прогнозы пня равны ±1, взвешенная ошибка строго между 0 и 0,5. Затем обучите ансамбль пней и сравните с бэггингом.',
'''import numpy as np

def solve(y,pred,w):
    # Оцените ошибку, вычислите коэффициент и перенормируйте веса.
    return None

if __name__=="__main__":
    print(solve(np.ones(4),np.array([-1,1,1,1]),np.ones(4)/4))''',
'''for n in (10,14):
    y=rng.choice([-1,1],n);p=y.copy();p[:2]*=-1
    w=rng.uniform(1,2,n);w/=sum(w)
    mask=y!=p;err=w[mask].sum()
    same(solve(y,p,w),np.where(mask,w/(2*err),w/(2*(1-err))))''')

lab(11,'Lab09','Сеть h=σ(Wx), p=σ(vᵀh) без смещений. Верните градиент половины квадрата ошибки по W. Проверьте его центральными разностями и обучите двухслойную сеть на XOR, добавив постоянный вход.',
'''import numpy as np
from scipy.special import expit

def solve(x,W,v,y):
    # Градиент должен иметь ту же форму, что W.
    return None

if __name__=="__main__":
    print(solve(np.ones(2),np.eye(2),np.ones(2),1))''',
'''from scipy.special import expit
for d in (2,4):
    x=rng.normal(size=d);W=rng.normal(size=(3,d));v=rng.normal(size=3)
    loss=lambda w:.5*(expit(v@expit(w@x))-1)**2
    z=np.zeros_like(W)
    for ij in np.ndindex(W.shape):
        h=z.copy()*0;h[ij]=1e-5;z[ij]=(loss(W+h)-loss(W-h))/2e-5
    same(solve(x,W,v,1),z)''')

lab(12,'Lab10','Реализуйте двумерную взаимную корреляцию без дополнения границ с шагом один. На digits сравните карты признаков двух фильтров. Сравните классификацию исходных признаков и откликов по одной схеме кросс-валидации.',
'''import numpy as np
from mllab.datasets import xy

def solve(image,kernel):
    # Ядро не переворачиваем.
    return None

if __name__=="__main__":
    X,y=xy("digits")
    print(solve(X.values[0].reshape(8,8),np.array([[-1,1],[-1,1]])))''',
'''from scipy.signal import correlate2d
for n in (2,3,4):
    x=rng.normal(size=(8,9));k=rng.normal(size=(n,2))
    same(solve(x,k),correlate2d(x,k,mode="valid"))''')
