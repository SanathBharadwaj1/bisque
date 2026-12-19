"""State-conditioned competing event intensities with exposure-time accounting."""
import numpy as np
KINDS=("add_bid","add_ask","cancel_bid","cancel_ask","execute_bid","execute_ask","other")

def records(s):
    i=np.arange(1,s.n)
    valid=s.valid[i]&s.valid[i-1]
    q=s.bq[i-1]+s.aq[i-1]
    obi=(s.bq[i-1]-s.aq[i-1])/np.maximum(1,q)
    state=np.where(obi<-.25,0,np.where(obi>.25,2,1))
    typ=s.kind[i];side=s.side[i]
    code=np.where(typ==1,0,np.where(np.isin(typ,[2,3]),2,np.where(typ==4,4,6)))
    code=code+((code!=6)&(side==-1))
    return i[valid],state[valid],code[valid],np.diff(s.time)[valid]

def estimate(state,kind,dt,shrink_seconds=.5,pooled=False):
    counts=np.zeros((3,7)); exposure=np.zeros(3)
    np.add.at(counts,(state,kind),1)
    np.add.at(exposure,state,dt)
    if exposure.sum()<=0:raise ValueError("zero duration")
    # Positive prior for unobserved categories.
    pool=(counts.sum(axis=0)+.5)/(exposure.sum()+.5)
    if pooled:return np.broadcast_to(pool,(3,7)).copy()
    return (counts+shrink_seconds*pool)/(exposure[:,None]+shrink_seconds)

def score(rate,state,kind,dt):
    ll=np.log(rate[state,kind])-rate[state].sum(axis=1)*dt
    return float(ll.mean())
