"""Chronological empirical Hawkes count experiment; aggregate outputs only."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.special import gammaln
from .hawkes import MARKS,TAUS,bin_events,design,fit,fit_activity,score,second_scores,CAP
from .lob import read_zip,validate_sessions
from .empirical import save_csv

MODELS=('poisson','activity','diagonal','full')

def model_fit(des,mode,lo,hi):
    if mode=='activity':return fit_activity(des,lo,hi)
    return fit(des.segment(lo,hi),'constant' if mode=='poisson' else mode)

def acf(x,lag=1):
    x=np.asarray(x,float)
    if len(x)<=lag or np.std(x)==0:return 0.
    x=x-x.mean()
    return float(x[lag:]@x[:-lag]/(x@x))

def bootstrap(deltas,counts,block=60,draws=1000,seed=300231):
    """Joint contiguous nonoverlapping blocks of aligned common-clock seconds."""
    d=np.sum(deltas,axis=0);c=np.sum(counts,axis=0)
    b=np.arange(0,len(d),block)
    ds=np.add.reduceat(d,b);cs=np.add.reduceat(c,b)
    rng=np.random.default_rng(seed);ix=rng.integers(0,len(b),(draws,len(b)))
    v=ds[ix].sum(axis=1)/np.maximum(1,cs[ix].sum(axis=1))
    return [float(d.sum()/c.sum()),float(np.quantile(v,.025)),float(np.quantile(v,.975))]

def session_fit(s,bps,output):
    # Fixed regular session; input metadata checked before interpreting results.
    seconds=23400;cut=(0,14040,18720,23400)
    if s.time[0]<34200 or s.time[-1]>=57600 or s.time[0]>34201 or s.time[-1]<57599:
        raise ValueError(f'{s.name}: requires full regular-session coverage')
    if np.any(s.kind==7):raise ValueError('halt intervals require explicit exposure treatment')
    b=bin_events(s.time,s.kind,s.side,34200,seconds,bps)
    if b.counts.sum()!=s.n:raise ValueError('unexpected excluded events')
    rows=[];select=[];params=[];cal=[];criteria={m:[] for m in MODELS}
    # Do not retain the dense history arrays. Occupied-bin designs for each
    # tau are modest; select using only the first two partitions.
    designs={}
    for tau in TAUS:
        d=design(b,tau);designs[tau]=d
        for mode in MODELS:
            if mode=='poisson' and tau!=TAUS[0]:continue
            model=model_fit(d,mode,cut[0],cut[1])
            v=d.segment(cut[1],cut[2]);vscore=score(v,model)/v.n
            criteria[mode].append((vscore,tau))
            select.append({'session':s.name,'bin_ms':1000/bps,'model':mode,'tau_seconds':tau,
                           'validation_log_score_per_event':vscore,'rho_train':model.rho,'solver_iterations':sum(model.iterations)})
        print(f'{s.name} {1000/bps:g}ms validation tau {tau:g}s',flush=True)
    scores={};counts=None
    for mode in MODELS:
        best=max(criteria[mode],key=lambda x:(x[0],-x[1]))[1]
        d=designs[best];model=model_fit(d,mode,cut[0],cut[2])
        ll,obs,expect=second_scores(d,model,cut[2],cut[3])
        chk=score(d.segment(cut[2],cut[3]),model)
        if not np.isclose(ll.sum(),chk,rtol=1e-9,atol=1e-5):raise AssertionError('second scores do not sum')
        scores[mode]=ll;counts=obs.sum(axis=1)
        resid=(obs-expect)/np.sqrt(np.maximum(expect,1e-12))
        # Diagnostic, not formal IID test. One-second expected count is
        # sum of sequential conditional means (not a single ex-ante forecast).
        rtotal=(obs.sum(axis=1)-expect.sum(axis=1))/np.sqrt(np.maximum(expect.sum(axis=1),1e-12))
        if mode in ('full','diagonal') and model.row_max>CAP+1e-7:raise AssertionError('stability constraint')
        rows.append({'session':s.name,'bin_ms':1000/bps,'model':mode,'tau_seconds':best if mode!='poisson' else None,
                    'test_events':int(counts.sum()),'test_seconds':cut[3]-cut[2],'test_log_likelihood':float(ll.sum()),
                    'test_log_score_per_event':float(ll.sum()/counts.sum()),'rho':model.rho,'max_row_mass':model.row_max,
                    'total_observed':int(obs.sum()),'total_expected':float(expect.sum()),
                    'total_resid_mean':float(rtotal.mean()),'total_resid_sd':float(rtotal.std()),
                    'total_resid_acf1':acf(rtotal),'total_resid_acf10':acf(rtotal,10),
                    'solver_iterations':sum(model.iterations)})
        for i,m in enumerate(MARKS):
            cal.append({'session':s.name,'bin_ms':1000/bps,'model':mode,'mark':m,
                        'observed':int(obs[:,i].sum()),'expected':float(expect[:,i].sum()),'residual_mean':float(resid[:,i].mean()),
                        'residual_sd':float(resid[:,i].std()),'residual_acf1':acf(resid[:,i])})
            for j,src in enumerate(MARKS):
                params.append({'session':s.name,'bin_ms':1000/bps,'model':mode,'target':m,'source':src,
                               'branching_mass':float(model.alpha[i,j]),'base_events_per_second':float(model.base[i]*bps)})
        print(f'{s.name} {1000/bps:g}ms {mode}: score={ll.sum()/counts.sum():.6f} rho={model.rho:.4f}',flush=True)
    for r in select:r['chosen']=any(x['model']==r['model'] and (x['tau_seconds']==r['tau_seconds'] or r['model']=='poisson') for x in rows)
    info={'name':s.name,'archive':s.source,'sha256':s.sha256,'events':s.n,'occupied_bins':len(b.idx),
          'total_bins':b.n_bins,'zero_bins':b.n_bins-len(b.idx),'multi_event_bins':int(np.sum(b.counts.sum(axis=1)>1)),
          'same_timestamp_events':int((np.diff(s.time)==0).sum()),'bin_ms':1000/bps,'marks':dict(zip(MARKS,map(int,b.counts.sum(axis=0))))}
    return rows,select,params,cal,info,scores,counts

def aggregate(results,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    for i,n in enumerate(('metrics','selection','parameters','calibration')):
        save_csv(output/(n+'.csv'),[r for result in results for r in result[i]])
    rows=[r for result in results for r in result[0]]
    contrasts=[]
    for b in ('poisson','activity','diagonal'):
        d=[r[5]['full']-r[5][b] for r in results];c=[r[6] for r in results]
        point,lo,hi=bootstrap(d,c)
        contrasts.append({'baseline':b,'full_minus_baseline_score_per_event':point,'block_interval_low':lo,
                          'block_interval_high':hi,'n_events':int(sum(x.sum() for x in c)),
                          'mean_symbol_delta':float(np.mean([a.sum()/z.sum() for a,z in zip(d,c)]))})
    save_csv(output/'contrasts.csv',contrasts)
    meta={'protocol':'research/PROTOCOL_V03.md','model':'predictable discrete-time marked Poisson Hawkes count model',
          'mark_order':MARKS,'decay_grid_seconds':TAUS,'cuts_seconds_after_open':[0,14040,18720,23400],
          'row_mass_cap':CAP,'bootstrap':'joint aligned 60-second blocks, 1000 draws; conditional same-day only',
          'sessions':[r[4] for r in results],'test_events':sum(int(r[6].sum()) for r in results)}
    (output/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('aggregate',contrasts,flush=True)
    return contrasts

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--zip',nargs='+',required=True);p.add_argument('--output',required=True)
    p.add_argument('--bin-ms',type=int,choices=[1,10,50],default=10)
    a=p.parse_args()
    ss=[]
    for z in a.zip:
        ss.extend(read_zip(z));print('loaded',z,flush=True)
    validate_sessions(ss)
    results=[]
    for s in ss:results.append(session_fit(s,1000//a.bin_ms,a.output))
    aggregate(results,a.output)
if __name__=='__main__':main()
