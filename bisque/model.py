"""Synthetic transition kernel, categorical estimation, and analytical reward."""
from dataclasses import dataclass
from itertools import product
import numpy as np

SIGNALS = (-1, 0, 1)
DISTANCES = (0, 1, 2, 3)  # 0 means do not quote
ACTIONS = tuple(product(DISTANCES, repeat=2))
@dataclass(frozen=True)
class Outcome:
    side: int    # aggressive buy=+1, aggressive sell=-1, no flow=0
    depth: int
    move: int    # exogenous reference mid-price change in ticks

OUTCOMES = tuple(Outcome(s, d, m) for s in SIGNALS
                 for d in ((0,) if s == 0 else (1, 2, 3))
                 for m in SIGNALS)
OUTCOME_INDEX = {o: i for i, o in enumerate(OUTCOMES)}
SIGNAL_INDEX = {s: i for i, s in enumerate(SIGNALS)}

@dataclass(frozen=True)
class Config:
    horizon: int = 80
    max_inventory: int = 4
    fee: float = 0.12
    risk: float = 0.035
    liquidation_cost: float = 1.1

@dataclass(frozen=True)
class Regime:
    name: str
    persistence: float
    adverse: float
    liquidity: float
    deep: float
REGIMES = (
    Regime("baseline", .66, .56, .88, .31),
    Regime("adverse_selection", .66, .83, .88, .31),
    Regime("low_liquidity", .66, .56, .48, .13),
    Regime("persistent_flow", .86, .62, .88, .31),
    Regime("reversed_flow", .28, .56, .88, .31),
)

def true_kernel(regime: Regime) -> np.ndarray:
    """Known DGP, used only to generate experiment tapes (not train policies)."""
    p = np.zeros((3, len(OUTCOMES)))
    for i,z in enumerate(SIGNALS):
        ps = {0: 1-regime.liquidity,
              1: regime.liquidity*(.5 if z==0 else regime.persistence if z==1 else 1-regime.persistence),
              -1: regime.liquidity*(.5 if z==0 else regime.persistence if z==-1 else 1-regime.persistence)}
        for j,o in enumerate(OUTCOMES):
            pd = 1. if o.side==0 else (1-regime.deep if o.depth==1 else regime.deep*.65 if o.depth==2 else regime.deep*.35)
            if o.side==0:
                pm = .8 if o.move==0 else .1
            else:
                pm = (regime.adverse if o.move==o.side else
                      (1-regime.adverse)*.72 if o.move==0 else (1-regime.adverse)*.28)
            p[i,j]=ps[o.side]*pd*pm
    validate_kernel(p)
    return p

def validate_kernel(p):
    if p.shape != (3,len(OUTCOMES)) or not np.isfinite(p).all() or (p<0).any() or not np.allclose(p.sum(axis=1),1):
        raise ValueError("invalid probability kernel")

def tape(regime: Regime, seed: int, horizon: int) -> tuple[Outcome,...]:
    rng=np.random.default_rng(seed)
    p=true_kernel(regime)
    z=0
    out=[]
    # Inverse CDF using one uniform per event: reproducible across policies.
    cdf=np.cumsum(p,axis=1)
    cdf[:,-1]=1.
    for u in rng.random(horizon):
        o=OUTCOMES[int(np.searchsorted(cdf[SIGNAL_INDEX[z]],u,side="right"))]
        out.append(o); z=o.side
    return tuple(out)

def fit_kernel(tapes, smoothing=.05, pooled=False):
    """Smoothed multinomial MLE/MAP-style estimate (pseudo-counts)."""
    counts=np.full((3,len(OUTCOMES)),float(smoothing))
    for path in tapes:
        z=0
        for o in path:
            counts[SIGNAL_INDEX[z],OUTCOME_INDEX[o]]+=1
            z=o.side
    if pooled:
        # Prior mass per pooled category equals total prior mass across rows.
        counts=np.broadcast_to(counts.sum(axis=0),counts.shape).copy()
    p=counts/counts.sum(axis=1,keepdims=True)
    validate_kernel(p)
    return p

def action_valid(q, action, cfg):
    b,a=action
    return b in DISTANCES and a in DISTANCES and not (q>=cfg.max_inventory and b) and not (q<=-cfg.max_inventory and a)

def transition(q: int, action: tuple[int,int], o: Outcome, cfg: Config):
    """Exact single-lot transition for the explicitly specified toy simulator."""
    b,a=action
    if not action_valid(q,action,cfg):
        raise ValueError("inventory boundary")
    fill = 1 if o.side==-1 and b and o.depth>=b else -1 if o.side==1 and a and o.depth>=a else 0
    distance=b if fill==1 else a if fill==-1 else 0
    q2=q+fill
    pnl=distance-cfg.fee if fill else 0.
    pnl+=q2*o.move
    utility=pnl-cfg.risk*q2*q2
    return q2,pnl,utility,fill

def predict_move(p, z):
    return float(p[SIGNAL_INDEX[z]] @ np.array([o.move for o in OUTCOMES]))
