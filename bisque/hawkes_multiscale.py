"""Exploratory multiscale predictable Hawkes with weighted stability bound."""
import argparse,json
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln
from .hawkes import design,bin_events,Binned,Data,row_objective,CAP,MARKS
from .hawkes_study import bootstrap,acf
from .lob import read_zip,validate_sessions
from .empirical import save_csv

SCALES=(.002,.05,1.,30.)

@dataclass(frozen=True)
class MultiFit:
    base:np.ndarray
    matrices:np.ndarray   # K, target, source
    weighted_max:float
    iterations:tuple
    @property
    def mass(self):return self.matrices.sum(axis=0)
    @property
    def rho(self):return float(np.max(np.abs(np.linalg.eigvals(self.mass))))
    @property
    def coef(self):return self.matrices.transpose(1,0,2).reshape(len(self.base),-1)

@dataclass(frozen=True)
class MultiDesign:
    b:Binned
    taus:tuple
    h:np.ndarray
    hs:np.ndarray
    ys:np.ndarray
    def segment(self,lo,hi):
        i,j=np.searchsorted(self.b.idx,[lo*self.b.bins_per_second,hi*self.b.bins_per_second])
        return Data(self.b.counts[i:j],self.h[i:j],(hi-lo)*self.b.bins_per_second,self.hs[lo:hi].sum(axis=0))
    def total(self):
        d=self.b.d;k=len(self.taus)
        b=Binned(self.b.bins_per_second,self.b.seconds,self.b.idx,self.b.counts.sum(axis=1,keepdims=True))
        return MultiDesign(b,self.taus,self.h.reshape(-1,k,d).sum(axis=2),self.hs.reshape(-1,k,d).sum(axis=2),self.ys.sum(axis=1,keepdims=True))

def multi_design(b,taus):
    ds=[design(b,t) for t in taus]
    return MultiDesign(b,tuple(taus),np.concatenate([x.h for x in ds],axis=1),
                       np.concatenate([x.hs for x in ds],axis=1),ds[0].ys)

def fit_multi(data,k,mode='full',cap=CAP):
    d=data.y.shape[1]
    if data.h.shape!=(len(data.y),k*d) or data.hsum.shape!=(k*d,) or mode not in ('full','diagonal'):
        raise ValueError('invalid multiscale design')
    rates=np.maximum(data.y.sum(axis=0)/data.exposure,1e-12)
    bases=np.zeros(d);mat=np.zeros((k,d,d));its=[];bound=[]
    for i in range(d):
        if not data.y[:,i].sum():bases[i]=rates[i];its.append(0);bound.append(0.);continue
        cols=np.arange(k*d) if mode=='full' else np.arange(k)*d+i
        keep=data.y[:,i]>0
        weight=rates[i]/rates[cols%d]
        h=data.h[keep][:,cols]*weight;hsum=data.hsum[cols]*weight
        initial=np.r_[.7,np.full(len(cols),.15/len(cols))]
        con={'type':'ineq','fun':lambda p:cap-p[1:].sum(),'jac':lambda p:np.r_[0.,-np.ones(len(cols))]}
        res=minimize(row_objective,initial,args=(h,data.y[keep,i],data.exposure,hsum,rates[i]),jac=True,method='SLSQP',
              bounds=[(1e-8,None)]+[(0.,cap)]*len(cols),constraints=[con],options={'maxiter':500,'ftol':1e-10})
        if not res.success or res.x[1:].sum()>cap+1e-7:raise RuntimeError(f'multiscale mark {i}: {res.message}')
        bases[i]=res.x[0]*rates[i];mat[cols//d,i,cols%d]=res.x[1:]*weight
        its.append(res.nit);bound.append(res.x[1:].sum())
    result=MultiFit(bases,mat,float(max(bound)),tuple(its))
    if result.rho>=1.:raise AssertionError('violated stability')
    return result

def fit_activity(des,lo,hi):
    m=fit_multi(des.total().segment(lo,hi),len(des.taus))
    count=des.ys[lo:hi].sum(axis=0);p=(count+.5)/(count.sum()+.5*len(count))
    matrices=m.matrices[:,0,0,None,None]*np.broadcast_to(p[:,None],(len(p),len(p)))[None,:,:]
    return MultiFit(m.base[0]*p,matrices,m.weighted_max,m.iterations)

def seconds(des,m,lo,hi):
    b=des.b;s=b.bins_per_second;i,j=np.searchsorted(b.idx,[lo*s,hi*s])
    y=b.counts[i:j];lam=m.base+des.h[i:j]@m.coef.T
    log=np.sum(y*np.log(lam)-gammaln(y+1),axis=1)
    expect=m.base*s+des.hs[lo:hi]@m.coef.T
    ll=np.bincount(b.idx[i:j]//s-lo,weights=log,minlength=hi-lo)-expect.sum(axis=1)
    return ll,des.ys[lo:hi],expect

def run(sessions,out):
    validate_sessions(sessions);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=[];params=[];cals=[];scores=[];counts=[]
    for s in sessions:
        if np.any(s.kind==7) or s.time[0]>34201 or s.time[-1]<57599:raise ValueError('need full session without halt')
        b=bin_events(s.time,s.kind,s.side,34200,23400,100)
        if b.counts.sum()!=s.n:raise ValueError('excluded events')
        single=multi_design(b,(.02,));multi=multi_design(b,SCALES)
        models={'weighted_single':(single,fit_multi(single.segment(0,18720),1)),
                'multiscale_activity':(multi,fit_activity(multi,0,18720)),
                'multiscale_diagonal':(multi,fit_multi(multi.segment(0,18720),len(SCALES),'diagonal')),
                'multiscale_full':(multi,fit_multi(multi.segment(0,18720),len(SCALES)))}
        sr={}
        for mode,(des,m) in models.items():
            ll,obs,pred=seconds(des,m,18720,23400);c=obs.sum(axis=1);sr[mode]=ll
            res=(c-pred.sum(axis=1))/np.sqrt(np.maximum(pred.sum(axis=1),1e-12))
            rows.append({'session':s.name,'model':mode,'test_events':int(c.sum()),'test_log_score_per_event':float(ll.sum()/c.sum()),
                         'rho':m.rho,'weighted_max_row_mass':m.weighted_max,'observed':int(c.sum()),'expected':float(pred.sum()),
                        'resid_mean':float(res.mean()),'resid_sd':float(res.std()),'resid_acf1':acf(res),'resid_acf10':acf(res,10),
                        'iterations':sum(m.iterations)})
            for i,target in enumerate(MARKS):
                r=(obs[:,i]-pred[:,i])/np.sqrt(np.maximum(pred[:,i],1e-12))
                cals.append({'session':s.name,'model':mode,'mark':target,'observed':int(obs[:,i].sum()),'expected':float(pred[:,i].sum()),'resid_sd':float(r.std()),'resid_acf1':acf(r)})
                for j,source in enumerate(MARKS):
                    for k,t in enumerate(des.taus):
                        params.append({'session':s.name,'model':mode,'target':target,'source':source,'tau_seconds':t,'branching_mass':float(m.matrices[k,i,j]),'base_per_second':float(m.base[i]*100)})
            print(rows[-1],flush=True)
        scores.append(sr);counts.append(c)
    save_csv(out/'metrics.csv',rows);save_csv(out/'parameters.csv',params);save_csv(out/'calibration.csv',cals)
    cr=[]
    for b in ('weighted_single','multiscale_activity','multiscale_diagonal'):
        d=[r['multiscale_full']-r[b] for r in scores];point,lo,hi=bootstrap(d,counts)
        cr.append({'baseline':b,'delta_nats_per_event':point,'block_low':lo,'block_high':hi,'test_events':int(sum(x.sum() for x in counts))})
    save_csv(out/'contrasts.csv',cr)
    (out/'metadata.json').write_text(json.dumps({'exploratory':True,'taus_seconds':SCALES,'input_hashes':{s.name:s.sha256 for s in sessions},
              'cuts_seconds':[0,18720,23400],'bin_ms':10,'note':'reuses already seen test period; no independent inference'},indent=2)+'\n')
    print(cr,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--zip',nargs='+',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();ss=[]
    for z in a.zip:ss.extend(read_zip(z));print('loaded',z,flush=True)
    run(ss,a.output)
if __name__=='__main__':main()
