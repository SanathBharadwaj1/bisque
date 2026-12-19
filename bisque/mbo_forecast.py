"""Frozen multi-day count-model fit and evaluation: AAPL modern MBO."""
import argparse,csv,json,hashlib
from pathlib import Path
import numpy as np
from scipy.special import gammaln
from scipy.signal import lfilter
from .hawkes import Binned,Data,MARKS
from .hawkes_multiscale import MultiFit,multi_design,fit_multi,seconds
from .hawkes_study import acf
from .mbo import TRAIN,VALID,TEST
from .empirical import save_csv

TAUS=(.02,.2,2.,30.)
GRID=(.1,.5,2.,30.)
LO=60;HI=23400;BPS=10

def load_binned(root,day,bps=BPS):
    if 100%bps:raise ValueError('bps must divide 100')
    a=np.loadtxt(Path(root)/f'{day}.counts.csv',delimiter=',',skiprows=1,dtype=np.int64,ndmin=2)
    bins=a[:,0]//(100//bps)
    idx,inv=np.unique(bins,return_inverse=True);ct=np.zeros((len(idx),7),dtype=np.int64)
    np.add.at(ct,inv,a[:,1:])
    diag=json.loads((Path(root)/f'{day}.diag.json').read_text())
    if ct.sum()!=diag['regular_events']:raise ValueError('count conservation failed')
    return Binned(bps,23400,idx,ct)

def merge(designs):
    seg=[d.segment(LO,HI) for d in designs]
    return Data(np.concatenate([x.y for x in seg]),np.concatenate([x.h for x in seg]),
                sum(x.exposure for x in seg),sum((x.hsum for x in seg)))

def fit_constant(data):
    mu=np.maximum(data.y.sum(axis=0)/data.exposure,1e-12);d=len(mu)
    return MultiFit(mu,np.zeros((1,d,d)),0.,())

def fit_activity(designs):
    data=merge([d.total() for d in designs])
    m=fit_multi(data,len(designs[0].taus));p=sum((d.ys[LO:HI].sum(axis=0) for d in designs));p=(p+.5)/(p.sum()+.5*len(p))
    return MultiFit(m.base[0]*p,m.matrices[:,0,0,None,None]*np.broadcast_to(p[:,None],(len(p),len(p)))[None,:,:],m.weighted_max,m.iterations)

def serial(m,taus):
    return {'taus':list(taus),'base':m.base.tolist(),'matrices':m.matrices.tolist(),
            'weighted_max':m.weighted_max,'iterations':list(m.iterations),'rho':m.rho}

def unserial(obj):
    return MultiFit(np.array(obj['base']),np.array(obj['matrices']),obj['weighted_max'],tuple(obj['iterations'])),tuple(obj['taus'])

def score_summary(day,des,m,mode):
    ll,obs,exp=seconds(des,m,LO,HI);n=int(obs.sum());res=(obs.sum(axis=1)-exp.sum(axis=1))/np.sqrt(np.maximum(exp.sum(axis=1),1e-12))
    return {'date':day,'model':mode,'events':n,'log_score_per_event':float(ll.sum()/n),'log_likelihood':float(ll.sum()),
            'predicted_events':float(exp.sum()),'count_ratio':float(exp.sum()/n),
            'residual_mean':float(res.mean()),'residual_sd':float(res.std()),'residual_acf1':acf(res),'rho':m.rho,
            'constraint_mass':m.weighted_max}

def train(root,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    days=TRAIN+VALID;b=[load_binned(root,d) for d in days]
    sel=[]
    for tau in GRID:
        ds=[multi_design(x,(tau,)) for x in b];m=fit_multi(merge(ds[:len(TRAIN)]),1)
        rs=[score_summary(day,d,m,'single') for day,d in zip(VALID,ds[len(TRAIN):])]
        score=sum(r['log_likelihood'] for r in rs)/sum(r['events'] for r in rs)
        sel.append({'tau_seconds':tau,'score_per_event':score})
        print('validation single tau',tau,score,flush=True)
    tau=max(sel,key=lambda x:x['score_per_event'])['tau_seconds']
    for r in sel:r['selected']=r['tau_seconds']==tau
    save_csv(out/'decay_selection.csv',sel)
    ds=[multi_design(x,(tau,)) for x in b]
    constant=fit_constant(merge(ds));single=fit_multi(merge(ds),1)
    models={'poisson':serial(constant,(tau,)),'single':serial(single,(tau,))}
    del ds
    multi=[multi_design(x,TAUS) for x in b];tr=merge(multi)
    print('fit multiscale activity',flush=True);activity=fit_activity(multi)
    print('fit multiscale diagonal',flush=True);diag=fit_multi(tr,len(TAUS),'diagonal')
    print('fit multiscale full',flush=True);full=fit_multi(tr,len(TAUS))
    models.update({'activity':serial(activity,TAUS),'diagonal':serial(diag,TAUS),'full':serial(full,TAUS)})
    obs={d:json.loads((Path(root)/f'{d}.diag.json').read_text())['member_sha256'] for d in days}
    modelmeta={'train_days':TRAIN,'validation_days':VALID,'holdout_days':TEST,'training_member_sha256':obs,'bin_ms':100,
               'burn_in_seconds':LO,'models':models}
    (out/'frozen_models.json').write_text(json.dumps(modelmeta,indent=2)+'\n')
    print('frozen',[(k,v['rho']) for k,v in models.items()],flush=True)

def evaluate(root,models_path,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    raw=Path(models_path).read_bytes();meta=json.loads(raw)
    if tuple(meta['holdout_days'])!=TEST or set(meta['training_member_sha256'])!=set(TRAIN+VALID):raise ValueError('unexpected partitions')
    rows=[];mhash=hashlib.sha256(raw).hexdigest()
    for day in TEST:
        b=load_binned(root,day);cache={}
        for mode,obj in meta['models'].items():
            m,taus=unserial(obj)
            if taus not in cache:cache[taus]=multi_design(b,taus)
            r=score_summary(day,cache[taus],m,mode);rows.append(r);print(r,flush=True)
    save_csv(out/'forecast_test.csv',rows)
    contrasts=[]
    for mode in meta['models']:
        if mode=='full':continue
        rr=[]
        for day in TEST:
            f=next(x for x in rows if x['date']==day and x['model']=='full');b=next(x for x in rows if x['date']==day and x['model']==mode)
            rr.append((f['log_score_per_event']-b['log_score_per_event'],f['events']))
        contrasts.append({'baseline':mode,'weighted_delta':sum(x*n for x,n in rr)/sum(n for x,n in rr),
                          'mean_day_delta':float(np.mean([x for x,n in rr])),'min_day_delta':min(x for x,n in rr),
                          'max_day_delta':max(x for x,n in rr),'positive_days':sum(x>0 for x,n in rr),'days':len(rr)})
    save_csv(out/'forecast_contrasts.csv',contrasts)
    (out/'forecast_provenance.json').write_text(json.dumps({'frozen_model_sha256':mhash,'holdout_member_hashes':{
        d:json.loads((Path(root)/f'{d}.diag.json').read_text())['member_sha256'] for d in TEST}},indent=2)+'\n')
    print(contrasts,flush=True)

def intensity_at(b,m,taus,ix):
    # sample strictly predictable bin mean, even at empty bins
    hs=[]
    for tau in taus:
        q=np.exp(-1/(b.bins_per_second*tau));w=1-q;x=np.zeros((len(ix),b.d))
        for j in range(b.d):
            v=np.zeros(b.n_bins);v[b.idx]=b.counts[:,j]
            x[:,j]=lfilter([0.,w],[1.,-q],v)[ix]
        hs.append(x)
    return m.base+np.concatenate(hs,axis=1)@m.coef.T

def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['train','evaluate']);p.add_argument('--data',required=True)
    p.add_argument('--output',required=True);p.add_argument('--models')
    a=p.parse_args()
    if a.phase=='train':train(a.data,a.output)
    else:
        if not a.models:p.error('frozen models required')
        evaluate(a.data,a.models,a.output)
if __name__=='__main__':main()
