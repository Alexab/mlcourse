"""Recompute all three stages using only the values printed to the student.

The templates identify the locations of numbers. The expression, hints, hidden
variables, and solution code from the bank are never used as reference values.
"""
import ast
import math
import re
from string import Formatter

import numpy as np
import pytest
from scipy.special import expit, softmax
from scipy.stats import entropy
from mlcourse import problems


def read_values(template, text):
    pieces = []
    fields = []
    for literal, name, _, _ in Formatter().parse(template):
        pieces.append(re.escape(literal))
        if name:
            fields.append(name)
            pieces.append(r'(-?\d+(?:\.\d+)?|\[(?:[^\[\]]+|\[[^\[\]]*\])*\])')
    match = re.fullmatch(''.join(pieces), text)
    assert match, (template, text)
    values = {}
    for key, raw in zip(fields, match.groups()):
        value = ast.literal_eval(raw)
        assert values.setdefault(key, value) == value
    return values


def derivative(f, x):
    return (f(x+1e-5)-f(x-1e-5))/2e-5


def reference(key, a=4, b=5, c=3, d=2, n=9, p=.4, h=.2, z=0, u=1,
              X=((1, 2), (3, 4)), Z=((0, 1), (2, 3)), y=(1, 0), yhat=(0, 1),
              cm=((5, 2), (3, 6)), q=(0, 0), dists=(1, 2, 3), w=(1, 2),
              logits=(0.1, 0.2, 0.3, 0.4), k=0, m=(0.5, 1.2), alpha=(0.3, 0.7),
              p_vec=(2, 3), n_vec=(1, 2), probs=(0.25, 0.25, 0.25, 0.25),
              counts=((3, 2), (1, 4)), priors=(0.4, 0.6), lik=(0.5, 0.5),
              Sigma=((3, 1), (1, 2)), C=((0, 0), (1, 1)), gamma=((0.5, 0.5), (0.5, 0.5)),
              x=(1, 2), eigvals=(5, 3, 2, 1), preds=((1, 2), (3, 4)),
              f=(1, 2), tree=(0.5, -0.5), B=((1, 2), (3, 4)), g=(0.5, 0.5),
              layers=(3, 4, 2), img=((1, 2, 3, 4),) * 4, ker=((1, 0, 0),) * 3,
              y_vec=(1, 0)):
    """Defaults only fill unused stages. A second pass changes every default."""
    if key=='01.01':
        grid=len(range(60,121,d))*len(range(100,171,d))
        return a/n,np.mean([1]*a+[0]*(n-a))-np.mean([1]*b+[0]*(n-b)),grid
    if key=='01.03':
        import itertools
        return float(np.sign(a-b) or 1),len(list(itertools.combinations(range(a),2))),1-np.divide(b,n)
    if key=='01.09':
        return np.mean([0]*a+[1]*(n-a)),a/np.add(a,c),sum(1 for _ in range(c) for _ in range(d))+1
    if key=='01.08':
        checks=[False]*b+[True]*(n-b)
        return sum(checks), 1-np.mean(checks), np.mean(checks+[True]*c)
    if key=='01.02':
        matrix=np.column_stack([np.ones((n,d)),np.eye(a)[np.arange(n)%a]])
        Xa=np.asarray(X,dtype=float)
        centered=Xa-Xa.mean(axis=0)
        return matrix[:,:d].size,matrix.shape[1],np.sqrt((centered**2).sum(axis=1)).mean()
    if key=='01.04':
        r=np.array([a,-b])
        return np.mean(abs(r)),np.mean(r**2),math.sqrt(np.square(np.subtract(y,yhat)).mean())
    if key=='01.06':
        count=len(range(b,n))
        return count-1,len(range(count))*d,sum(2 for _ in range(d))+1
    if key=='01.07':
        tp,fp,fn=cm[0][0],cm[0][1],cm[1][0]
        prec,rec=tp/(tp+fp),tp/(tp+fn)
        return np.mean([1]*a+[0]*b),np.mean([1]*a+[0]*c),2*prec*rec/(prec+rec)
    if key=='02.01':
        return np.linalg.norm([a,-b],1),np.linalg.norm([a,-b]),min(math.hypot(*(np.asarray(row)-np.asarray(q))) for row in X)
    if key=='02.02':
        ranks=np.arange(2,a+1)
        pairs=sorted(zip(dists,y),key=lambda t:t[0])[:d]
        num=sum(lbl/(1+dist) for dist,lbl in pairs)
        den=sum(1/(1+dist) for dist,_ in pairs)
        return len(ranks),np.sum((a+1-ranks)/a),num/den
    if key=='02.08':
        return np.exp(-2*np.square(a/b)),np.sqrt(np.square(b)/4),sum(np.array([a,c,n])/b<1)
    if key=='02.09':
        r=a/b
        return (max(0.,1-r*r))**2,np.sum([c,a,-b]),n-np.sum([c,-b])
    if key=='02.10':
        return len(range(1,a+1)),len([(i,j) for i in range(c) for j in range(d)]),np.divide(b,n)
    if key=='02.03':
        wrong=set(range(a))
        changed=(wrong-{0,1})|{n-1}
        return len(wrong)/n,n-len(changed),sum(n for _ in range(d))
    if key=='02.04':
        weight=lambda radius:max(0,radius-a)/radius
        ws=[max(0.0,1.0-dist/n) for dist in dists]
        return a/n,weight(n),sum(wi*yi for wi,yi in zip(ws,y))/sum(ws)
    if key=='02.06':
        deficit=max(b-a,c-a)
        return -deficit,h-deficit,max(0,deficit+1)
    if key=='02.07':
        y=[a]+[b]*d
        return sum(y),np.mean(y),np.mean(y+[c,c])-np.mean(y)
    if key=='03.06':
        return np.maximum(0,1-z),np.exp(-z),np.logaddexp(0,-z)/np.log(2)
    if key=='03.13':
        lam=np.square([a,b])
        return c/a,lam[1]/(lam[1]+d),np.sum(lam/(lam+d))
    if key=='03.14':
        return p-p*p,z+1/p,-np.divide(a,b)
    if key=='03.15':
        import itertools
        return expit(-z),1-h*p,len(list(itertools.product(range(a),range(c),range(d))))
    if key=='03.01':
        step=lambda w:w-h*(w-a)
        return derivative(lambda t:(t-a)**2/2,b),step(b),(step(step(b))-a)**2/2
    if key=='03.03':
        v=np.average([a,-b],weights=[p,1-p])
        return v,c-h*v,np.average([v,0],weights=[p,1-p])
    if key=='03.05':
        s=np.dot([a,b,z],[1,-1,1])
        norm=math.hypot(*w)
        margin=min(lbl*(sum(xi*wi for xi,wi in zip(row,w))+z)/norm for row,lbl in zip(X,y))
        return s,u*s,margin
    if key=='03.07':
        return max(0,1-(-h)),math.exp(-(-h)),p*np.dot([u],[a])
    if key=='03.08':
        loss=lambda t:-math.log(expit(t))
        batch_loss=np.mean([-math.log(expit(lbl*sum(xi*wi for xi,wi in zip(row,w)))) for row,lbl in zip(X,y)])
        return loss(-d),derivative(loss,-d),batch_loss
    if key=='03.09':
        v=np.log([a,b,c])
        return np.exp(v).sum(),softmax(v)[1],-math.log(softmax(logits)[k])
    if key=='03.11':
        penalty=lambda v:h*np.dot([a,v],[a,v])/2
        return h*np.linalg.norm([a,-b],1),penalty(-b),derivative(penalty,-b)
    if key=='04.01':
        norm=np.linalg.norm([a,b])
        return norm,1/norm-(-1/norm),2/np.linalg.norm([2*a,2*b])
    if key=='04.02':
        slacks=np.clip(1-np.array([p,-h]),0,None)
        obj=sum(wi*wi for wi in w)/2+d*sum(max(0.0,1.0-mi) for mi in m)
        return slacks[0],d*slacks.sum(),obj
    if key=='04.03':
        return np.linalg.solve([[1]],[1-b])[0],sum([h,d]),1-p
    if key=='04.04':
        phi=lambda x,y:np.array([x*x,math.sqrt(2)*x*y,y*y])
        kernel=phi(a,1)@phi(1,b)
        dual=sum(ai*yi*(sum(xi*qi for xi,qi in zip(row,q))**2) for row,yi,ai in zip(X,y,alpha))
        return np.dot([a,1],[1,b]),kernel,dual
    if key=='04.05':
        v=-h*np.linalg.norm([math.sqrt(d)])**2
        rbf_mean=np.mean([math.exp(-h*sum((xi-zi)**2 for xi,zi in zip(xr,zr))) for xr in X for zr in Z])
        return v,np.exp(v),rbf_mean
    if key=='04.06':
        from scipy.optimize import minimize_scalar
        best=minimize_scalar(lambda v:np.log(v)+h*h/v,bounds=(1e-9,1e3),method='bounded',options={'xatol':1e-12}).x
        return .5*(np.log(p)+h*h/p),best,np.divide(a,b)
    if key=='04.09':
        return b/(b+a),np.maximum(a*z,-b*z),d*-np.expm1(-z*z/d)
    if key=='04.10':
        return np.maximum(0,1-z),np.logaddexp(0,-z)/np.log(2),2/np.hypot(a,0)
    if key=='04.08':
        band=lambda eps:max(0,a-b-eps,b-a-eps)
        return band(0),band(h),d*band(p)
    if key=='05.01':
        hits=[1]*a+[0]*b
        return len(hits),np.mean([1]*a+[0]*c),np.mean(hits[1:-2])
    if key=='05.02':
        gain=lambda cost:np.dot([a+d,b+1],[1,-cost])-np.dot([a,b],[1,-cost])
        return np.dot([a,b],[1,-2]),gain(0)/(gain(0)-gain(1)),max(pi-c*ni for pi,ni in zip(p_vec,n_vec))
    if key=='05.04':
        return len(range(1,n)),np.mean([a,b]),len([q for q in range(1,3) for _ in range(math.comb(c,q))])
    if key=='05.07':
        return h+n*p,(a-1)*p,len(np.zeros([2]*d).ravel())
    if key=='05.09':
        return 1/n+p*(n-1)/n,p,math.isqrt(a*a)
    if key=='05.05':
        internal=n-1
        leaves=n-a+1
        return internal,leaves,leaves+internal-(a-1)
    if key=='05.06':
        def gini(x,y):
            freq=np.array([x,y])/(x+y)
            return 2*(1-freq@freq)
        before,after=gini(a,b),gini(a-1,b)
        tot=sum(sum(r) for r in counts)
        w_gini=sum((sum(r)/tot)*(1.0-sum((ci/sum(r))**2 for ci in r)) for r in counts)
        return before,after,w_gini
    if key=='05.08':
        missed=np.prod([(n-1)/n]*n)
        return (n-1)/n,missed,sum(1-missed for _ in range(n))
    if key=='06.01':
        joint=[pr*lk for pr,lk in zip(priors,lik)]
        return p*.8,p*.8+(1-p)*.2,joint[0]/sum(joint)
    if key=='06.02':
        return np.dot([0,a],[1-p,p]),np.dot([b,0],[1-p,p]),np.linalg.solve([[a+b]],[b])[0]
    if key=='06.03':
        samples=[1]*a+[0]*(n-a)
        freq=np.mean(samples+[1,0]*d)
        return np.mean(samples),freq,freq**2
    if key=='06.04':
        return sum([.5]*a),sum([.5/h]*a)/n,sum([.5/(2*h)]*(a+1))/n
    if key=='06.05':
        return np.prod([p]),d*h,len(range(a+b))
    if key=='06.10':
        return np.mean([0]*(n-b)+[c]*b),np.ptp([p,h]),np.subtract(n,a)
    if key=='06.11':
        post=np.array([p*a,(1-p)*b])
        return post[0],post[0]/post.sum(),d*post[0]
    if key=='06.08':
        score=lambda mu:-math.log(2*math.pi*d)/2-(c-mu)**2/(2*d)
        return np.mean([a,b]),((c-a)/math.sqrt(d))**2,score(a)-score(b)
    if key=='06.09':
        A=np.diag([n,h])
        evals=np.linalg.eigvalsh(np.asarray(Sigma,dtype=float)+p*np.eye(2))
        return np.linalg.cond(A),np.linalg.eigvalsh(A+d*np.eye(2)).min(),evals[-1]/evals[0]
    if key=='07.01':
        return math.comb(a,2),math.comb(a+b,2)-math.comb(a,2)-math.comb(b,2),math.comb(a,2)+math.comb(b,2)
    if key=='07.02':
        pts=np.array([b]*a+[c])
        inertia=sum(min(sum((xi-ci)**2 for xi,ci in zip(pt,ctr)) for ctr in C) for pt in X)
        return sum(pts[:-1]),pts.mean(),inertia
    if key=='07.03':
        v=np.array([p*a,(1-p)*b])
        m_step=sum(row[0]*xi for row,xi in zip(gamma,x))/sum(row[0] for row in gamma)
        return v[0],v[0]/v.sum(),m_step
    if key=='07.06':
        au,av=a/(a+b),b/(a+b)
        return au,-au*av,au+av-au*av
    if key=='07.07':
        return np.interp(h,[0,1],[a,b]),float(a),np.interp(h*p,[0,1],[a,b])
    if key=='07.12':
        lam=np.array([n,d,1.])
        s_ev=sorted(eigvals,reverse=True)
        return lam[1:].sum(),lam[1:].sum()/lam.sum(),sum(s_ev[:2])/sum(s_ev)
    if key=='07.13':
        return b/a,math.comb(n,2),math.comb(n,2)-a
    if key=='07.04':
        pts=[0]+list(range(1,a+1))
        return len(pts),n-len(pts),len(pts[:-2])
    if key=='07.05':
        vals=[a]+[b]*d
        return np.min(vals),np.max(vals),np.mean(vals)
    if key=='07.08':
        known=np.arange(n)<a
        return known.mean(),np.count_nonzero(~known),np.where(known,d,c).mean()
    if key=='07.09':
        advantage=lambda x,y:abs(x/(x+y)-y/(x+y))
        return sum([a,b]),advantage(a,b),advantage(a+d,b+d)
    if key=='07.10':
        best=min(max(0,1-label*(-h)) for label in [-1,1])
        return best,d*best,min(max(0,1-y*(-2*h)) for y in [-1,1])
    if key=='08.01':
        ens=np.average(preds,axis=0,weights=w)
        return np.dot([1,-1,1],[a,b,c]),np.average([1,-1,1],weights=[a,b,c]),np.mean((ens-np.asarray(y))**2)
    if key=='08.02':
        m=-a
        return max(0,1-m),(1-m)**2,np.log(np.exp(-m))
    if key=='08.04':
        q=c/b
        return q,float(q<=h),np.log((1+1/n)/(1/n))/2
    if key=='08.07':
        return np.square(a-b),np.sum([p,(a-b)**2,h]),h/n
    if key=='08.09':
        mix=np.dot([p,1-p],[a,b])
        moe_mse=np.mean([(gi*b0+(1.0-gi)*b1-yi)**2 for gi,b0,b1,yi in zip(g,B[0],B[1],y)])
        return mix,(mix-c)**2,moe_mse
    if key=='08.10':
        cov=np.full((n,n),p*h);np.fill_diagonal(cov,h)
        var=cov.sum()/n**2
        return var,p*h,h/var
    if key=='08.03':
        eps=1/(d+1)
        alpha=(math.log1p(-eps)-math.log(eps))/2
        return (1-eps)/eps,alpha,eps*h*math.exp(alpha)
    if key=='08.05':
        loss=lambda f:(a-f)**2/2
        residual=-derivative(loss,b)
        step_loss=np.mean([(yi-(fi+h*ti))**2/2 for yi,fi,ti in zip(y,f,tree)])
        return residual,b+h*residual,step_loss
    if key=='08.06':
        vals=np.arange(-a,b+1)
        return len(vals),sum((-a<vals)&(vals<=0)),sum((-1<vals)&(vals<=b))
    if key=='08.08':
        return len(np.eye(c)),1-np.prod([(c-1)/c]*d),math.comb(n-1,a-1)/math.comb(n,a)/c
    if key=='11.01':
        score=lambda second,bias:np.dot([1,second,1],[a,b,bias])
        return score(0,z),score(1,z),max(t for t in range(-30,1) if score(1,t)<=0)
    if key=='11.02':
        w1,w2=np.zeros((b,a)),np.zeros((d,b))
        return w1.size,w2.size+d,sum((i+1)*o for i,o in zip(layers[:-1],layers[1:]))
    if key=='11.03':
        loss=lambda t:(t-1)**2/2
        s=math.log(p/(1-p))
        grad=np.zeros(len(X[0]))
        for xr,pi,yi in zip(X,p_vec,y_vec):
            grad+=(pi-yi)*pi*(1.0-pi)*np.asarray(xr)
        return derivative(loss,p),derivative(lambda v:loss(expit(v)),s),np.linalg.norm(grad/len(y_vec))
    if key=='11.06':
        keep=1-p
        active=a/keep
        var=np.average([(0-a)**2,(active-a)**2],weights=[p,keep])
        return keep,active,var
    if key=='11.07':
        windows=np.lib.stride_tricks.sliding_window_view(np.zeros((n,n)),(3,3))
        img_a,ker_a=np.asarray(img),np.asarray(ker)
        conv_max=max(float((img_a[i:i+3,j:j+3]*ker_a).sum()) for i in range(2) for j in range(2))
        return len(windows),windows[:,:,0,0].size,conv_max
    if key=='11.08':
        neighbors=[b]*a
        return sum(neighbors),np.mean(neighbors+[c]),np.mean(neighbors+[c,c])
    if key=='11.10':
        states=lambda f:np.cumprod([a]+[f]*d)
        return states(p)[1],states(p)[-1],derivative(lambda f:states(f)[-1],p)
    if key=='11.11':
        diff=np.abs(np.subtract.outer(np.arange(n),np.arange(n)))
        return d*sum(diff[0]==1),np.sum(diff==1),np.sum((diff>0)&(diff<=2))
    if key=='01.05':return len(range(a+1)),np.diff([h,b])[0],len(range(a+1,n+1))
    if key=='02.05':return sum([h]*a),sum([h]*a)-b,sum([h]*(a+d))-sum([h]*a)
    if key=='03.02':return np.mean([a,b]),np.var([a,b])/d,len([0]*(d+d)*c)
    if key=='03.04':return derivative(lambda x:a*x*x/2,b),(b-h*a*b)/b,(b+b)/(a*b)
    if key=='03.10':return np.mean(np.arange(n)<a),np.mean(np.arange(b)>0),np.mean(np.arange(n)<a-1)
    if key=='03.12':return np.var([-a,a]),np.linalg.norm([b/a])**2/2,np.linalg.norm([b],1)/d
    if key=='04.07':return np.linalg.norm([a,b],1),np.dot([a,b],[a,b]),np.sum((np.array([a,b])-np.mean([a,b]))**2)
    if key=='05.03':return -np.log2(2.**(-a)),np.dot([p,1-p],[0,1]),float(entropy(probs,base=2))
    if key=='06.06':
        Xa=np.asarray(X,dtype=float)
        return np.mean([a,b]),np.var([a,b]),((Xa-Xa.mean(0))**2).sum()/len(Xa)
    if key=='06.07':return np.square(b/a),1/(1/a),np.log(np.exp(-.5*(b/a)**2)/a/np.exp(-.5*b*b))
    if key=='07.11':return 1-p,-np.dot([h,1-h],np.log([p,1-p])),np.log(2)+np.dot([h,1-h],np.log([h,1-h]))
    if key=='11.05':
        S=np.array([b,h])*np.square([a/10,c/10])/2
        return S[0],S[1],S.sum()
    if key=='11.12':
        sizes=[d,a,a,1]
        return (d+1)*a,np.prod([a+1,a]),sum((i+1)*o for i,o in zip(sizes,sizes[1:]))
    if key=='11.04':return sum([h]*a),np.mean([0,a*h]),1/(n/2)
    if key=='11.09':return a*p,np.prod([p]*d),derivative(lambda t:a*np.prod([t]*d),p)
    raise AssertionError(key)


@pytest.mark.parametrize('key',list(problems.BANK))
def test_public_problem(key):
    story,stages=problems.BANK[key]
    for seed in range(60):
        for stage in range(3):
            display,target,*_=problems.problem(key,seed,stage)
            template=story+' '+stages[stage][0]
            text=display['story']+' '+display['question']
            params=read_values(template,text)
            for other in ({},dict(a=3,b=7,c=8,d=4,n=15,p=.6,h=.1,z=-2,u=-1)):
                expected=reference(key,**(other|params))[stage]
                assert target==pytest.approx(expected,abs=1e-7,rel=1e-8),(key,text,target,expected)


def test_code_bank_coverage_and_harness():
    assert len(problems.BANK) == 99
    assert len(problems.CODE) >= 25
    modules = {k.split('.')[0] for k in problems.CODE}
    assert modules == {'01', '02', '03', '04', '05', '06', '07', '08', '11'}
    for mod in modules:
        assert sum(k.startswith(mod + '.') for k in problems.CODE) >= 3, mod
    for key in sorted(problems.CODE):
        expr = problems.BANK[key][1][2][1]
        for seed in (0, 7, 42):
            q, expected, _, _ = problems.problem(key, seed, 2)
            assert q['codeRequired'] is True
            assert any(isinstance(val, list) for val in q['variables'].values()), key
            st = problems.starter(key, seed)
            hr = problems.harness(key, seed)
            ns = {}
            exec(st.replace('result = None', 'result = ' + expr), ns)
            hr_ns = {'solve': ns['solve']}
            exec(hr.replace('from solution import solve', ''), hr_ns)
            assert problems.matches(hr_ns['result'], expected)


@pytest.mark.parametrize('key', list(problems.BANK))
def test_hints_non_leak(key):
    _, stages = problems.BANK[key]
    for stage in range(3):
        expr = stages[stage][1]
        for seed in range(60):
            q, _, hints, _ = problems.problem(key, seed, stage)
            assert len(hints) == 3
            assert expr not in hints[2], (key, stage, expr, hints[2])
            if not (key in problems.CODE and stage == 2):
                for bad in ('a =', 'b =', 'c =', 'n =', 'p =', 'h =', 'z =', 'u =', 'd =', 'в коде'):
                    assert bad not in hints[0] and bad not in hints[1], (key, stage, bad)
            else:
                assert 'Контрольная точка' in hints[2], (key, stage)


def test_mistake_diagnostics():
    for seed in range(10):
        # Correct answers never trigger diagnostics.
        for key in ('01.07', '03.08', '05.03', '06.06', '08.05', '11.03'):
            stage = 2 if key in problems.CODE else 0
            _, expected, _, _ = problems.problem(key, seed, stage)
            res = problems.check(key, seed, stage, expected)
            assert res['correct'] is True and res['diagnose'] == ''

        # Sign flip diagnostics
        q01, *_ = problems.problem('01.01', seed, 1)
        v01 = q01['variables']
        r01 = problems.check('01.01', seed, 1, (v01['b'] - v01['a']) / v01['n'])
        assert r01['correct'] is False and 'порядок' in r01['diagnose']

        q31, *_ = problems.problem('03.01', seed, 1)
        v31 = q31['variables']
        r31 = problems.check('03.01', seed, 1, v31['b'] + v31['h'] * (v31['b'] - v31['a']))
        assert r31['correct'] is False and 'антиградиент' in r31['diagnose']

        # Precision vs recall / F1 mistakes
        q17s0, *_ = problems.problem('01.07', seed, 0)
        # Missing 1/ln 2 (natural log vs log2)
        q36, *_ = problems.problem('03.06', seed, 2)
        z36 = q36['variables']['z']
        r36 = problems.check('03.06', seed, 2, math.log1p(math.exp(-z36)))
        assert r36['correct'] is False and 'ln 2' in r36['diagnose']

        q53, *_ = problems.problem('05.03', seed, 2)
        pr = np.array(q53['variables']['probs'])
        r53 = problems.check('05.03', seed, 2, float(-np.sum(pr * np.log(pr))))
        assert r53['correct'] is False and 'ln 2' in r53['diagnose']

        # Precision/recall vs F1 on 2x2 confusion matrix
        q17, *_ = problems.problem('01.07', seed, 2)
        cm = np.array(q17['variables']['cm'])
        prec = float(cm[0, 0] / (cm[0, 0] + cm[0, 1]))
        r17 = problems.check('01.07', seed, 2, prec)
        assert r17['correct'] is False and 'precision' in r17['diagnose']

        # MLE ddof=0 vs ddof=1 on 06.06
        q66, *_ = problems.problem('06.06', seed, 2)
        X66 = np.array(q66['variables']['X'])
        r66 = problems.check('06.06', seed, 2, float(np.trace(np.cov(X66, rowvar=False, bias=False))))
        assert r66['correct'] is False and 'n − 1' in r66['diagnose']

        # Wrong axis on 01.02
        q12, *_ = problems.problem('01.02', seed, 2)
        X12 = np.array(q12['variables']['X'], dtype=float)
        r12 = problems.check('01.02', seed, 2, float(np.mean(np.linalg.norm(X12 - X12.mean(axis=1, keepdims=True), axis=1))))
        assert r12['correct'] is False and 'axis=1' in r12['diagnose']

        # Sign flip on 08.05 stage 2
        q85, *_ = problems.problem('08.05', seed, 2)
        v85 = q85['variables']
        r85 = problems.check('08.05', seed, 2, float(0.5 * np.mean((np.array(v85['y']) - (np.array(v85['f']) - v85['h'] * np.array(v85['tree']))) ** 2)))
        assert r85['correct'] is False and 'знак' in r85['diagnose']

        # Unparseable answer stays safe
        bad = problems.check('01.07', seed, 2, 'not-a-number')
        assert bad['correct'] is False and bad['diagnose'] == ''


@pytest.mark.parametrize('key',list(problems.BANK))
def test_visible_precision(key):
    story,stages=problems.BANK[key]
    for seed in (0,1,47,59):
        for j in range(3):
            display,target,*_=problems.problem(key,seed,j)
            params=read_values(story+' '+stages[j][0],display['story']+' '+display['question'])
            expected=float(reference(key,**params)[j])
            delta=max(.000051,abs(expected)*1e-6)
            assert problems.matches(f'{expected:.4f}'.replace('.',','),target)
            for sign in (-1,1):
                for margin,ok in ((.99,True),(1.01,False)):
                    answer=expected+sign*delta*margin
                    assert problems.matches(str(answer),target)==ok,(key,j,seed,answer,expected)
            for wrong in (-expected,expected*10):
                if abs(expected-wrong)>2*delta:
                    assert not problems.matches(str(wrong),target),(key,j,seed)
