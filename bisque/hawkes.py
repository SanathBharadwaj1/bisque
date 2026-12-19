"""Convex nonnegative exponential-kernel Hawkes likelihoods.

Historical model: predictable, discrete-time conditional Poisson counts.
Continuous implementation: exact likelihood for strictly ordered events.
"""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import gammaln

CAP=.995
TAUS=(.02,.1,.5,2.)
MARKS=('add_bid','add_ask','cancel_bid','cancel_ask','execute_bid','execute_ask','other')

@dataclass(frozen=True)
class Data:
    # Rows only at occupied bins/events; exposure sums over ALL time.
    y: np.ndarray
    h: np.ndarray
    exposure: float
    hsum: np.ndarray
    @property
    def n(self):return float(self.y.sum())

@dataclass(frozen=True)
class Fit:
    base: np.ndarray
    alpha: np.ndarray
    iterations: tuple
    @property
    def rho(self):return float(np.max(np.abs(np.linalg.eigvals(self.alpha))))
    @property
    def row_max(self):return float(self.alpha.sum(axis=1).max())

def row_objective(theta,h,y,exposure,hsum,scale):
    """Scaled negative log likelihood (without factorial terms).
    theta[0] is baseline divided by scale. The rest is branching mass.
    """
    mu=theta[0]*scale
    lam=mu+h@theta[1:]
    n=max(float(y.sum()),1.)
    if np.any(lam<=0):return np.inf,np.zeros_like(theta)
    w=y/lam
    val=(mu*exposure+theta[1:]@hsum-y@np.log(lam))/n
    grad=np.r_[scale*(exposure-w.sum()),hsum-h.T@w]/n
    return float(val),grad

def fit(data,mode='full',cap=CAP):
    if mode not in ('full','diagonal','constant'):raise ValueError('bad mode')
    y,h=data.y,data.h
    if y.shape!=h.shape or data.hsum.shape!=(h.shape[1],) or data.exposure<=0:
        raise ValueError('shape/exposure mismatch')
    if min(y.min(initial=0),h.min(initial=0),data.hsum.min(initial=0))<0:
        raise ValueError('negative counts/history')
    d=y.shape[1];mu=np.zeros(d);a=np.zeros((d,d));its=[]
    for k in range(d):
        n=y[:,k].sum();scale=max(n/data.exposure,1e-12)
        if mode=='constant' or n==0:
            mu[k]=scale;its.append(0);continue
        cols=np.arange(d) if mode=='full' else np.array([k])
        keep=y[:,k]>0
        x=h[keep][:,cols];obs=y[keep,k];hs=data.hsum[cols]
        initial=np.r_[.7,np.full(len(cols),.15/len(cols))]
        c={'type':'ineq','fun':lambda p:cap-p[1:].sum(),
           'jac':lambda p:np.r_[0.,-np.ones(len(cols))]}
        res=minimize(row_objective,initial,args=(x,obs,data.exposure,hs,scale),
            jac=True,method='SLSQP',bounds=[(1e-8,None)]+[(0.,cap)]*len(cols),
            constraints=[c],options={'maxiter':250,'ftol':1e-10})
        if not res.success or not np.isfinite(res.fun) or res.x[1:].sum()>cap+1e-7:
            raise RuntimeError(f'{mode} mark {k}: {res.message}; mass {res.x[1:].sum()}')
        mu[k]=res.x[0]*scale;a[k,cols]=res.x[1:];its.append(res.nit)
    return Fit(mu,a,tuple(its))

def score(data,model,*,discrete=True):
    lam=model.base+data.h@model.alpha.T
    log=float(np.sum(data.y*np.log(lam)))
    penalty=float(model.base.sum()*data.exposure+model.alpha.sum(axis=0)@data.hsum)
    return log-penalty-(float(gammaln(data.y+1).sum()) if discrete else 0.)

@dataclass(frozen=True)
class Binned:
    bins_per_second:int
    seconds:int
    idx:np.ndarray
    counts:np.ndarray
    @property
    def d(self):return self.counts.shape[1]
    @property
    def n_bins(self):return self.seconds*self.bins_per_second
    def __post_init__(self):
        if self.bins_per_second<=0 or self.seconds<=0 or self.counts.shape[0]!=len(self.idx):
            raise ValueError('invalid binned shape')
        if len(self.idx)==0 or self.idx[0]<0 or self.idx[-1]>=self.n_bins or np.any(np.diff(self.idx)<=0):
            raise ValueError('invalid occupied bin indices')
        if np.any(self.counts<0) or np.any(self.counts.sum(axis=1)<=0):
            raise ValueError('invalid occupied counts')

def bin_events(time,kind,side,start,seconds,bins_per_second):
    if 10**9 % bins_per_second:raise ValueError('choose bins dividing one second in ns')
    # Integer nanoseconds prevent floating-point boundary ambiguity.
    idx=(np.rint(np.asarray(time)*1e9).astype(np.int64)-int(start*1e9))//(10**9//bins_per_second)
    keep=(idx>=0)&(idx<seconds*bins_per_second)
    typ=kind[keep];s=side[keep]
    code=np.where(typ==1,0,np.where(np.isin(typ,[2,3]),2,np.where(typ==4,4,6)))
    code=code+((code!=6)&(s==-1))
    bins,inv=np.unique(idx[keep],return_inverse=True)
    cnt=np.zeros((len(bins),len(MARKS)),dtype=np.int32)
    np.add.at(cnt,(inv,code),1)
    return Binned(bins_per_second,seconds,bins,cnt)

@dataclass(frozen=True)
class Design:
    b:Binned
    tau:float
    h:np.ndarray             # one row per occupied bin
    hs:np.ndarray            # sum of h over EVERY bin in each second
    ys:np.ndarray            # sum of counts per second
    def segment(self,lo,hi):
        if not 0<=lo<hi<=self.b.seconds:raise ValueError('invalid segment')
        i,j=np.searchsorted(self.b.idx,[lo*self.b.bins_per_second,hi*self.b.bins_per_second])
        return Data(self.b.counts[i:j],self.h[i:j],(hi-lo)*self.b.bins_per_second,self.hs[lo:hi].sum(axis=0))
    def total(self):
        # The sum of independent Poisson counts given history is Poisson.
        b=Binned(self.b.bins_per_second,self.b.seconds,self.b.idx,self.b.counts.sum(axis=1,keepdims=True))
        return Design(b,self.tau,self.h.sum(axis=1,keepdims=True),self.hs.sum(axis=1,keepdims=True),self.ys.sum(axis=1,keepdims=True))

def design(b,tau):
    if tau<=0:raise ValueError('positive decay required')
    q=np.exp(-1/(b.bins_per_second*tau))
    w=-np.expm1(-1/(b.bins_per_second*tau))
    h=np.empty_like(b.counts,dtype=float);hs=np.empty((b.seconds,b.d));ys=np.zeros_like(hs)
    # One dense column at a time, C-implemented recurrence. Memory O(T+dM)
    # rather than a dense T x d x grid feature tensor.
    for k in range(b.d):
        dense=np.zeros(b.n_bins,dtype=float);dense[b.idx]=b.counts[:,k]
        y=dense.reshape(b.seconds,b.bins_per_second).sum(axis=1);ys[:,k]=y
        z=lfilter([0.,w],[1.,-q],dense)
        h[:,k]=z[b.idx];hs[:,k]=z.reshape(b.seconds,b.bins_per_second).sum(axis=1)
    return Design(b,tau,h,hs,ys)

def lift_activity(model,proportions):
    p=np.asarray(proportions,float)
    return Fit(model.base[0]*p,model.alpha[0,0]*np.broadcast_to(p[:,None],(len(p),len(p))).copy(),model.iterations)

def fit_activity(des,lo,hi):
    total=des.total().segment(lo,hi)
    m=fit(total,'full')
    counts=des.ys[lo:hi].sum(axis=0)
    p=(counts+.5)/(counts.sum()+.5*len(counts))
    return lift_activity(m,p)

def second_scores(des,model,lo,hi):
    """Per-second full conditional likelihood incl. every empty-bin penalty."""
    b=des.b;s=b.bins_per_second
    i,j=np.searchsorted(b.idx,[lo*s,hi*s])
    lam=model.base+des.h[i:j]@model.alpha.T
    obs=b.counts[i:j]
    terms=np.sum(obs*np.log(lam)-gammaln(obs+1),axis=1)
    ll=np.bincount(b.idx[i:j]//s-lo,weights=terms,minlength=hi-lo)
    expect=model.base*s+des.hs[lo:hi]@model.alpha.T
    return ll-expect.sum(axis=1),des.ys[lo:hi],expect

def continuous_data(times,marks,d,tau,lo,hi):
    """Exact predictable intensity design and compensator on [lo,hi).
    History begins at first supplied event; use pre-lo history as burn-in.
    Strictly ordered event times are required (ties are rejected).
    """
    t=np.asarray(times,float);m=np.asarray(marks,int)
    if len(t)!=len(m) or not len(t) or np.any(np.diff(t)<=0) or tau<=0 or hi<=lo or not np.isin(m,np.arange(d)).all():
        raise ValueError('invalid continuous event stream; tied times unsupported')
    stop=np.searchsorted(t,hi);start=np.searchsorted(t,lo)
    hist=np.zeros((stop-start,d));state=np.zeros(d)
    for i in range(stop):
        if i:state*=np.exp(-(t[i]-t[i-1])/tau)
        if i>=start:hist[i-start]=state
        state[m[i]]+=1/tau
    # Integral of impulse density from max(lo,t_i) to hi.
    a=np.maximum(lo-t[:stop],0)
    w=np.exp(-a/tau)*(-np.expm1(-(hi-np.maximum(lo,t[:stop]))/tau))
    hs=np.bincount(m[:stop],weights=w,minlength=d)
    return Data(np.eye(d)[m[start:stop]],hist,hi-lo,hs)
