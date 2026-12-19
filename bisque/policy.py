"""Finite-horizon Bellman optimal control and simple comparators."""
from dataclasses import dataclass
import numpy as np
from .model import ACTIONS, OUTCOMES, SIGNALS, SIGNAL_INDEX, Config, transition, action_valid, validate_kernel

@dataclass
class DPSolution:
    cfg: Config
    values: np.ndarray     # [remaining, inventory offset, signal index]
    choices: np.ndarray    # stores index into ACTIONS
    def quote(self, remaining, inventory, signal):
        if not 1<=remaining<=self.cfg.horizon:
            raise ValueError("remaining outside policy domain")
        return ACTIONS[int(self.choices[remaining,inventory+self.cfg.max_inventory,SIGNAL_INDEX[signal]])]

def solve(p, cfg=Config()):
    """Solve exact finite-state MDP by backward induction, precomputing transitions."""
    validate_kernel(p)
    Q=list(range(-cfg.max_inventory,cfg.max_inventory+1))
    shape=(len(Q),len(ACTIONS),len(OUTCOMES))
    dest=np.zeros(shape,dtype=np.int32)
    rewards=np.zeros(shape)
    valid=np.zeros((len(Q),len(ACTIONS)),dtype=bool)
    nz=np.array([SIGNAL_INDEX[o.side] for o in OUTCOMES])
    for i,q in enumerate(Q):
        for j,a in enumerate(ACTIONS):
            if not action_valid(q,a,cfg): continue
            valid[i,j]=True
            for k,o in enumerate(OUTCOMES):
                q2,_,u,_=transition(q,a,o,cfg)
                dest[i,j,k]=q2+cfg.max_inventory
                rewards[i,j,k]=u
    v=np.zeros((cfg.horizon+1,len(Q),3))
    choices=np.zeros(v.shape,dtype=np.int16)
    v[0]=np.array([-cfg.liquidation_cost*abs(q) for q in Q])[:,None]
    for t in range(1,cfg.horizon+1):
        totals=rewards+v[t-1][dest,nz]
        scores=np.einsum("iao,zo->iaz",totals,p)
        scores=np.where(valid[:,:,None],scores,-np.inf)
        choices[t]=scores.argmax(axis=1)
        v[t]=scores.max(axis=1)
    return DPSolution(cfg,v,choices)

def fixed(distance, cfg):
    def quote(remaining,q,z):
        return (distance if q<cfg.max_inventory else 0,
                distance if q>-cfg.max_inventory else 0)
    return quote

def skew(cfg):
    def quote(remaining,q,z):
        # Long inventory widens buy quote and narrows sell quote; reverse if short.
        b=min(3,max(1,2+q))
        a=min(3,max(1,2-q))
        return (b if q<cfg.max_inventory else 0,a if q>-cfg.max_inventory else 0)
    return quote
