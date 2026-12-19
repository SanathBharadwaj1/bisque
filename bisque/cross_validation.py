"""Chronological validation of frozen v0.5 means; prospective Gamma-Poisson
calibration/check within the validation week. No April/June access."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
from scipy.special import gammaln
from .cross_hawkes import Model, history, segments, load_day, MODES, BURN, SYMBOLS, TAUS
from .mbo_cross_ingest import VALIDATION
from .cross_distribution import (DISTRIBUTIONS,fit_shapes,joint_ll,poisson_ll,
    marginal_diagnostics,conditional_second_moments,observed_second_moments)
from .empirical import save_csv

def frozen_models(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('frozen v0.5 hash mismatch')
    m=json.loads(raw)
    if m['status']!='development_only' or tuple(m['taus_seconds'])!=TAUS:raise ValueError('wrong training artifact')
    return {k:Model(k,np.array(v['rates']),np.array(v['base']),np.array(v['kernels']),v['iterations']) for k,v in m['models'].items()}

def delayed_predict(model,y,lag_seconds):
    """Only external source histories delayed; within-instrument live history unchanged."""
    h=history(y);n=len(y);lag=int(lag_seconds*2)
    if lag<0:raise ValueError('negative delay')
    hd=np.zeros_like(h)
    if lag==0:hd=h
    elif lag<n:hd[lag:]=h[:-lag]
    pred=model.base[segments(n)].copy()
    for i in range(y.shape[1]):
        own=[2*(i//2),2*(i//2)+1]
        ext=[j for j in range(y.shape[1]) if j not in own]
        pred[:,i]+=np.einsum('nkj,kj->n',h[:,:,own],model.kernels[:,i,own],optimize=True)
        pred[:,i]+=np.einsum('nkj,kj->n',hd[:,:,ext],model.kernels[:,i,ext],optimize=True)
    return pred

def block_ratio(deltas,counts,minutes,draws=4000,seed=20261218):
    """Joint synchronized time-block bootstrap, conditional on fixed dates.
    Input score differences already summed across marks/instruments.
    Returns event-weighted point estimate and descriptive conditional interval.
    """
    if len(deltas)!=len(counts) or not len(counts):raise ValueError('missing paired days')
    k=int(minutes*60*2)
    if k<=0:raise ValueError('block too small')
    rng=np.random.default_rng(seed);num=np.zeros(draws);den=np.zeros(draws)
    total_num=total_den=0.
    for d,c in zip(deltas,counts):
        if d.ndim!=1 or c.shape!=d.shape:raise ValueError('invalid paired series')
        idx=np.arange(0,len(d),k);a=np.add.reduceat(d,idx);b=np.add.reduceat(c,idx)
        ix=rng.integers(0,len(a),size=(draws,len(a)))
        num+=a[ix].sum(axis=1);den+=b[ix].sum(axis=1)
        total_num+=a.sum();total_den+=b.sum()
    q=np.divide(num,den,out=np.full_like(num,np.nan),where=den>0)
    return float(total_num/total_den),float(np.nanquantile(q,.025)),float(np.nanquantile(q,.975))

def score_row(day,model,symbol,ll,y,mu):
    n=int(y.sum());s=float(ll.sum())
    obs=y.sum(axis=1);pred=mu.sum(axis=1)
    return {'date':day,'model':model,'symbol':symbol,'scored_executions':n,'log_likelihood':s,'log_score_per_execution':s/n,
            'count_ratio':float(mu.sum()/n),'pearson_sd':float(((obs-pred)/np.sqrt(pred)).std())}

def run(root,out,modelpath,lockpath):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    lock=json.loads(Path(lockpath).read_text())
    models=frozen_models(modelpath,lock['frozen_v05_mean_sha256'])
    sessions=[load_day(root,d) for d in VALIDATION]
    ys=[s.counts[BURN:] for s in sessions]
    counts=[y.sum(axis=1) for y in ys]
    preds={m:[model.predict(s.counts)[BURN:] for s in sessions] for m,model in models.items()}
    rows=[];scores={}
    for m,mu in preds.items():
        scores[m]=[]
        for d,y,p in zip(VALIDATION,ys,mu):
            ll=y*np.log(p)-p-gammaln(y+1);scores[m].append(ll.sum(axis=1))
            for j,symbol in enumerate(SYMBOLS):
                sl=slice(2*j,2*j+2)
                rows.append(score_row(d,m,symbol,ll[:,sl],y[:,sl],p[:,sl]))
            rows.append(score_row(d,m,'ALL',ll,y,p))
    save_csv(out/'frozen_mean_scores.csv',rows)
    cr=[]
    for b in ('seasonal','own','pooled_external'):
        diffs=[a-c for a,c in zip(scores['cross'],scores[b])]
        day=np.array([d.sum()/n.sum() for d,n in zip(diffs,counts)])
        for mins in (1,5,15):
            p,lo,hi=block_ratio(diffs,counts,mins)
            cr.append(dict(baseline=b,block_minutes=mins,delta_nats_per_execution=p,conditional_low=lo,conditional_high=hi,
                           equal_date_mean=float(day.mean()),positive_dates=int((day>0).sum()),dates=len(day),scored_executions=int(sum(x.sum() for x in counts))))
    save_csv(out/'frozen_mean_contrasts.csv',cr)
    ablation=[]
    for delay in (5,30,120):
        d=[scores['cross'][i]-poisson_ll(ys[i],delayed_predict(models['cross'],s.counts,delay)[BURN:]) for i,s in enumerate(sessions)]
        p,lo,hi=block_ratio(d,counts,5)
        ablation.append({'external_delay_seconds':delay,'live_minus_delayed_nats_per_execution':p,'conditional_low':lo,'conditional_high':hi,
                         'positive_dates':sum(x.sum()>0 for x in d)})
    save_csv(out/'timing_ablation.csv',ablation)
    print('frozen primary', [r for r in cr if r['block_minutes']==5],flush=True)
    print('timing ablation',ablation,flush=True)
    # Prospective dispersion calibration on ONLY March 10–11.
    cal_y=np.concatenate(ys[:2]);fits={}
    for m in MODES:
        mu=np.concatenate(preds[m][:2]);fits[m]={}
        for mode in DISTRIBUTIONS:
            fits[m][mode]=fit_shapes(cal_y,mu,mode)
            print('calibrated',m,mode,fits[m][mode],flush=True)
    (out/'gamma_calibration.json').write_text(json.dumps({'calibration_dates':VALIDATION[:2],'check_dates':VALIDATION[2:],'frozen_mean_sha256':lock['frozen_v05_mean_sha256'],'shapes':fits},indent=2)+'\n')
    # Preserve calibration before assessing subsequent 3 dates.
    distrows=[];calrows=[];distscores={};moments=[]
    for m in MODES:
        for mode in DISTRIBUTIONS:
            distscores[m,mode]=[]
            for i in range(2,len(ys)):
                y=ys[i];p=preds[m][i]
                shape=fits[m][mode]
                ll=joint_ll(y,p,mode,shape);distscores[m,mode].append(ll)
                n=int(y.sum());day=VALIDATION[i]
                obs=observed_second_moments(y,p);expected=conditional_second_moments(p,mode,shape)
                mismatch=float(np.linalg.norm(obs-expected)/max(np.linalg.norm(obs),1e-12))
                distrows.append({'date':day,'mean_model':m,'distribution':mode,'scored_executions':n,
                                 'joint_log_likelihood':float(ll.sum()),'log_score_per_execution':float(ll.sum()/n),
                                 'second_moment_relative_fro_error':mismatch})
                # Full marginal calibration only for cross mean (four distributions).
                if m=='cross':
                    u=np.random.default_rng(int(day)).random(y.shape)
                    md=marginal_diagnostics(y,p,mode,shape,u)
                    hist=md.pop('pit_hist')
                    calrows.append({'date':day,'mean_model':m,'distribution':mode,**md,**{f'pit_bin_{j}':v for j,v in enumerate(hist)}})
                    moments.append({'date':day,'mean_model':m,'distribution':mode,'observed':obs.tolist(),'predicted':expected.tolist()})
            print('scored',m,mode,flush=True)
    save_csv(out/'distribution_scores.csv',distrows)
    save_csv(out/'marginal_calibration.csv',calrows)
    (out/'conditional_moments.json').write_text(json.dumps(moments,indent=2)+'\n')
    dcr=[]
    compares=[(('cross',m),('cross','poisson')) for m in DISTRIBUTIONS[1:]]
    compares += [(('cross',m),('pooled_external',m)) for m in DISTRIBUTIONS]
    compares += [(('cross','instrument_gamma'),('cross','independent_nb')),(('cross','market_gamma'),('cross','instrument_gamma'))]
    for m,b in compares:
        ds=[a-z for a,z in zip(distscores[m],distscores[b])]
        p,lo,hi=block_ratio(ds,counts[2:],5)
        dcr.append({'mean_model':m[0],'distribution':m[1],'baseline_mean':b[0],'baseline_distribution':b[1],
                    'delta_nats_per_execution':p,'conditional_low':lo,'conditional_high':hi,'positive_dates':sum(x.sum()>0 for x in ds),'dates':3,
                    'scored_executions':int(sum(x.sum() for x in counts[2:]))})
    save_csv(out/'distribution_contrasts.csv',dcr)
    (out/'source_provenance.json').write_text(json.dumps({s.day:s.provenance for s in sessions},indent=2)+'\n')
    print('distribution contrasts',dcr,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--output',required=True)
    p.add_argument('--models',required=True);p.add_argument('--lock',required=True)
    a=p.parse_args();run(a.data,a.output,a.models,a.lock)
