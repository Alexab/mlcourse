"""Small independent assignments. Test inputs differ from the demonstration."""
LABS={}


def lab(i,number,task,starter,checks):
    LABS[f'P.{i:02}']=dict(number=number,description=number+' · '+task,starter=starter.strip()+'\n',checks=checks.strip())


def harness(key,seed):
    return '''import numpy as np
from solution import solve
from mlcourse.datasets import xy
rng=np.random.default_rng(%d)
def same(got,want):
    if got is None: raise ValueError("Заполните функцию solve.")
    if np.shape(got)!=np.shape(want): raise ValueError(f"Форма {np.shape(got)}, ожидалась {np.shape(want)}.")
    np.testing.assert_allclose(got,want,rtol=1e-5,atol=1e-7,err_msg="Проверьте значения и форму ответа.")
'''%seed+LABS[key]['checks']+'\nprint("Проверены новые примеры и форма результата.")\n'


lab(1,'Lab01','Сформируйте в папке работы коллекцию текстовых файлов с воспроизводимыми случайными строками. В solve передаётся список путей Path. Прочитайте все строки файлов в UTF-8 методом splitlines(). Верните четыре числа по всей коллекции в указанном порядке — минимум, максимум и среднее длин строк, затем число вхождений латинской строчной a. Переводы строк не считаются. Если все файлы пусты и строк нет, верните (0, 0, 0.0, 0).',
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
        line = "".join(rng.choices("abc", k=rng.randint(3,20)))
        (root / f"{i}.txt").write_text(line, encoding="utf-8")
    print(solve(list(root.glob("*.txt"))))''',
'''from pathlib import Path
for n in (4,13):
    values=["".join(rng.choice(list("aкв"),size=int(rng.integers(1,20)))) for _ in range(n)]
    paths=[Path(f"файл {j}.txt") for j in range(n)]
    for p,s in zip(paths,values):p.write_text(s,encoding="utf-8")
    values[:2]=["a1\\nbeta\\n\\nа", ""]
    for p,s in zip(paths[:2],values):p.write_text(s,encoding="utf-8")
    lines=[line for s in values for line in s.splitlines()]
    sizes=list(map(len,lines))
    same(solve(paths),[min(sizes),max(sizes),np.mean(sizes),"".join(lines).count("a")])
empty_paths=[Path(f"пустой_{j}.txt") for j in range(3)]
for p in empty_paths:p.write_text("",encoding="utf-8")
same(solve(empty_paths),[0,0,0.0,0])
nl_path=Path("пустые_строки.txt")
nl_path.write_text("\\n\\n",encoding="utf-8")
same(solve([nl_path]),[0,0,0.0,0])''')

lab(2,'Lab02','Для каждой строки Q найдите k ближайших строк X по евклидову расстоянию. При равных расстояниях сохраняйте исходный порядок. Голоса меток y равноправны, при равенстве голосов выбирайте меньшую метку. Верните вектор длины len(Q). На Iris сравните свой результат с библиотечным. Исследуйте k и веса по кросс-валидации.',
'''import numpy as np
from mlcourse.datasets import xy

def solve(X, y, Q, k):
    # Для каждого запроса нужны k ближайших строк X.
    return None

if __name__ == "__main__":
    X, y = xy("iris")
    print(solve(X.values[::2], y.values[::2], X.values[1::2], 3))''',
'''from sklearn.neighbors import KNeighborsClassifier
same(solve(np.array([[-1.],[1.],[2.]]),np.array([2,0,1]),np.array([[0.]]),1),[2])
same(solve(np.array([[1.],[2.],[3.]]),np.array([2,0,1]),np.array([[0.]]),2),[0])
for d,k in [(2,1),(4,5),(5,4)]:
    X=rng.normal(size=(30,d)); y=rng.integers(0,3,len(X)); q=rng.normal(size=(8,d))
    same(solve(X,y,q,k),KNeighborsClassifier(k).fit(X,y).predict(q))''')

lab(3,'Lab03','Реализуйте шаг градиентного спуска по средней логистической потере. Метки −1 и +1. Используйте все столбцы X как есть. Если нужен свободный член, столбец единиц уже добавлен. Верните новый вектор весов той же формы, что w, после одного шага с коэффициентом eta по антиградиенту без регуляризации. Сравните динамику потери со SGDClassifier при loss="log_loss" и исследуйте норму весов при разных C в LogisticRegression.',
'''import numpy as np

def solve(X,y,w,eta):
    # Верните обновлённый вектор, усредняя по строкам.
    return None

if __name__=="__main__":
    X = np.array([[1.,2.],[1.,-1.]])
    print(solve(X, np.array([1,-1]), np.zeros(2), 0.1))''',
'''for n,d in [(8,2),(11,5)]:
    x=rng.normal(size=(n,d)); y=rng.choice([-1,1],n); w=rng.normal(size=d)
    expected=w+.15*x.T@(y/(1+np.exp(y*(x@w))))/n
    same(solve(x,y,w,.15),expected)''')

lab(4,'Lab04','Постройте для двух матриц X и Z матрицу RBF-ядра. Элемент (i, j) равен exp(−gamma · ‖X[i] − Z[j]‖²). Сравните SVC с матрицей ядра и обычным RBF на Iris. Измерьте время fit и predict, исследуйте C и gamma, затем полиномиальное ядро. После проверки функции выполните отдельное исследование яркостей по инструкции ниже.',
'''import numpy as np

def solve(X,Z,gamma):
    # Выход имеет len(X) строк и len(Z) столбцов.
    return None

if __name__ == "__main__":
    print(solve(np.eye(3),np.ones((2,3)),.5))

    # Вторая часть. В каждой строке 64 яркости одного снимка.
    from sklearn.svm import LinearSVC
    def pictures(seed, count, noise):
        rng = np.random.default_rng(seed)
        y = rng.integers(0, 2, count)
        row, col = np.indices((8, 8))
        masks = np.array([abs(col-3) <= 1, (row-3)**2 + (col-3)**2 <= 5])
        X = masks[y].astype(float) + rng.normal(0, noise, (count, 8, 8))
        return np.clip(X, 0, 1).reshape(count, -1), y
    X, y = pictures(11, 80, 0.8)
    test, labels = pictures(42, 60, 0.8)
    clf = LinearSVC(C=0.1, random_state=0).fit(X, y)
    predicted = clf.predict(test)
    wrong = np.flatnonzero(predicted != labels)
    print("Обучение и контроль", X.shape, test.shape)
    print("Доля верных", np.mean(predicted == labels))
    print("Постоянный прогноз", np.mean(labels == np.bincount(y).argmax()))
    if wrong.size:
        import matplotlib.pyplot as plt
        i = wrong[0]
        print("Индекс, метка и прогноз", i, labels[i], predicted[i])
        plt.imshow(test[i].reshape(8, 8), cmap="gray", vmin=0, vmax=1)
        plt.title("Ошибка на контрольном изображении")
        plt.savefig("error.png")''',
'''from sklearn.metrics.pairwise import rbf_kernel
for d,g in [(2,.1),(5,1.3)]:
    x=rng.normal(size=(11,d));z=rng.normal(size=(4,d))
    same(solve(x,z,g),rbf_kernel(x,z,gamma=g))''')

lab(5,'Lab05','Для отсортированных различных значений одного признака найдите границу между соседями с максимальным уменьшением неопределённости Джини. Для доли единиц q используйте 2q(1 − q). Из неопределённости всей выборки вычтите среднее неопределённостей ветвей с весами, равными долям объектов в них. При равенстве выигрышей после округления до 12 знаков возьмите первую границу. Верните середину интервала и выигрыш. Сравните глубины и число узлов DecisionTreeClassifier на Iris.',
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
    i=np.argmax(gain.round(12));same(solve(x,y),[(x[i]+x[i+1])/2,gain[i]])
same(solve(np.array([0.,1.,2.,3.]),np.array([0,1,0,1])),[0.5,1/6])''')

lab(6,'Lab06','Реализуйте гауссовский наивный классификатор с эмпирическими долями классов, дисперсией ddof=0 и добавкой 10⁻⁹ к каждой дисперсии. По X и меткам y (0, 1, …) предскажите одну метку на строку Q. При равенстве оценок выбирайте меньшую метку. Сравните границы с GaussianNB для Iris и синтетических данных. Исследуйте дублирование признака.',
'''import numpy as np
from mlcourse.datasets import xy

def solve(X,y,Q):
    # Суммируйте логарифмы условных плотностей внутри каждого класса.
    return None

if __name__=="__main__":
    X,y=xy("iris")
    print(solve(X.values[::2],y.values[::2],X.values[1::2]))''',
'''from scipy.stats import norm
for d in (2,4):
    y=np.repeat(np.arange(3),[8,16,24]);x=rng.normal(size=(48,d))+y[:,None];q=rng.normal(size=(9,d))
    if d==4:x[:,0]=q[:,0]=1.
    scores=[np.log(np.mean(y==i))+norm.logpdf(q,x[y==i].mean(0),np.sqrt(x[y==i].var(0)+1e-9)).sum(1) for i in range(3)]
    same(solve(x,y,q),np.argmax(scores,axis=0))''')

lab(7,'Lab07','Напишите один шаг k-средних. Назначьте строки X ближайшим по евклидову расстоянию центрам, при ничьей берите первый. Верните матрицу средних в порядке исходных центров. Если группа пуста, оставьте её центр на месте. Используйте функцию для квантования синтетического RGB-изображения. Сравните MSE двух палитр. На digits сопоставьте k-means с тремя методами по ARI и силуэту. ARI сравнивает разбиение с метками, а силуэт — расстояния до своей и ближайшей чужой группы. Для силуэта нужно от 2 до n − 1 групп.',
'''import numpy as np
from mlcourse.datasets import xy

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

lab(8,'Lab08','Решите задачу МНК для X и y без добавления столбца единиц. Верните одномерный вектор весов минимальной евклидовой нормы, по одному весу на столбец. Проверьте случай линейно зависимых столбцов. Исследуйте данные станции power, сравните три регрессора по MSE и R² на общем разбиении.',
'''import numpy as np
from mlcourse.datasets import xy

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
    same(solve(x,y),np.linalg.lstsq(x,y,rcond=None)[0])
x1=rng.normal(size=(12,1));xr=np.hstack([x1,2*x1,-x1]);yr=rng.normal(size=12)
same(solve(xr,yr),np.linalg.lstsq(xr,yr,rcond=None)[0])''')

lab(9,'Lab09','Получите псевдометки по матрице вероятностей. Если разность двух наибольших значений строго больше порога, верните индекс столбца максимума (от нуля), иначе −1. В векторе ответа по одному числу на каждую строку. Сравните объём разметки и число ошибок при трёх порогах.',
'''import numpy as np

def solve(P,tau):
    # В каждой строке одно наблюдение.
    return None

if __name__=="__main__":
    print(solve(np.array([[.2,.8],[.45,.55]]),.3))''',
'''same(solve(np.array([[.25,.75],[.5,.5],[.875,.125]]),.5),[-1,-1,0])
for d in (2,4):
    p=rng.dirichlet(np.ones(d),size=30);p[0]=1/d
    for tau in (0,.25,.6):
        s=np.sort(p,axis=1);same(solve(p,tau),np.where(s[:,-1]-s[:,-2]>tau,p.argmax(1),-1))''')

lab(10,'Lab10','Выполните одно обновление весов AdaBoost. Возвращайте вектор нормированных весов. Исходные веса w положительны и в сумме дают 1. Метки и прогнозы пня равны ±1, взвешенная ошибка строго между 0 и 0,5. Затем обучите ансамбль пней и сравните с бэггингом.',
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

lab(11,'Lab11','Для одного входа x и метки y ∈ {0, 1} вычислите h=σ(Wx), p=σ(vᵀh) без смещений. Функция σ — сигмоида expit. Верните матрицу производных ½(p−y)² по W, где строка соответствует скрытому узлу, столбец — входу. Проверьте производные центральными разностями и обучите двухслойную сеть на XOR, добавив постоянный вход.',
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
    y=int(d==2)
    loss=lambda w:.5*(expit(v@expit(w@x))-y)**2
    z=np.zeros_like(W)
    for ij in np.ndindex(W.shape):
        h=z.copy()*0;h[ij]=1e-5;z[ij]=(loss(W+h)-loss(W-h))/2e-5
    same(solve(x,W,v,y),z)''')

lab(12,'Lab12','Реализуйте двумерную взаимную корреляцию без дополнения границ с шагом один. Для входа H × W и ядра h × w верните массив (H − h + 1) × (W − w + 1). Порядок весов сохраняйте. На digits сравните карты признаков двух фильтров. Сравните классификацию исходных признаков и откликов по одной схеме кросс-валидации.',
'''import numpy as np
from mlcourse.datasets import xy

def solve(image,kernel):
    # Ядро не переворачиваем.
    return None

if __name__=="__main__":
    X,y=xy("digits")
    print(solve(X.values[0].reshape(8,8),np.array([[-1,1],[-1,1]])))''',
'''def check_window(image, kernel):
    h,w=kernel.shape
    rows,cols=image.shape
    expected=np.array([[sum(image[y+i,x+j]*kernel[i,j] for i in range(h) for j in range(w))
                        for x in range(cols-w+1)] for y in range(rows-h+1)])
    answer=np.asarray(solve(image,kernel))
    if answer.shape!=expected.shape:
        raise ValueError(f"Для ядра {h}×{w} ожидается форма {expected.shape}, получена {answer.shape}.")
    if not np.all(np.isfinite(answer)):
        raise ValueError("Результат должен содержать только конечные числа.")
    same(answer,expected)

check_window(np.arange(1.,9.).reshape(2,4),np.array([[1.,0.,-1.],[0.,2.,1.]]))
for h,w in ((1,1),(1,3),(3,1),(3,2),(4,2),(8,9),tuple(rng.integers(2,7,size=2))):
    check_window(rng.normal(size=(8,9)),rng.normal(size=(h,w)))
check_window(np.zeros((4,5)),np.array([[1.,0.],[-1.,2.]]))''')
