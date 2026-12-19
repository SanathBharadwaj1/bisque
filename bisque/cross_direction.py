"""Exploratory next-midpoint direction diagnostic; no trading claims."""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from .cross_hawkes import load_day
from .cross_validation import frozen_models,block_ratio
from .mbo_cross_ingest import SYMBOLS,VALIDATION
from .empirical import save_csv

MODES=('book','own','pooled_external','cross')
RIDGE=.001

def past_sum(z,ix,lag):
    cs=np.r_[np.zeros((1,z.shape[1])),np.cumsum(z,axis=0)]
    return cs[ix]-cs[ix-lag]

def flow_features(x):
    return np.c_[np.log1p(x[:,1])-np.log1p(x[:,0]),np.log1p(x.sum(axis=1))]

def build(root,s,models,j):
    g=np.loadtxt(Path(root)/f'{SYMBOLS[j]}_{s.day}.grid.csv',skiprows=1,delimiter=',',dtype=np.int64)
    bid,ask,bq,aq=g[:,1:5].T;nb,na,nbq,naq=g[:,5:9].T
    if not np.all((bid>0)&(ask>bid)&(bq>0)&(aq>0)&(nb>0)&(na>nb)&(nbq>0)&(naq>0)):
        raise ValueError('invalid endpoint book')
    mid=(bid+ask)/2;next_mid=(nb+na)/2
    gap=(ask-bid)/1e7;obi=(bq-aq)/(bq+aq)
    x=np.arange(10,len(g));ix=x+600
    b=np.column_stack([obi[x],np.log1p(gap[x]),np.log1p((bq+aq)[x]),(obi*gap/2)[x]]+
            [np.log(mid[x]/mid[x-l])*1e4 for l in (1,2,10)])
    c=s.counts[:,2*j:2*j+2]
    own=[b,flow_features(past_sum(c,ix,2)),flow_features(past_sum(c,ix,10))]
    def intens(m):
        a=models[m].predict(s.counts)[ix,2*j:2*j+2]
        return np.c_[np.log(a[:,1])-np.log(a[:,0]),np.log(a.sum(axis=1))]
    own=np.column_stack(own+[intens('own')])
    yy=np.sign(next_mid[x]-mid[x]).astype(int)+1
    return {'book':b,'own':own,'pooled_external':np.c_[own,intens('pooled_external')],
            'cross':np.c_[own,intens('cross')]},yy

def softmax_fit(x,y):
    mu=x.mean(axis=0);sd=x.std(axis=0);sd=np.where(sd>1e-12,sd,1)
    z=np.c_[np.ones(len(x)),(x-mu)/sd];n=len(y);d=z.shape[1]
    def f(p):
        w=p.reshape(d,2);logit=np.c_[z@w,np.zeros(n)]
        norm=logsumexp(logit,axis=1);ll=logit[np.arange(n),y]-norm
        prob=np.exp(logit-norm[:,None]);prob[np.arange(n),y]-=1
        grad=z.T@prob[:,:2]/n;grad[1:]+=RIDGE*w[1:]
        return float(-ll.mean()+RIDGE*np.sum(w[1:]**2)/2),grad.ravel()
    res=minimize(f,np.zeros(d*2),method='L-BFGS-B',jac=True,options={'maxiter':200,'ftol':1e-10,'gtol':1e-6})
    if not res.success:raise RuntimeError('softmax failed '+res.message)
    return dict(mu=mu,sd=sd,w=res.x.reshape(d,2))

def predict(x,m):
    z=np.c_[np.ones(len(x)),(x-m['mu'])/m['sd']]
    logits=np.c_[z@m['w'],np.zeros(len(x))]
    return np.exp(logits-logsumexp(logits,axis=1)[:,None])

def run(root,out,modelpath,lockpath):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    lock=json.loads(Path(lockpath).read_text());models=frozen_models(modelpath,lock['frozen_v05_mean_sha256'])
    ss=[load_day(root,d) for d in VALIDATION];rows=[];all_scores={m:[] for m in MODES};coeff={}
    # Fit each symbol exclusively on the first two dates.
    for j,symbol in enumerate(SYMBOLS):
        a=[build(root,s,models,j) for s in ss]
        z=np.concatenate([b for _,b in a[:2]]);coeff[symbol]={}
        for mode in MODES:
            m=softmax_fit(np.concatenate([x[mode] for x,_ in a[:2]]),z)
            coeff[symbol][mode]={k:v.tolist() for k,v in m.items()}
            perday=[]
            for i in range(2,len(a)):
                x,y=a[i];p=predict(x[mode],m);ll=-np.log(np.maximum(1e-300,p[np.arange(len(y)),y]))
                perday.append(ll)
                rows.append({'date':VALIDATION[i],'symbol':symbol,'model':mode,'decisions':len(y),
                    'log_loss':float(ll.mean()),'accuracy':float((p.argmax(axis=1)==y).mean()),
                    'brier':float(((p-np.eye(3)[y])**2).sum(axis=1).mean()),
                    'down_fraction':float((y==0).mean()),'flat_fraction':float((y==1).mean()),'up_fraction':float((y==2).mean())})
            all_scores[mode].append(perday)
        print('price classifier',symbol,flush=True)
    (out/'direction_models.json').write_text(json.dumps({'training_dates':VALIDATION[:2],'check_dates':VALIDATION[2:],'models':coeff,'ridge':RIDGE},indent=2)+'\n')
    save_csv(out/'direction_scores.csv',rows)
    r=[]
    for base in MODES[:-1]:
        ds=[sum(all_scores[base][j][i]-all_scores['cross'][j][i] for j in range(4)) for i in range(3)]
        ct=[np.full(x.shape,4) for x in ds]
        p,lo,hi=block_ratio(ds,ct,5)
        r.append({'baseline':base,'cross_log_loss_reduction':p,'conditional_low':lo,'conditional_high':hi,
                  'positive_dates':sum(x.sum()>0 for x in ds),'scored_decisions':int(sum(x.sum() for x in ct))})
    save_csv(out/'direction_contrasts.csv',r);print(r,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--output',required=True)
    p.add_argument('--models',required=True);p.add_argument('--lock',required=True);a=p.parse_args()
    run(a.data,a.output,a.models,a.lock)
