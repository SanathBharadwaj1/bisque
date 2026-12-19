"""Gamma-Poisson predictive distribution, with exact joint likelihood.

Groups independently share one Gamma(shape=r, rate=r) multiplier per bin.
Conditional means are frozen. Groups and dispersion are estimated ONLY on
the designated calibration partition.
"""
import math
import numpy as np
from scipy.special import gammaln, xlogy, betainc
from scipy.optimize import minimize_scalar
from scipy.stats import poisson, nbinom

DISTRIBUTIONS=('poisson','independent_nb','instrument_gamma','market_gamma')

def groups(mode,d=8):
    if mode=='poisson':return ()
    if mode=='independent_nb':return tuple((i,) for i in range(d))
    if mode=='instrument_gamma':
        if d%2:raise ValueError('instrument grouping requires pairs')
        return tuple((i,i+1) for i in range(0,d,2))
    if mode=='market_gamma':return (tuple(range(d)),)
    raise ValueError(mode)

def poisson_ll(y,mu):
    if np.any(mu<=0) or np.any(y<0):raise ValueError('invalid count or mean')
    return (xlogy(y,mu)-mu-gammaln(y+1)).sum(axis=-1)

def gamma_group_ll(y,mu,r):
    """Exact negative multinomial logpmf; no independence approximation."""
    if not np.isfinite(r) or r<=0 or np.any(mu<=0) or np.any(y<0):
        raise ValueError('invalid Gamma-Poisson parameters')
    n=y.sum(axis=-1);m=mu.sum(axis=-1)
    return (gammaln(r+n)-gammaln(r)-n*np.log(r)
            -(r+n)*np.log1p(m/r)+(xlogy(y,mu)-gammaln(y+1)).sum(axis=-1))

def fit_shapes(y,mu,mode):
    fits=[]
    for g in groups(mode,y.shape[-1]):
        yy=y[:,g];mm=mu[:,g]
        n=yy.sum(axis=1);m=mm.sum(axis=1)
        # Constants independent of shape dropped during minimization.
        def loss(logr):
            r=np.exp(logr)
            return float(-np.mean(gammaln(r+n)-gammaln(r)-n*logr-(r+n)*np.log1p(m/r)))
        res=minimize_scalar(loss,bounds=(-8.,16.),method='bounded',options={'xatol':1e-8})
        if not res.success:raise RuntimeError(f'Gamma shape fit failed {mode} {g}')
        fits.append(float(np.exp(res.x)))
    return fits

def joint_ll(y,mu,mode,shapes=()):
    if mode=='poisson':return poisson_ll(y,mu)
    gg=groups(mode,y.shape[-1])
    if len(shapes)!=len(gg):raise ValueError('wrong number of fitted shapes')
    return sum(gamma_group_ll(y[:,g],mu[:,g],r) for g,r in zip(gg,shapes))

def marginal_shape(mode,shapes,d=8):
    if mode=='poisson':return np.full(d,np.inf)
    out=np.zeros(d)
    for g,r in zip(groups(mode,d),shapes):out[list(g)]=r
    if np.any(out<=0):raise ValueError('missing shape')
    return out

def marginal_diagnostics(y,mu,mode,shapes,u):
    # The same randomized PIT uniforms are reused across models for a paired check.
    if y.shape!=mu.shape or u.shape!=y.shape:raise ValueError('mismatched arrays')
    r=marginal_shape(mode,shapes,y.shape[-1])
    if mode=='poisson':
        prev=poisson.cdf(y-1,mu);mass=poisson.pmf(y,mu)
        low=poisson.ppf(.05,mu);high=poisson.ppf(.95,mu)
    else:
        p=r/(r+mu)
        prev=np.where(y>0,betainc(r,y,p),0.0)
        mass=np.exp(gammaln(r+y)-gammaln(r)-gammaln(y+1)-r*np.log1p(mu/r)+xlogy(y,mu/(r+mu)))
        low=nbinom.ppf(.05,r,p);high=nbinom.ppf(.95,r,p)
    pit=np.clip(prev+u*mass,0.,1.)
    covered=(y>=low)&(y<=high)
    hist=np.histogram(pit,bins=np.linspace(0,1,11))[0]
    return {'interval_90_coverage':float(covered.mean()),'interval_90_mean_width':float((high-low).mean()),
            'lower_tail_rate':float((y<low).mean()),'upper_tail_rate':float((y>high).mean()),
            'pit_hist':hist.tolist(),'pit_l1_uniform':float(np.abs(hist/hist.sum()-.1).sum()),
            'marginal_observations':int(y.size)}

def conditional_second_moments(mu,mode,shapes):
    """Mean across time of model-implied residual second-moment matrices."""
    ans=np.diag(mu.mean(axis=0));n=len(mu)
    for g,r in zip(groups(mode,mu.shape[-1]),shapes):
        ix=np.ix_(g,g);ans[ix]+=mu[:,g].T@mu[:,g]/(n*r)
    return ans

def observed_second_moments(y,mu):
    e=y-mu
    return e.T@e/len(e)
