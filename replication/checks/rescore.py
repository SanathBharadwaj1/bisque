"""Second implementation of the four-symbol log scores. No Bisque imports.
Input consists of frozen parameter JSON, the private 100ms count grids and the scorecard.
"""
import json,sys
from pathlib import Path
from math import isclose
import numpy as np

SYMS=('AAPL','MSFT','NVDA','QQQ')
DAYS=['202504%02d'%i for i in range(7,12)] + ['202506%02d'%i for i in range(2,7)]
def read(p):return json.loads(p.read_text())
def ensure(ok,msg):
    if not ok:raise ValueError(msg)
def counts(p,d):
    series=np.zeros((46800,8),dtype=np.int64)
    for i,s in enumerate(SYMS):
        raw=np.loadtxt(p/(s+'_'+d+'.counts.csv'),skiprows=1,delimiter=',',dtype=np.int64,usecols=(0,5,6))
        for side in range(2):
            series[:,2*i+side]=np.bincount(raw[:,0]//5,weights=raw[:,1+side],minlength=46800)
    return series
def log_scores(k,mu,r):
    # Compute log p(0) plus the successive log ratios p(j)/p(j-1).
    # This avoids importing the research library or using SciPy distributions.
    a=np.arange(1,k.max()+1,dtype=float)
    logfact=np.r_[0,np.cumsum(np.log(a))][k]
    pois=-mu+k*np.log(mu)-logfact
    geom=-np.log1p(mu)-k*np.log1p(1/mu)
    nb=np.zeros_like(mu)
    for i,t in enumerate(r):
        rising=np.r_[0,np.cumsum(np.log(t+(a-1)))]
        nb[:,i]=-t*np.log1p(mu[:,i]/t)-k[:,i]*np.log1p(t/mu[:,i])+rising[k[:,i]]-logfact[:,i]
    return {'poisson':pois,'geometric':geom,'nb2':nb}
def reconstruct(grid,params,card):
    frozen=read(params/'v05/development_models.json');shapes=read(params/'v06/gamma_calibration.json')['shapes']
    checks=[];target=card['original_protocol']['daily']
    ensure(list(target)==DAYS,'dates')
    for d in DAYS:
        y=counts(grid,d)
        b=np.exp(-.5/np.array(frozen['taus_seconds']))[:,None]
        past=np.zeros((len(y),4,8))
        for i in range(1,len(y)):past[i]=b*past[i-1]+(1-b)*y[i-1]
        seen=y[240:];blocks=np.arange(240,len(y))//3600
        for i,s in enumerate(SYMS):
            ensure(seen[:,2*i:2*i+2].sum()==target[d][s]['marks'],'mark count')
        for mode,m in frozen['models'].items():
            pred=np.array(m['base'])[blocks]
            for j,K in enumerate(m['kernels']):pred+=past[240:,j]@np.asarray(K).T
            ensure((pred>0).all(),'bad conditional mean')
            for law,a in log_scores(seen,pred,shapes[mode]['independent_nb']).items():
                for i,s in enumerate(SYMS):
                    v=a[:,2*i:2*i+2].sum()
                    ref=target[d][s]['log_likelihood'][mode+'_'+law]
                    checks.append(abs(float(v)-ref))
                    ensure(isclose(v,ref,rel_tol=2e-10,abs_tol=1e-7),d+s+mode+law)
        print('Recalculated',d,flush=True)
    ensure(len(checks)==480,'expected 480 comparisons')
    return dict(comparisons=len(checks),max_abs_difference=max(checks),tolerance='rel 2e-10 or abs 1e-7',all_passed=True)
if __name__=='__main__':
    folder=Path(__file__).resolve().parents[1]
    result=reconstruct(Path(sys.argv[1]),folder.parent/'results',read(folder/'results.json'))
    print(json.dumps(result,indent=2))
