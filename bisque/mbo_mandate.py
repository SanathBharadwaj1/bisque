"""Post-primary, fixed quote-count diagnostic. Does not change frozen primary."""
import argparse,csv,json
from pathlib import Path
import numpy as np
from .mbo_control import (H,LIMIT,NQ,FEE,RISK,ACTIONS,OUTCOMES,STATES,load_day,cutpoints,state,
                          fit_kernel,evaluate_policy,action_valid,paired_blocks,fills)
from .mbo import TRAIN,VALID,TEST
from .empirical import save_csv

def solve_forced(k):
    Z=k.p.shape[0];V=np.zeros((H+1,NQ,Z));C=np.zeros_like(V,dtype=np.int8)
    trans={}
    for qi,q in enumerate(range(-LIMIT,LIMIT+1)):
        for ai in (1,2):
            if not action_valid(q,ai):continue
            ba,aa=ACTIONS[ai];b=np.array([x[0]*ba for x in OUTCOMES]);a=np.array([x[1]*aa for x in OUTCOMES])
            nq=q+b-a;fill=b+a
            reward=(k.dm*nq[None,None,:]+k.spread*fill[None,None,:]-k.p*(FEE*fill+RISK*nq*nq)[None,None,:]).sum(axis=(1,2))
            liq=((k.term+k.p*FEE)*np.abs(nq)[None,None,:]).sum(axis=(1,2))
            trans[qi,ai]=(nq+LIMIT,reward,liq)
    for h in range(1,H+1):
        for qi in range(NQ):
            sc=np.full((4,Z),-np.inf)
            for ai in (1,2):
                if (qi,ai) not in trans:continue
                dst,r,l=trans[qi,ai]
                sc[ai]=r-l if h==1 else r+np.sum(k.p*V[h-1][dst,:].T[None,:,:],axis=(1,2))
            C[h,qi]=sc.argmax(axis=0);V[h,qi]=sc.max(axis=0)
    return C

def run(root,model_path,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);m=json.loads(Path(model_path).read_text())['models']['full']
    tr=[load_day(root,d,m) for d in TRAIN+VALID];cuts=cutpoints(tr);cuts['raw']=[-1e-12,1e-12]
    tables={name:solve_forced(fit_kernel(tr,name,cuts)) for name in STATES}
    skew=np.zeros((H+1,NQ,1),dtype=np.int8)
    for h in range(1,H+1):
        for qi in range(NQ):
            q=qi-LIMIT;skew[h,qi,0]=2 if q>0 else 1 if q<0 else 1+(h%2)
    tables['forced_skew']=skew;rows=[];contrasts=[];diff={};marks=[]
    for date in TEST:
        day=load_day(root,date,m);ep={}
        for mode,table in tables.items():
            z=np.zeros(len(day.grid),dtype=int) if mode=='forced_skew' else state(day,mode,cuts)
            r=evaluate_policy(day,mode,table,z,5,FEE);ep[mode]=r
            if not np.all(r[:,5]==H):raise AssertionError('unequal quote count')
            rows.append({'date':date,'policy':mode,'episodes':len(r),'quotes':int(r[:,5].sum()),'shadow_fills':int(r[:,2].sum()),
                         'pnl_ticks':float(r[:,0].sum()),'mean_utility_ticks':float(r[:,1].mean()),'mean_inventory_sq':float(r[:,3].mean())})
        for mode in tables:
            if mode!='hawkes':diff.setdefault(mode,[]).append(ep['hawkes'][:,1]-ep[mode][:,1])
        for side,mask in zip((1,-1),fills(day,5)):
            keep=mask.astype(bool);signed_mid=side*(day.next_mid-day.mid)[keep];sp=day.half[keep]
            marks.append({'date':date,'side':'bid' if side==1 else 'ask','fills':int(keep.sum()),
                          'spread_capture_ticks':float(sp.mean()),'signed_mid_move_ticks':float(signed_mid.mean()),
                          'net_next_markout_ticks':float((sp+signed_mid-FEE).mean())})
        print(date,[(mode,float(r[:,1].mean())) for mode,r in ep.items()],flush=True)
    for mode,d in diff.items():
        p,l,h=paired_blocks(d)
        contrasts.append({'baseline':mode,'delta_utility_per_episode':p,'block_low':l,'block_high':h,'positive_days':sum(x.mean()>0 for x in d)})
    save_csv(out/'mandate_metrics.csv',rows);save_csv(out/'mandate_contrasts.csv',contrasts);save_csv(out/'conditional_markout.csv',marks)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--models',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();run(a.data,a.models,a.output)
