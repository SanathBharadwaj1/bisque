"""Eight-mark seasonal, stable cross-instrument count process (development only).

All training/scoring data remain local. Models and aggregate metrics are safe
research outputs, subject to the user's applicable data-license terms.
"""
import argparse,csv,json,hashlib
from dataclasses import dataclass
from functools import partial
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import gammaln
from .mbo_cross_ingest import SYMBOLS,DEVELOPMENT
from .empirical import save_csv

TAUS=(.5,2.,10.,60.)
DT=.5
CAP=.98
RIDGE=.001
BURN=240
N=46800
D=8
MODES=('seasonal','own','pooled_external','cross')
MARKS=tuple(f'{s}:{side}' for s in SYMBOLS for side in ('resting_bid','resting_ask'))

@dataclass
class Session:
    day:str
    counts:np.ndarray
    provenance:dict

def load_day(root,day):
    y=[];provenance={}
    for s in SYMBOLS:
        pre=Path(root)/f'{s}_{day}'
        d=json.loads(pre.with_suffix('.diag.json').read_text())
        a=np.loadtxt(pre.with_suffix('.counts.csv'),delimiter=',',skiprows=1,dtype=np.int64,ndmin=2)
        if d['symbol']!=s or d['date'].replace('-','')!=day or d['count_bin_ms']!=100:
            raise ValueError(f'mislabelled source {s} {day}')
        if not np.all(a[:,0]>=0) or not np.all(a[:,0]<234000) or np.any(np.diff(a[:,0])<=0) or np.any(a[:,1:]<0):
            raise ValueError('invalid source count grid')
        if int(a[:,1:].sum())!=d['regular_events']:raise ValueError('mark count conservation failed')
        g=np.loadtxt(pre.with_suffix('.grid.csv'),delimiter=',',skiprows=1,dtype=np.int64,ndmin=2)
        if g.shape!=(45600,15) or not np.all(np.diff(g[:,0])==500000000):
            raise ValueError('invalid decision grid')
        if g[0,0]!=d['session_open_utc_seconds']*10**9+300*10**9 or not np.array_equal(g[:-1,5:9],g[1:,1:5]):
            raise ValueError('discontinuous or misaligned grid')
        v=np.zeros((N,2),dtype=np.int64)
        np.add.at(v,a[:,0]//5,a[:,5:7]) # bin, add bid/ask, cancel bid/ask, execute bid/ask, other
        y.append(v)
        provenance[s]={k:d[k] for k in ('member_sha256','raw_rows','regular_events','bad_clock_flags','clamped_receive_timestamps','regular_invalid_or_crossed_groups','priority_mismatch','level_audits')}
    return Session(day,np.concatenate(y,axis=1),provenance)

def history(y,taus=TAUS):
    """H[k,t]=(1-a)Y[t-1]+aH[k,t-1], no current-bin access."""
    y=np.asarray(y,dtype=float)
    return np.stack([lfilter([0.,1.-np.exp(-DT/tau)],[1.,-np.exp(-DT/tau)],y,axis=0) for tau in taus],axis=1)

def segments(n=N):
    return np.arange(n)//3600 # 13 half-hour regimes

def design(sessions):
    return (np.concatenate([s.counts[BURN:] for s in sessions]),
            np.concatenate([history(s.counts)[BURN:] for s in sessions]),
            np.tile(segments()[BURN:],len(sessions)))

def pool_matrix(i,mode,d=D,k=len(TAUS)):
    # maps transformed coefficients to all rate-normalized source marks
    own=[2*(i//2),2*(i//2)+1];ext=[j for j in range(d) if j not in own]
    group=[]
    for l in range(k):
        for j in (range(d) if mode=='cross' else own):
            x=np.zeros(k*d);x[l*d+j]=1;group.append(x)
        if mode=='pooled_external':
            x=np.zeros(k*d);x[l*d+np.array(ext)]=1/len(ext);group.append(x)
    return np.array(group).T

def expanded_ridge(pm):
    """Gram penalty in the common rate-normalized lag basis."""
    return RIDGE * (pm.T @ pm)


def objective(theta,h,y,seg,hsum,nseg,rate,lam_ridge=RIDGE,*,penalty=None):
    b=theta[:13];w=theta[13:];m=b[seg]+h@w
    if np.any(m<=0):return float('inf'),np.zeros_like(theta)
    n=max(float(y.sum()),1.);mu=rate*m
    grad_penalty = lam_ridge*w if penalty is None else penalty@w
    ridge = lam_ridge*(w@w) if penalty is None else w@grad_penalty
    value=(rate*(nseg@b+hsum@w)-y@np.log(mu))/n+ridge/2
    ratio=y/m
    gb=(rate*nseg-np.bincount(seg,weights=ratio,minlength=13))/n
    gw=(rate*hsum-h.T@ratio)/n+grad_penalty
    return float(value),np.r_[gb,gw]

@dataclass
class Model:
    mode:str
    rates:np.ndarray
    base:np.ndarray # 13 x 8 in physical counts/bin
    kernels:np.ndarray # K x 8 target x 8 source in branching units
    iterations:list
    @property
    def rho(self):return float(np.max(np.abs(np.linalg.eigvals(self.kernels.sum(axis=0)))))
    @property
    def cap(self):
        b=self.kernels.sum(axis=0)
        return float(np.max((b@self.rates)/self.rates))
    def predict(self,y):
        h=history(y);return self.base[segments(len(y))]+np.einsum('nkj,kij->ni',h,self.kernels,optimize=True)
    def json(self):
        return dict(mode=self.mode,rates=self.rates.tolist(),base=self.base.tolist(),kernels=self.kernels.tolist(),rho=self.rho,weighted_row_mass=self.cap,iterations=self.iterations)

def fit(y,h,seg,mode,*,matched=False):
    """Leave the historical parameterization as default for original replications."""
    rates=np.maximum(y.mean(axis=0),1e-8);nseg=np.bincount(seg,minlength=13)
    base=np.zeros((13,D));kernels=np.zeros((len(TAUS),D,D));its=[]
    hn=(h/rates[None,None,:]).reshape(len(y),-1)
    for i in range(D):
        obs=y[:,i]
        seasonal=np.maximum(np.bincount(seg,weights=obs,minlength=13)/np.maximum(nseg,1),1e-8)
        if mode=='seasonal':
            base[:,i]=seasonal;its.append(0);continue
        pm=pool_matrix(i,mode);x=hn@pm;positive=obs>0
        xp=np.ascontiguousarray(x[positive]);m=x.shape[1]
        xsum=x.sum(axis=0)
        initial=np.r_[np.maximum(seasonal/rates[i]*.85,1e-5),np.full(m,.1/m)]
        con={'type':'ineq','fun':lambda p:CAP-p[13:].sum(),'jac':lambda p:np.r_[np.zeros(13),-np.ones(m)]}
        loss = partial(objective, penalty=expanded_ridge(pm)) if matched else objective
        res=minimize(loss,initial,args=(xp,obs[positive],seg[positive],xsum,nseg,rates[i]),
            jac=True,method='SLSQP',bounds=[(1e-9,None)]*13+[(0,CAP)]*m,
            constraints=[con],options={'maxiter':300,'ftol':2e-9})
        if not res.success or res.x[13:].sum()>CAP+1e-7:raise RuntimeError(f'{mode} {MARKS[i]} {res.message}')
        base[:,i]=rates[i]*res.x[:13]
        kernels[:,i,:]=(pm@res.x[13:]).reshape(len(TAUS),D)*rates[i]/rates[None,:]
        its.append(int(res.nit))
        print('fit',mode,MARKS[i],'iterations',res.nit,flush=True)
    model=Model(mode,rates,base,kernels,its)
    if model.rho>CAP+1e-7 or model.cap>CAP+1e-7:raise AssertionError('stability violation')
    return model

def evaluate(s,model):
    y=s.counts[BURN:];pred=model.predict(s.counts)[BURN:]
    ll=y*np.log(pred)-pred-gammaln(y+1)
    rows=[]
    for j,symbol in enumerate(SYMBOLS):
        obs=y[:,2*j:2*j+2].sum(axis=1);mu=pred[:,2*j:2*j+2].sum(axis=1)
        residual=(obs-mu)/np.sqrt(np.maximum(mu,1e-12));n=int(obs.sum());log=float(ll[:,2*j:2*j+2].sum())
        rows.append({'date':s.day,'symbol':symbol,'model':model.mode,'executions':n,'log_likelihood':log,'log_score_per_execution':log/n,'count_ratio':float(mu.sum()/n),'pearson_sd':float(residual.std()),'rho':model.rho})
    return rows

def train_development(root,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    days=[load_day(root,d) for d in DEVELOPMENT[:3]];y,h,seg=design(days)
    models={mode:fit(y,h,seg,mode) for mode in MODES}
    meta={'status':'development_only','marks':MARKS,'taus_seconds':TAUS,'bin_ms':500,'burn_seconds':120,
          'training_dates':DEVELOPMENT[:3],'development_check_dates':DEVELOPMENT[3:],'ridge':RIDGE,'stability_cap':CAP,
          'training_provenance':{s.day:s.provenance for s in days},
          'models':{k:v.json() for k,v in models.items()}}
    (out/'development_models.json').write_text(json.dumps(meta,indent=2)+'\n')

def evaluate_development(root,out):
    out=Path(out)
    raw=(out/'development_models.json').read_bytes()
    meta=json.loads(raw)
    assert tuple(meta['training_dates'])==DEVELOPMENT[:3]
    assert tuple(meta['development_check_dates'])==DEVELOPMENT[3:]
    models={k:Model(k,np.array(m['rates']),np.array(m['base']),np.array(m['kernels']),m['iterations']) for k,m in meta['models'].items()}
    days=[load_day(root,d) for d in DEVELOPMENT[3:]]
    rows=[r for s in days for model in models.values() for r in evaluate(s,model)]
    save_csv(out/'development_scores.csv',rows)
    contrasts=[]
    for baseline in MODES[:-1]:
        for sym in (*SYMBOLS,'ALL'):
            sel=[r for r in rows if sym=='ALL' or r['symbol']==sym]
            c=[r for r in sel if r['model']=='cross'];b=[r for r in sel if r['model']==baseline]
            assert sum(r['executions'] for r in c)==sum(r['executions'] for r in b)
            val=(sum(r['log_likelihood'] for r in c)-sum(r['log_likelihood'] for r in b))/sum(r['executions'] for r in c)
            contrasts.append({'symbol':sym,'baseline':baseline,'cross_delta_nats_per_execution':val,'scored_executions':sum(r['executions'] for r in c)})
    save_csv(out/'development_contrasts.csv',contrasts)
    (out/'source_provenance.json').write_text(json.dumps({**meta['training_provenance'],**{s.day:s.provenance for s in days}},indent=2)+'\n')
    (out/'development_score_provenance.json').write_text(json.dumps({'model_sha256':hashlib.sha256(raw).hexdigest(),'status':'development_only'},indent=2)+'\n')
    print('development contrasts', [r for r in contrasts if r['symbol']=='ALL'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--output',required=True)
    p.add_argument('--phase',choices=['train','evaluate','both'],default='both');a=p.parse_args()
    if a.phase in ('train','both'):train_development(a.data,a.output)
    if a.phase in ('evaluate','both'):evaluate_development(a.data,a.output)
