"""Recompute all three stages using only the values printed to the student.

The templates identify the locations of numbers. The expression, hints, hidden
variables, and solution code from the bank are never used as reference values.
"""
import math
import re
from string import Formatter

import numpy as np
import pytest
from scipy.special import expit, softmax
from mlcourse import problems


def read_values(template, text):
    pieces = []
    fields = []
    for literal, name, _, _ in Formatter().parse(template):
        pieces.append(re.escape(literal))
        if name:
            fields.append(name)
            pieces.append(r'(-?\d+(?:\.\d+)?)')
    match = re.fullmatch(''.join(pieces), text)
    assert match
    values = {}
    for key, raw in zip(fields, match.groups()):
        value = float(raw) if '.' in raw else int(raw)
        assert values.setdefault(key, value) == value
    return values


def derivative(f, x):
    return (f(x+1e-5)-f(x-1e-5))/2e-5


def reference(key, a=4, b=5, c=3, d=2, n=9, p=.4, h=.2, z=0, u=1):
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
        return matrix[:,:d].size,matrix.shape[1],matrix[b:].size
    if key=='01.04':
        r=np.array([a,-b])
        return np.mean(abs(r)),np.mean(r**2),np.mean(np.square([a,0]))
    if key=='01.06':
        count=len(range(b,n))
        return count-1,len(range(count))*d,sum(2 for _ in range(d))+1
    if key=='01.07':
        return np.mean([1]*a+[0]*b),np.mean([1]*a+[0]*c),sum([d]*(b-1)+[1]*(c+2))
    if key=='02.01':
        return np.linalg.norm([a,-b],1),np.linalg.norm([a,-b]),np.linalg.norm([a/d,-b])
    if key=='02.02':
        ranks=np.arange(2,a+1)
        return len(ranks),np.sum((a+1-ranks)/a),np.sum(p**(ranks-1))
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
        return a/n,weight(n),weight(n/d)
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
        return s,u*s,u*s/np.linalg.norm([a,b])
    if key=='03.07':
        return max(0,1-(-h)),math.exp(-(-h)),p*np.dot([u],[a])
    if key=='03.08':
        loss=lambda t:-math.log(expit(t))
        return loss(-d),derivative(loss,-d),-h*derivative(lambda t:loss(-d+u*t*a),0)
    if key=='03.09':
        v=np.log([a,b,c])
        return np.exp(v).sum(),softmax(v)[1],softmax(v+[math.log(2),0,0])[1]
    if key=='03.11':
        penalty=lambda v:h*np.dot([a,v],[a,v])/2
        return h*np.linalg.norm([a,-b],1),penalty(-b),derivative(penalty,-b)
    if key=='04.01':
        norm=np.linalg.norm([a,b])
        return norm,1/norm-(-1/norm),2/np.linalg.norm([2*a,2*b])
    if key=='04.02':
        slacks=np.clip(1-np.array([p,-h]),0,None)
        return slacks[0],d*slacks.sum(),a*a/2+d*np.maximum(0,1-np.array([p,1])).sum()
    if key=='04.03':
        return np.linalg.solve([[1]],[1-b])[0],sum([h,d]),1-p
    if key=='04.04':
        phi=lambda x,y:np.array([x*x,math.sqrt(2)*x*y,y*y])
        kernel=phi(a,1)@phi(1,b)
        return np.dot([a,1],[1,b]),kernel,u*h*kernel
    if key=='04.05':
        v=-h*np.linalg.norm([math.sqrt(d)])**2
        return v,np.exp(v),-v/(2*math.sqrt(d))**2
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
        return np.dot([a,b],[1,-2]),gain(0)/(gain(0)-gain(1)),gain(c)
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
        return before,after,before-(n-1)/n*after
    if key=='05.08':
        missed=np.prod([(n-1)/n]*n)
        return (n-1)/n,missed,sum(1-missed for _ in range(n))
    if key=='06.01':
        joint=np.array([1-p,p])*[.2,.8]
        return joint[1],joint.sum(),joint[1]/joint.sum()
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
        B=A+d*np.eye(2)
        return np.linalg.cond(A),np.linalg.eigvalsh(B).min(),np.linalg.cond(B)
    if key=='07.01':
        return math.comb(a,2),math.comb(a+b,2)-math.comb(a,2)-math.comb(b,2),math.comb(a,2)+math.comb(b,2)
    if key=='07.02':
        pts=np.array([b]*a+[c])
        return sum(pts[:-1]),pts.mean(),sum((pts-pts.mean())**2)
    if key=='07.03':
        v=np.array([p*a,(1-p)*b])
        return v[0],v[0]/v.sum(),np.mean([h]*n)
    if key=='07.06':
        au,av=a/(a+b),b/(a+b)
        return au,-au*av,au+av-au*av
    if key=='07.07':
        return np.interp(h,[0,1],[a,b]),float(a),np.interp(h*p,[0,1],[a,b])
    if key=='07.12':
        lam=np.array([n,d,1.])
        return lam[1:].sum(),lam[1:].sum()/lam.sum(),lam[2:].sum()/lam.sum()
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
        return np.dot([1,-1,1],[a,b,c]),np.average([1,-1,1],weights=[a,b,c]),np.average([1,0],weights=[a,c])
    if key=='08.02':
        m=-a
        return max(0,1-m),(1-m)**2,np.log(np.exp(-m))
    if key=='08.04':
        q=c/b
        return q,float(q<=h),np.log((1+1/n)/(1/n))/2
    if key=='08.08':
        return np.square(a-b),np.sum([p,(a-b)**2,h]),h/n
    if key=='08.09':
        mix=np.dot([p,1-p],[a,b])
        return mix,(mix-c)**2,np.dot([p,1-p],np.square([a-c,b-c]))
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
        return residual,b+h*residual,loss(b+h*residual)
    if key=='08.06':
        vals=np.arange(-a,b+1)
        return len(vals),sum((-a<vals)&(vals<=0)),sum((-1<vals)&(vals<=b))
    if key=='08.07':
        return len(np.eye(c)),1-np.prod([(c-1)/c]*d),math.comb(n-1,a-1)/math.comb(n,a)/c
    if key=='11.01':
        score=lambda second,bias:np.dot([1,second,1],[a,b,bias])
        return score(0,z),score(1,z),max(t for t in range(-30,1) if score(1,t)<=0)
    if key=='11.02':
        w1,w2=np.zeros((b,a)),np.zeros((d,b))
        return w1.size,w2.size+d,w1.size+w2.size+b+d
    if key=='11.03':
        loss=lambda t:(t-1)**2/2
        s=math.log(p/(1-p))
        return derivative(loss,p),derivative(lambda v:loss(expit(v)),s),derivative(lambda v:loss(expit(s+a*v)),0)
    if key=='11.05':
        keep=1-p
        active=a/keep
        var=np.average([(0-a)**2,(active-a)**2],weights=[p,keep])
        return keep,active,var
    if key=='11.06':
        windows=np.lib.stride_tricks.sliding_window_view(np.zeros((n,n)),(3,3))
        return len(windows),windows[:,:,0,0].size,len(windows[::2])
    if key=='11.07':
        neighbors=[b]*a
        return sum(neighbors),np.mean(neighbors+[c]),np.mean(neighbors+[c,c])
    if key=='11.09':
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
    if key=='05.03':return -np.log2(2.**(-a)),np.dot([p,1-p],[0,1]),1-np.dot([p,1-p],[1,0])
    if key=='06.06':return np.mean([a,b]),np.var([a,b]),np.cov([a,b],[0,c],bias=True)[0,1]
    if key=='06.07':return np.square(b/a),1/(1/a),np.log(np.exp(-.5*(b/a)**2)/a/np.exp(-.5*b*b))
    if key=='07.11':return 1-p,-np.dot([h,1-h],np.log([p,1-p])),np.log(2)+np.dot([h,1-h],np.log([h,1-h]))
    if key=='11.04':return sum([h]*a),np.mean([0,a*h]),1/(n/2)
    if key=='11.08':return a*p,np.prod([p]*d),derivative(lambda t:a*np.prod([t]*d),p)
    if key=='11.10':return np.dot([p],[h]),np.average([h,-.5],weights=[p,1-p]),derivative(lambda x:p*x-.5*(1-p),h)
    if key=='11.12':return len([1]+[0]*a),-sum(np.log([.5]*(a+1))),derivative(lambda s:np.logaddexp(0,s),np.log(p/(1-p)))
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
