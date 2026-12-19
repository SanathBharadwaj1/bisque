"""Finite-horizon empirical control over order-ID shadow replay.

No live orders; no counterfactual-profit claim. Policy artifact is frozen
before holdout access; all market-derived grid files stay local.
"""
import argparse,json,hashlib
from pathlib import Path
from dataclasses import dataclass
import numpy as np
from .mbo import TRAIN,VALID,TEST
from .mbo_forecast import load_binned,intensity_at,unserial
from .empirical import save_csv

LIMIT=4;H=120;FEE=.05;RISK=.01;NQ=2*LIMIT+1
ACTIONS=((0,0),(1,0),(0,1),(1,1))
OUTCOMES=((0,0),(0,1),(1,0),(1,1))
STATES={'pooled':1,'book':6,'raw':18,'hawkes':18}
MODES=('abstain','symmetric','inventory_skew','pooled','book','raw','hawkes')
# Databento prices are integer nano-dollars; cent = 10^7 nanos.
CENT=1e7

@dataclass
class Day:
    date:str
    grid:np.ndarray
    features:np.ndarray
    valid:np.ndarray
    mid:np.ndarray
    next_mid:np.ndarray
    half:np.ndarray
    next_half:np.ndarray

def load_day(root,day,model):
    root=Path(root);g=np.loadtxt(root/f'{day}.grid.csv',delimiter=',',skiprows=1,dtype=np.int64,ndmin=2)
    if g.shape!=(45600,15) or not np.all(np.diff(g[:,0])==500000000):
        raise ValueError(f'invalid grid {day}: {g.shape}')
    if not np.array_equal(g[:-1,5:9],g[1:,1:5]):raise ValueError('decision grid discontinuous')
    bid,ask,bq,aq=g[:,1:5].T;nb,na,nbq,naq=g[:,5:9].T
    valid=(bid>0)&(ask>bid)&(bq>0)&(aq>0)
    nv=(nb>0)&(na>nb)&(nbq>0)&(naq>0)
    # Fail closed if marking/liquidation is unobservable. Study explicitly
    # requires every grid timestamp valid; no cherry-picked episodes.
    if not np.all(valid&nv):raise ValueError(f'invalid grid marks for {day}; no silent removal')
    half=(ask-bid)/(2*CENT);nhalf=(na-nb)/(2*CENT)
    mid=(bid+ask)/(2*CENT);nmid=(nb+na)/(2*CENT)
    b=load_binned(root,day);ix=(g[:,0]-52200*10**9)//100000000
    dense=np.zeros((b.n_bins,2));dense[b.idx]=b.counts[:,4:6]
    cs=np.c_[np.zeros(2),np.cumsum(dense,axis=0).T].T
    prev=cs[ix]-cs[np.maximum(0,ix-10)]
    raw=np.log1p(prev[:,1])-np.log1p(prev[:,0])
    m,taus=unserial(model);lam=intensity_at(b,m,taus,ix)
    hawkes=np.log(lam[:,5])-np.log(lam[:,4])
    f=np.column_stack(((bq-aq)/(bq+aq),half,raw,hawkes))
    return Day(day,g,f,valid,mid,nmid,half,nhalf)

def cutpoints(ds):
    x=np.concatenate([d.features for d in ds])
    return {'obi':np.quantile(x[:,0],[1/3,2/3]).tolist(),'half':[float(np.median(x[:,1]))],
            'raw':np.quantile(x[:,2],[1/3,2/3]).tolist(),'hawkes':np.quantile(x[:,3],[1/3,2/3]).tolist()}

def state(d,mode,cuts):
    if mode=='pooled':return np.zeros(len(d.grid),dtype=int)
    obi=np.searchsorted(cuts['obi'],d.features[:,0],side='right')
    spread=np.searchsorted(cuts['half'],d.features[:,1],side='left')
    book=obi*2+spread
    if mode=='book':return book
    j=2 if mode=='raw' else 3
    return book*3+np.searchsorted(cuts[mode],d.features[:,j],side='right')

def fills(d,lag):
    k={0:9,5:11,25:13}[lag]
    return (d.grid[:,k]==3).astype(int),(d.grid[:,k+1]==3).astype(int)

@dataclass
class Kernel:
    p:np.ndarray  # [state,next state, bf*2+af]
    dm:np.ndarray # transition probability weighted midpoint change
    spread:np.ndarray
    term:np.ndarray
    counts:np.ndarray

def fit_kernel(ds,mode,cuts,prior=25.):
    Z=STATES[mode];shape=(Z,Z,4);n=np.zeros(shape);dm=np.zeros(shape);sp=np.zeros(shape);term=np.zeros(shape)
    for d in ds:
        z=state(d,mode,cuts);zn=np.r_[z[1:],z[-1]];b,a=fills(d,5);f=b*2+a
        ix=(z,zn,f)
        np.add.at(n,ix,1);np.add.at(dm,ix,d.next_mid-d.mid);np.add.at(sp,ix,d.half);np.add.at(term,ix,d.next_half)
    tot=n.sum();cnt=n.sum(axis=(1,2))
    def shrink(v):
        pv=v.sum(axis=0)/tot
        return (v+prior*pv[None,:,:])/(cnt[:,None,None]+prior)
    p=shrink(n)
    if not np.allclose(p.sum(axis=(1,2)),1):raise AssertionError('kernel not normalized')
    return Kernel(p,shrink(dm),shrink(sp),shrink(term),cnt)

def action_valid(q,a):
    b,s=ACTIONS[a];return not ((q==LIMIT and b) or (q==-LIMIT and s))

def solve(k,fee=FEE,risk=RISK,horizon=H):
    Z=k.p.shape[0];V=np.zeros((horizon+1,NQ,Z));choices=np.zeros_like(V,dtype=np.int8)
    one=np.sum(k.p,axis=1)
    # Precompute state-specific rewards, transitions and expected terminal costs.
    trans={}
    for qi,q in enumerate(range(-LIMIT,LIMIT+1)):
        for ai,(ba,aa) in enumerate(ACTIONS):
            if not action_valid(q,ai):continue
            b=np.array([x[0]*ba for x in OUTCOMES]);a=np.array([x[1]*aa for x in OUTCOMES])
            nq=q+b-a;fill=b+a
            # Probability-weighted moments; no division by empty outcomes.
            reward=(k.dm*nq[None,None,:]+k.spread*fill[None,None,:]-k.p*(fee*fill+risk*nq*nq)[None,None,:]).sum(axis=(1,2))
            liquidation=((k.term+k.p*fee)*np.abs(nq)[None,None,:]).sum(axis=(1,2))
            trans[qi,ai]=(nq+LIMIT,reward,liquidation)
    for h in range(1,horizon+1):
        for qi in range(NQ):
            scores=np.full((len(ACTIONS),Z),-np.inf)
            for ai in range(len(ACTIONS)):
                if (qi,ai) not in trans:continue
                dst,r,liq=trans[qi,ai]
                if h==1:scores[ai]=r-liq
                else:
                    # V[h-1, destination inventory, next state]
                    cont=V[h-1][dst,:].T  # [next state, outcome]
                    scores[ai]=r+np.sum(k.p*cont[None,:,:],axis=(1,2))
            choices[h,qi]=scores.argmax(axis=0);V[h,qi]=scores.max(axis=0)
    return choices,V

def train(root,models_path,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    f=Path(models_path).read_bytes();meta=json.loads(f)
    ds=[load_day(root,x,meta['models']['full']) for x in TRAIN+VALID]
    cuts=cutpoints(ds);tables={};rows=[]
    for mode in STATES:
        kernel=fit_kernel(ds,mode,cuts);ch,v=solve(kernel)
        tables[mode]=ch
        rows.extend({'model':mode,'state':i,'pretest_observations':int(n),'optimal_value_at_flat_H':float(v[H,LIMIT,i])} for i,n in enumerate(kernel.counts))
        print('frozen policy',mode,'states',len(kernel.counts),flush=True)
    np.savez_compressed(out/'frozen_policies.npz',**tables)
    save_csv(out/'kernel_state_counts.csv',rows)
    md={'days':TRAIN+VALID,'holdout':TEST,'frozen_forecast_hash':hashlib.sha256(f).hexdigest(),
        'policy_hash':hashlib.sha256((out/'frozen_policies.npz').read_bytes()).hexdigest(),
        'cuts':cuts,'inventory_limit':LIMIT,'horizon_steps':H,'base_fee':FEE,'risk':RISK,'quote_latency_ms':5}
    (out/'policy_metadata.json').write_text(json.dumps(md,indent=2)+'\n')

def action(mode,q,h,z,table):
    if mode=='abstain':return 0
    if mode=='symmetric':return 2 if q==LIMIT else 1 if q==-LIMIT else 3
    if mode=='inventory_skew':return 2 if q>0 else 1 if q<0 else 3
    return int(table[h,q+LIMIT,z])

def evaluate_policy(d,mode,table,z,lag=5,fee=FEE):
    b,a=fills(d,lag);N=len(d.grid)
    if N%H:raise ValueError('grid is not full episodes')
    E=N//H
    cash=np.zeros(E);q=np.zeros(E,dtype=int);inc=np.zeros(E);pen=np.zeros(E)
    nfill=np.zeros(E);maxq=np.zeros(E);qu=np.zeros(E);nquote=np.zeros(E)
    b=b.reshape(E,H);a=a.reshape(E,H);z=z.reshape(E,H)
    mid=d.mid.reshape(E,H);nm=d.next_mid.reshape(E,H);half=d.half.reshape(E,H)
    acts=np.asarray(ACTIONS)
    # Independent episodes at the same horizon index are vectorized; the
    # recursion is still strictly chronological within each episode.
    for t in range(H):
        h=H-t
        if mode=='abstain':ai=np.zeros(E,dtype=int)
        elif mode=='symmetric':ai=np.where(q==LIMIT,2,np.where(q==-LIMIT,1,3))
        elif mode=='inventory_skew':ai=np.where(q>0,2,np.where(q<0,1,3))
        else:ai=table[h,q+LIMIT,z[:,t]]
        ba,aa=acts[ai].T
        if np.any((q==LIMIT)&(ba>0)) or np.any((q==-LIMIT)&(aa>0)):raise AssertionError('invalid action')
        fb=ba*b[:,t];fa=aa*a[:,t];q2=q+fb-fa
        if np.any(np.abs(q2)>LIMIT):raise AssertionError('inventory exceeded')
        nquote+=ba+aa
        before=cash+q*mid[:,t]
        cash-=fb*(mid[:,t]-half[:,t]+fee);cash+=fa*(mid[:,t]+half[:,t]-fee)
        after=cash+q2*nm[:,t]
        reward=q2*(nm[:,t]-mid[:,t])+(fb+fa)*(half[:,t]-fee)
        if not np.allclose(after-before,reward,atol=1e-7,rtol=1e-9):raise AssertionError('cash/mark identity failed')
        inc+=reward;pen+=RISK*q2*q2;nfill+=fb+fa;maxq=np.maximum(maxq,np.abs(q2));qu+=q2*q2;q=q2
    liquidation=np.abs(q)*(d.next_half.reshape(E,H)[:,-1]+fee)
    cash+=q*nm[:,-1]-liquidation;inc-=liquidation
    if not np.allclose(cash,inc,atol=1e-6):raise AssertionError('terminal cash identity failed')
    return np.column_stack((inc,inc-pen,nfill,qu/H,maxq,nquote,np.abs(q)))

def paired_blocks(deltas,seed=40404,draws=1000):
    rng=np.random.default_rng(seed);tot=np.zeros(draws);den=np.zeros(draws)
    for d in deltas:
        groups=[d[i:i+5] for i in range(0,len(d),5)]
        x=rng.integers(0,len(groups),size=(draws,len(groups)))
        sums=np.array([g.sum() for g in groups]);ns=np.array([len(g) for g in groups])
        tot+=sums[x].sum(axis=1);den+=ns[x].sum(axis=1)
    return float(np.concatenate(deltas).mean()),float(np.quantile(tot/den,.025)),float(np.quantile(tot/den,.975))

def evaluate(root,models_path,policy_dir,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);policy_dir=Path(policy_dir)
    meta=json.loads(Path(models_path).read_text());pmeta=json.loads((policy_dir/'policy_metadata.json').read_text())
    if pmeta['frozen_forecast_hash']!=hashlib.sha256(Path(models_path).read_bytes()).hexdigest():raise ValueError('forecast artifact changed')
    if pmeta['policy_hash']!=hashlib.sha256((policy_dir/'frozen_policies.npz').read_bytes()).hexdigest():raise ValueError('policy artifact changed')
    if tuple(pmeta['days'])!=TRAIN+VALID or tuple(pmeta['holdout'])!=TEST:raise ValueError('unexpected policy partitions')
    tables=dict(np.load(policy_dir/'frozen_policies.npz'));rows=[];contrasts=[];diffs={};scenarios=((5,FEE),(0,FEE),(25,FEE),(5,0.),(5,.30))
    for day in TEST:
        d=load_day(root,day,meta['models']['full']);states={m:state(d,m,pmeta['cuts']) for m in STATES};zero=np.zeros(len(d.grid),int)
        for lag,fee in scenarios:
            res={}
            for mode in MODES:
                ep=evaluate_policy(d,mode,tables.get(mode),states.get(mode,zero),lag,fee);res[mode]=ep
                rows.append({'date':day,'latency_ms':lag,'fee_ticks':fee,'policy':mode,'episodes':len(ep),
                             'mean_pnl_ticks':float(ep[:,0].mean()),'mean_utility_ticks':float(ep[:,1].mean()),
                             'total_pnl_ticks':float(ep[:,0].sum()),'shadow_fills':int(ep[:,2].sum()),
                             'mean_inventory_sq':float(ep[:,3].mean()),'max_abs_inventory':int(ep[:,4].max()),
                             'quote_attempts':int(ep[:,5].sum()),'terminal_shares':int(ep[:,6].sum())})
            for base in MODES:
                if base=='hawkes':continue
                diffs.setdefault((lag,fee,base),[]).append(res['hawkes'][:,1]-res[base][:,1])
            print('control',day,lag,fee,'hawkes utility',res['hawkes'][:,1].mean(),'raw',res['raw'][:,1].mean(),flush=True)
    for (lag,fee,base),dd in diffs.items():
        point,lo,hi=paired_blocks(dd)
        contrasts.append({'latency_ms':lag,'fee_ticks':fee,'baseline':base,'hawkes_minus_baseline_utility_per_episode':point,
                          'block_low':lo,'block_high':hi,'positive_days':sum(d.mean()>0 for d in dd),'episodes':sum(len(d) for d in dd)})
    save_csv(out/'control_test.csv',rows);save_csv(out/'control_contrasts.csv',contrasts)

def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['train','evaluate'])
    p.add_argument('--data',required=True);p.add_argument('--models',required=True);p.add_argument('--output',required=True);p.add_argument('--policies')
    a=p.parse_args()
    if a.phase=='train':train(a.data,a.models,a.output)
    else:
        if not a.policies:p.error('frozen policies required')
        evaluate(a.data,a.models,a.policies,a.output)
if __name__=='__main__':main()
