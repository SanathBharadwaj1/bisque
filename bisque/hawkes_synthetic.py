"""Independent synthetic mechanisms for exact and binned Hawkes calibration."""
import argparse,json
from pathlib import Path
import numpy as np
from .hawkes import Binned,Fit,design,fit,score,continuous_data
from .empirical import save_csv
from scipy.stats import kstest

BASE=np.array([3.,2.,1.5])
ALPHA=np.array([[.32,.12,.06],[.18,.22,.08],[.09,.17,.25]])
TAU=.1
SEEDS=(31001,31002,31003)

def simulate_continuous(seed,duration,base=BASE,alpha=ALPHA,tau=TAU):
    """Poisson immigration and branching construction, not thinning or fitting code."""
    rng=np.random.default_rng(seed)
    events=[]
    for j,rate in enumerate(base):
        for t in rng.uniform(0,duration,rng.poisson(rate*duration)):events.append((t,j))
    i=0
    while i<len(events):
        t,j=events[i];i+=1
        for k,rate in enumerate(alpha[:,j]):
            for dt in rng.exponential(tau,rng.poisson(rate)):
                if t+dt<duration:events.append((t+dt,k))
        if len(events)>5_000_000:raise RuntimeError('explosive simulated process')
    a=np.array(sorted(events))
    return a[:,0],a[:,1].astype(int)

def simulate_discrete(seed,seconds,bps,base=BASE,alpha=ALPHA,tau=TAU):
    rng=np.random.default_rng(seed);d=len(base);state=np.zeros(d)
    q=np.exp(-1/(bps*tau));out=[];idx=[]
    for i in range(seconds*bps):
        y=rng.poisson(base/bps+alpha@state)
        if y.sum():idx.append(i);out.append(y)
        state=q*state+(1-q)*y
    return Binned(bps,seconds,np.array(idx),np.array(out))

def rescaled_intervals(t,marks,model,tau,lo,hi):
    """Compensator increments for total intensity, conditional on pre-lo history."""
    t=np.asarray(t);marks=np.asarray(marks)
    if np.any(np.diff(t)<=0) or not hi>lo:raise ValueError('invalid timestamps')
    start,stop=np.searchsorted(t,[lo,hi])
    state=np.bincount(marks[:start],weights=np.exp(-(lo-t[:start])/tau)/tau,minlength=len(model.base))
    mass=model.alpha.sum(axis=0);prev=lo;out=[]
    for i in range(start,stop):
        dt=t[i]-prev
        z=model.base.sum()*dt+tau*(-np.expm1(-dt/tau))*(mass@state)
        out.append(z)
        state*=np.exp(-dt/tau);state[marks[i]]+=1/tau;prev=t[i]
    return np.asarray(out)

def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    rows=[];params=[];residuals=[]
    duration=3200;lo=100;cut=2400;bps=50
    for seed in SEEDS:
        t,m=simulate_continuous(seed,duration)
        for kind in ('continuous','discrete'):
            if kind=='continuous':
                train=continuous_data(t,m,len(BASE),TAU,lo,cut)
                test=continuous_data(t,m,len(BASE),TAU,cut,duration);scale=1;disc=False
            else:
                b=simulate_discrete(seed+100,duration,bps)
                d=design(b,TAU);train=d.segment(lo,cut);test=d.segment(cut,duration)
                scale=bps;disc=True
            fitted=fit(train);prior=fit(train,'constant');truth=Fit(BASE/scale,ALPHA,())
            base_error=float(np.linalg.norm(fitted.base*scale-BASE)/np.linalg.norm(BASE))
            exc_error=float(np.linalg.norm(fitted.alpha-ALPHA)/np.linalg.norm(ALPHA))
            rows.append({'kind':kind,'seed':seed if not disc else seed+100,'train_events':int(train.n),'test_events':int(test.n),
                         'true_rho':truth.rho,'fit_rho':fitted.rho,'base_relative_l2_error':base_error,
                         'alpha_relative_frobenius_error':exc_error,'fit_minus_poisson_score_per_event':(score(test,fitted,discrete=disc)-score(test,prior,discrete=disc))/test.n,
                         'fit_minus_truth_score_per_event':(score(test,fitted,discrete=disc)-score(test,truth,discrete=disc))/test.n,
                         'solver_iterations':sum(fitted.iterations)})
            for i in range(len(BASE)):
                for j in range(len(BASE)):
                    params.append({'kind':kind,'seed':seed if not disc else seed+100,'target':i,'source':j,
                                   'true_alpha':ALPHA[i,j],'fit_alpha':fitted.alpha[i,j],
                                   'true_base_per_second':BASE[i],'fit_base_per_second':fitted.base[i]*scale})
            if not disc:
                for label,mod in [('truth',truth),('fitted',fitted),('poisson',prior)]:
                    z=rescaled_intervals(t,m,mod,TAU,cut,duration)
                    stat=kstest(z,'expon').statistic
                    residuals.append({'seed':seed,'model':label,'n':len(z),'mean':float(z.mean()),
                                      'std':float(z.std()),'ks_distance_to_exp1':float(stat)})
            print(rows[-1],flush=True)
    save_csv(output/'recovery.csv',rows);save_csv(output/'parameters.csv',params);save_csv(output/'continuous_rescaling.csv',residuals)
    (output/'metadata.json').write_text(json.dumps({'tau_seconds':TAU,'base_per_second':BASE.tolist(),'alpha':ALPHA.tolist(),
             'seeds':SEEDS,'discrete_seed_offset':100,'duration_seconds':duration,'burn_in_seconds':lo,
             'train_end_seconds':cut,'test_start_seconds':cut,'discrete_bin_ms':1000/bps,
             'note':'Known decay; synthetic calibration tests parameter recovery, not real market structure.'},indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True)
    run(p.parse_args().output)
