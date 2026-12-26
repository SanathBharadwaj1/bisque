"""Half-second Apple study. Only aggregate metrics leave the local replay."""
from pathlib import Path
import sys,json,hashlib
from dataclasses import dataclass
import numpy as np
from scipy.special import expit
from scipy.stats import nbinom,poisson
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from bisque.cross_hawkes import history, segments, objective, CAP, N, BURN
from bisque.cross_distribution import fit_shapes
from bisque.cross_validation import block_ratio
from bisque.mbo_cross_ingest import DEVELOPMENT,VALIDATION,HOLDOUT,open_seconds
from bisque.mbo import TRAIN,VALID,TEST
from bisque.matched import load_apple
from verify_totals import require
from bursts import tail
from holdout import geometric

WEEKS=(TRAIN+VALID,TEST,DEVELOPMENT,VALIDATION)
GRID=slice(600,N-600)
LAGS=(0,5,25)
COSTS=(1,4,9)
TINY=1e-15

@dataclass
class Day:
    date:str
    y:np.ndarray
    h:np.ndarray
    book:np.ndarray
    grid:np.ndarray
    checks:dict

def features(raw,g):
    # Grid rows begin at the decision. Columns 5 onwards are outcome-only.
    bid,ask,bq,aq=g[:,1:5].T
    return np.column_stack((np.log((ask-bid)/1e7),np.log1p(bq),np.log1p(aq),
                            (bq-aq)/(bq+aq),np.log1p(raw[599:N-601,:6])))

def read(root,date,receipt=None):
    path=Path(root)/('AAPL_'+date)
    meta=json.loads(path.with_suffix('.diag.json').read_text())
    expect={} if receipt is None else dict(member_sha256=receipt['member_sha256'],raw_rows=receipt['records'])
    y=load_apple(root,date,expect)
    require(meta['regular_invalid_or_crossed_groups']==0 and meta['clamped_receive_timestamps']==0,'book or clock')
    a=np.loadtxt(path.with_suffix('.counts.csv'),delimiter=',',skiprows=1,dtype=np.int64)
    raw=np.zeros((N,7),dtype=np.int64)
    np.add.at(raw,a[:,0]//5,a[:,1:])
    require(np.array_equal(y,raw[:,4:6]),'execution map')
    g=np.loadtxt(path.with_suffix('.grid.csv'),delimiter=',',skiprows=1,dtype=np.int64)
    require(g.shape==(45600,15) and np.array_equal(g[:,0],open_seconds(date)*10**9+np.arange(N)[GRID]*500000000),'grid time')
    require(np.array_equal(g[:-1,5:9],g[1:,1:5]),'grid continuity')
    for i in [1,5]:
        require(np.all((g[:,i]>0)&(g[:,i+1]>g[:,i])&(g[:,i+2]>0)&(g[:,i+3]>0)),'quote invalid')
    require(np.isin(g[:,9:], [3,4,5,6,7,8]).all(),'shadow status')
    checks={k:meta[k] for k in ['raw_rows','executions','member_sha256','regular_events','bad_clock_flags','priority_mismatch']}
    checks['rth_executions']=int(y.sum())
    return Day(date,y,history(y).reshape(N,8),features(raw,g),g,checks)

def fit_mean(days):
    # Equivalent to the two own-symbol regressions in the eight-mark fit.
    y=np.concatenate([d.y[BURN:] for d in days])
    rates=y.mean(axis=0)
    require(np.all(rates>0),'empty training side')
    x=np.concatenate([d.h[BURN:] for d in days])/np.tile(rates,4)
    s=np.tile(segments()[BURN:],len(days))
    ns=np.bincount(s)
    params=[]
    for i in range(2):
        v=y[:,i]
        seasonal=np.maximum(np.bincount(s,weights=v)/ns,1e-8)
        pos=v>0
        res=minimize(objective,np.r_[seasonal/rates[i]*.85,np.full(8,.1/8)],jac=True,
                     args=(x[pos],v[pos],s[pos],x.sum(0),ns,rates[i]),method='SLSQP',
                     bounds=[(1e-9,None)]*13+[(0,CAP)]*8,
                     constraints={'type':'ineq','fun':lambda a:CAP-a[13:].sum(),
                                  'jac':lambda a:np.r_[np.zeros(13),-np.ones(8)]},
                     options={'ftol':2e-9,'maxiter':300})
        require(res.success and res.x[13:].sum()<=CAP+1e-7,'unstable fit')
        params.append(res.x*rates[i]/np.r_[np.ones(13),np.tile(rates,4)])
    return np.stack(params,axis=1).tolist()

def predict(d,mean):
    w=np.asarray(mean)
    return w[segments()[GRID]]+d.h[GRID]@w[13:]

def logit(x,z):
    center=x.mean(0)
    scale=np.maximum(x.std(0),1e-8)
    a=np.column_stack((np.ones(len(z)),(x-center)/scale))
    z=z.astype(float)
    require(0<z.mean()<1,'constant truth')
    def obj(b):
        t=a@b
        return (np.mean(np.logaddexp(0,t)-z*t)+.00005*(b[1:]@b[1:]),
                a.T@(expit(t)-z)/len(t)+.0001*np.r_[0.,b[1:]])
    opt=minimize(obj,np.zeros(a.shape[1]),jac=True,method='BFGS',options={'gtol':1e-8})
    require(np.isfinite(opt.fun) and max(abs(opt.jac))<1e-6,'logit fit')
    return dict(center=center.tolist(),scale=scale.tolist(),b=opt.x.tolist())

def prob(obj,x):
    p=expit(obj['b'][0]+((x-obj['center'])/obj['scale'])@obj['b'][1:])
    return np.clip(p,TINY,1-TINY)

def design(mu,x):
    return {'intensity':np.log(mu),'order_book':x,'full':np.column_stack((np.log(mu),x))}

def train(days):
    require(len(days)==5 and [d.date for d in days]==sorted({d.date for d in days}),'training split')
    mean=fit_mean(days[:3])
    cal=days[3:]
    mu=np.concatenate([predict(d,mean) for d in cal])
    y=np.concatenate([d.y[GRID] for d in cal])
    x=np.concatenate([d.book for d in cal])
    X=design(mu,x)
    z=y.sum(1)>=10
    return dict(dates=[d.date for d in days],mean=mean,
                r=fit_shapes(y,mu,'independent_nb'),
                common=fit_shapes(y.reshape(-1,1),mu.reshape(-1,1),'independent_nb')[0],
                gate={k:[logit(X[k],y[:,i]>0) for i in range(2)] for k in ('intensity','full')},
                direct={k:logit(xx,z) for k,xx in X.items()},
                frequency=float(z.mean()),simple=logit(np.log(mu.sum(1,keepdims=True)),z))

def occurrence(y,p):
    return np.where(y>0,np.log(p),np.log1p(-p))

def hurdle_tail(mu,r,gate):
    # Probability of total below 10 via a short triangular convolution.
    p=r/(r+mu)
    nz=-np.expm1(r*np.log(p))
    f=nbinom.pmf(np.arange(10)[:,None,None],r,p)*gate/nz
    f[0]=1-gate
    below=(f[:,:,0]*np.cumsum(f[:,:,1],axis=0)[::-1]).sum(0)
    return np.clip(1-below,0.,1.)

def predict_laws(mu,y,x,fit):
    r=np.array(fit['r'])
    nb=nbinom.logpmf(y,r,r/(r+mu))
    pp=poisson.logpmf(y,mu)
    c=fit['common']
    scores={'poisson':pp,'geometric':geometric(y,mu),'common_nb':nbinom.logpmf(y,c,c/(c+mu)),'nb':nb}
    nb_occ=occurrence(y,np.clip(-np.expm1(-r*np.log1p(mu/r)),TINY,1-TINY))
    pois_occ=np.where(y>0,np.log(-np.expm1(-mu)),-mu)
    X=design(mu,x)
    probs={'frequency':np.full(len(y),fit['frequency']),'poisson':poisson.sf(9,mu.sum(1)),
           'nb':tail(mu,r),'simple':prob(fit['simple'],np.log(mu.sum(1,keepdims=True)))}
    for k in fit['direct']:
        probs['direct_'+k]=prob(fit['direct'][k],X[k])
    for k,coefs in fit['gate'].items():
        p=np.column_stack([prob(b,X[k]) for b in coefs])
        scores['gate_'+k]=np.where(y>0,nb-nb_occ,0.)+occurrence(y,p)
        probs['gate_'+k]=hurdle_tail(mu,r,p)
    ll={k:v.sum(1) for k,v in scores.items()}
    require(np.isfinite(list(ll.values())).all() and np.isfinite(list(probs.values())).all(),'nonfinite')
    return ll,probs,(nb_occ-pois_occ).sum(1)

def exposure(g,alert,lag):
    j=9+2*LAGS.index(lag)
    status=g[:,j:j+2]
    filled=status==3
    mid=(g[:,5]+g[:,6])/2
    markout=np.column_stack((mid-g[:,1],g[:,2]-mid))/1e7
    keep=filled&~alert[:,None]
    return dict(fills=int(keep.sum()),withheld_fills=int((filled&~keep).sum()),
                gross_cents=float(markout[keep].sum()),net_cents=float((markout[keep]-.05).sum()),
                ambiguous=int(np.isin(status,[6,7,8]).sum()),stale=int((status==5).sum()))

def decision(z,p,ratio):
    alert=p>=1/(ratio+1)
    fp=int((alert&~z).sum())
    fn=int((~alert&z).sum())
    return dict(fp=fp,fn=fn,cost=fp+ratio*fn)

def test_day(d,f):
    require(d.date>max(f['dates']),'future fit')
    y=d.y[GRID]
    mu=predict(d,f['mean'])
    ll,p,occ=predict_laws(mu,y,d.book,f)
    marks=y.sum(1)
    z=marks>=10
    loss={k:(v-z)**2 for k,v in p.items()}
    burst={}
    for k,v in p.items():
        b=np.clip(v,TINY,1-TINY)
        burst[k]=dict(sq=float(loss[k].sum()),logloss=-float(occurrence(z,b).sum()),
                      expected=float(v.sum()),decisions={str(c):decision(z,v,c) for c in COSTS})
    shadow={k:{str(lag):exposure(d.grid,v>=.2,lag) for lag in LAGS}
            for k,v in dict(always_quote=np.zeros(len(y)),**p).items()}
    res=dict(date=d.date,train=f['dates'],marks=int(marks.sum()),bins=len(y),bursts=int(z.sum()),
             ll={k:float(v.sum()) for k,v in ll.items()},any_gain=float(occ.sum()),burst=burst,shadow=shadow)
    paired={'gate_full_vs_gate_intensity':(ll['gate_full']-ll['gate_intensity'],marks),
            'gate_full_vs_nb':(ll['gate_full']-ll['nb'],marks),
            'nb_vs_geometric':(ll['nb']-ll['geometric'],marks),
            'nb_vs_poisson':(ll['nb']-ll['poisson'],marks),
            'full_vs_simple_brier':(loss['simple']-loss['direct_full'],np.ones(len(y))),
            'full_vs_book_brier':(loss['direct_order_book']-loss['direct_full'],np.ones(len(y)))}
    return res,paired

def summary(r):
    days=[v[0] for v in r]
    n=sum(a['marks'] for a in days)
    b=sum(a['bins'] for a in days)
    count={k:-sum(a['ll'][k] for a in days)/n for k in days[0]['ll']}
    def contrast(k):
        pairs=[v[1][k] for v in r]
        score,lo,hi=block_ratio(*map(list,zip(*pairs)),5)
        means=[v.sum()/m.sum() for v,m in pairs]
        return dict(gain=score,low=lo,high=hi,days_won=int(sum(x>0 for x in means)),equal_day=float(np.mean(means)))
    bs={}
    for k in days[0]['burst']:
        vals=[a['burst'][k] for a in days]
        bs[k]=dict(brier=sum(v['sq'] for v in vals)/b,logloss=sum(v['logloss'] for v in vals)/b,
                   expected=sum(v['expected'] for v in vals)/b,
                   cost_per_1000={str(c):1000*sum(v['decisions'][str(c)]['cost'] for v in vals)/b for c in COSTS},
                   errors={key:sum(v['decisions']['4'][key] for v in vals) for key in ['fp','fn']})
    shadow={}
    for k,records in days[0]['shadow'].items():
        shadow[k]={}
        for l,rec in records.items():
            v={key:sum(d['shadow'][k][l][key] for d in days) for key in rec}
            v['net_cents_per_fill']=v['net_cents']/v['fills'] if v['fills'] else None
            v['net_cents_per_1000']=1000*v['net_cents']/b
            shadow[k][l]=v
    occur=sum(a['any_gain'] for a in days)/n
    return dict(dates=[d['date'] for d in days],marks=n,bins=b,bursts=sum(v['bursts'] for v in days),
                loss=count,contrasts={k:contrast(k) for k in r[0][1]},
                occurrence_gain=occur,positive_size_gain=count['poisson']-count['nb']-occur,
                burst=bs,shadow=shadow)

def grouped(r):
    return dict(weeks=[summary(r[i:i+5]) for i in range(0,len(r),5)],overall=summary(r),
                daily=[v[0] for v in r])

def history_run(folder):
    rec={s['date'].replace('-',''):s for s in json.loads((ROOT.parent/'results/v07/replay_receipt.json').read_text())['sources'] if s['symbol']=='AAPL'}
    data={d:read(folder,d,rec[d]) for week in WEEKS for d in week}
    runs=[]
    fits=[]
    for i,w in enumerate(WEEKS):
        f=train([data[d] for d in w])
        fits.append(f)
        print('Fit OK',f['dates'],flush=True)
        if i+1<len(WEEKS):
            runs.extend(test_day(data[d],f) for d in WEEKS[i+1])
    return dict(label='Retrospective Apple analysis, dates previously examined',fits=fits,
                sources={k:v.checks for k,v in data.items()},**grouped(runs))

def next_run(folder):
    model=json.loads((ROOT/'evidence/final_fit.json').read_text())
    require(tuple(model['dates'])==VALIDATION,'wrong model')
    return grouped([test_day(read(folder,d),model) for d in HOLDOUT])

if __name__=='__main__':
    result=history_run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as fh:
        json.dump(result,fh,indent=2,allow_nan=False)
    print(result['overall']['loss'])
