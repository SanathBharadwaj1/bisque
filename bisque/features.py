"""Causal order-book features and purged chronological event-time splits."""
from dataclasses import dataclass
import numpy as np

NAMES=("imbalance_l1","weighted_mid_offset_bps","imbalance_depth","log_depth",
       "spread_bps","ofi_1_norm","ofi_10_norm","ofi_50_norm","signed_execution_10_norm",
       "return_10_spread","return_50_spread","log_elapsed_10")
WINDOW=50

def trailing_sum(x,n):
    out=np.zeros(len(x),float)
    cs=np.r_[0.,np.cumsum(x,dtype=float)]
    idx=np.arange(len(x))+1
    out=cs[idx]-cs[np.maximum(0,idx-n)]
    return out

def feature_matrix(s):
    n=s.n;mid=s.mid
    spread=(s.ask-s.bid).astype(float)
    safe_spread=np.maximum(1,spread)
    depth=(s.bq+s.aq).astype(float);den=np.maximum(1,depth)
    imbalance=(s.bq-s.aq)/den
    weighted=(s.ask*s.bq.astype(float)+s.bid*s.aq.astype(float))/den
    depb=s.book[:,:,3].sum(axis=1,dtype=float)
    depa=s.book[:,:,1].sum(axis=1,dtype=float)
    ofi=np.zeros(n)
    # Cont et al.: increases in bids and decreases in asks contribute positively.
    ofi[1:]=(s.bid[1:]>=s.bid[:-1])*s.bq[1:]-(s.bid[1:]<=s.bid[:-1])*s.bq[:-1]-(s.ask[1:]<=s.ask[:-1])*s.aq[1:]+(s.ask[1:]>=s.ask[:-1])*s.aq[:-1]
    signed=np.where(s.kind==4,-s.side*s.size,0) # visible aggression, not resting side
    idx=np.arange(n)
    return np.column_stack((imbalance,(weighted-mid)/np.maximum(1,mid)*1e4,
        (depb-depa)/np.maximum(1,depb+depa),np.log1p(depb+depa),
        1e4*spread/np.maximum(1,mid),ofi/den,trailing_sum(ofi,10)/den,
        trailing_sum(ofi,50)/den,trailing_sum(signed,10)/den,
        (mid-mid[np.maximum(0,idx-10)])/safe_spread,
        (mid-mid[np.maximum(0,idx-50)])/safe_spread,
        np.log1p(np.maximum(0,s.time-s.time[np.maximum(0,idx-10)])*1000)))

@dataclass(frozen=True)
class Split:
    x: np.ndarray
    y: np.ndarray
    idx: np.ndarray

def split(s,horizon=20,cuts=None):
    if horizon<1 or s.n<WINDOW+5*horizon+50:
        raise ValueError(f"{s.name}: insufficient observations")
    n=s.n;x=feature_matrix(s)
    i=np.arange(WINDOW,n-horizon)
    invalid=np.r_[0,np.cumsum(~s.valid,dtype=int)]
    # Exclude windows that encounter invalid book states/halt, including target.
    ok=(invalid[i+horizon+1]-invalid[i-WINDOW])==0
    i=i[ok]
    y=np.sign(s.mid[i+horizon]-s.mid[i]).astype(int)+1
    cuts=(0,int(.6*n),int(.8*n),n) if cuts is None else tuple(cuts)
    if len(cuts)!=4 or cuts[0]!=0 or cuts[-1]!=n or not all(a<b for a,b in zip(cuts,cuts[1:])):raise ValueError("invalid split boundaries")
    result=[]
    for lo,hi in zip(cuts,cuts[1:]):
        keep=(i>=lo)&(i+horizon<hi)
        if keep.sum()<25:raise ValueError(f"{s.name}: too few usable examples in split {lo}:{hi}")
        result.append(Split(x[i[keep]],y[keep],i[keep]))
    return tuple(result)
