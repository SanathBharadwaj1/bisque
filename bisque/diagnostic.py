"""Post-primary exploratory: tougher baselines and one unseen-symbol transfer.

Not independent confirmation of the already-observed primary result.
"""
import argparse,json
from pathlib import Path
import numpy as np
from .lob import read_zip, validate_sessions
from .features import split,NAMES
from .softmax import choose,metrics,losses
from .empirical import combine,save_csv,block_ci

def evaluate(p,y):
    m=metrics(p,y); labels=p.argmax(axis=1)
    recalls=[np.mean(labels[y==k]==k) if np.any(y==k) else float('nan') for k in range(3)]
    # Among actual moves only, compare the up and down probabilities. Not a
    # tradable signal: the condition that a move occurs is not known at t.
    moving=y!=1
    m.update(balanced_accuracy=float(np.nanmean(recalls)),down_n=int((y==0).sum()),flat_n=int((y==1).sum()),up_n=int((y==2).sum()),
             move_direction_accuracy=float(np.mean(np.where(p[moving,2]>p[moving,0],2,0)==y[moving])) if moving.any() else float('nan'))
    return m

def fit_prior(train,val,test):
    y=np.r_[train.y,val.y]
    return np.broadcast_to((np.bincount(y,minlength=3)+.5)/(len(y)+1.5),(len(test.y),3))

def fit_models(train,val,test,features):
    out={'prior':fit_prior(train,val,test)}
    for name,cols in features.items():
        m,_=choose(train,val,cols)
        out[name]=m.predict(test.x[:,cols])
    return out

def run(sessions,output,held='INTC'):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    validate_sessions(sessions)
    parts=[split(s) for s in sessions]
    tr,va,te=[combine([p[k] for p in parts]) for k in range(3)]
    sets={'imbalance':[0,1],'state_only':[0,1,2,3,4], 'full':list(range(len(NAMES)))}
    pooled=fit_models(tr,va,te,sets)
    rows=[{'session':'ALL','model':'pooled_'+name,**evaluate(p,te.y)} for name,p in pooled.items()]
    start=0;local_p=[];local_y=[];deltas=[];local_prior=[];local_imb=[]
    for s,(t,v,e) in zip(sessions,parts):
        stop=start+len(e.y)
        for name,p in pooled.items():rows.append({'session':s.name,'model':'pooled_'+name,**evaluate(p[start:stop],e.y)})
        local=fit_models(t,v,e,{'imbalance':[0,1],'full':list(range(len(NAMES)))})
        for name,p in local.items():rows.append({'session':s.name,'model':'local_'+name,**evaluate(p,e.y)})
        local_p.append(local['full']);local_y.append(e.y);local_prior.append(local['prior']);local_imb.append(local['imbalance'])
        deltas.append(losses(pooled['full'][start:stop],e.y)-losses(local['imbalance'],e.y))
        start=stop
        print('local',s.name,flush=True)
    for name,ps in [('local_full',local_p),('local_prior',local_prior),('local_imbalance',local_imb)]:
        rows.append({'session':'ALL','model':name,**evaluate(np.concatenate(ps),np.concatenate(local_y))})
    # Clock-time splits, not asset-specific event splits, so no training
    # samples from later times than held-out test samples.
    clock=(48240,52920)
    walls=[split(s,cuts=(0,*map(int,np.searchsorted(s.time,clock)),s.n)) for s in sessions]
    is_held=[s.name.split('_')[0]==held for s in sessions]
    if sum(is_held)!=1:raise ValueError('exactly one held-out asset required')
    train=combine([p[0] for p,h in zip(walls,is_held) if not h]);val=combine([p[1] for p,h in zip(walls,is_held) if not h]);test=next(p[2] for p,h in zip(walls,is_held) if h)
    transfer=fit_models(train,val,test,sets)
    transfer_rows=[{'model':name,**evaluate(p,test.y)} for name,p in transfer.items()]
    save_csv(output/'baseline_diagnostics.csv',rows);save_csv(output/'unseen_symbol.csv',transfer_rows)
    meta={'exploratory':True,'held_out_symbol':held,'training_symbols':[s.name.split('_')[0] for s,h in zip(sessions,is_held) if not h],
          'cut_seconds_since_midnight':clock,'train_n':len(train.y),'validation_n':len(val.y),'test_n':len(test.y),
          'pooled_full_minus_local_imbalance_block_interval':block_ci(deltas)}
    (output/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
    for r in rows:
        if r['session']=='ALL':print(r,flush=True)
    for r in transfer_rows:print('transfer',r,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--zip',nargs='+',required=True);p.add_argument('--output',required=True);p.add_argument('--held',default='INTC')
    a=p.parse_args();ss=[]
    for z in a.zip:ss.extend(read_zip(z));print('loaded',z,flush=True)
    run(ss,a.output,a.held)
