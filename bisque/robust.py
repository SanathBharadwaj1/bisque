"""Exploratory total-variation robust Bellman operator and exact policy evaluation.

The ambiguity set is rectangular: nature can choose a different transition law
within a TV ball of the nominal conditional probability row at each state/action.
This is not a calibrated market model; robustness radii are sensitivity parameters.
"""
import numpy as np
from .model import (ACTIONS, OUTCOMES, SIGNALS, SIGNAL_INDEX, Config,
                    action_valid, transition, validate_kernel)
from .policy import DPSolution, solve

def worst_distribution(p, scores, radius):
    """Exact greedy mass transfer for min q·scores, TV(p,q)<=radius.

    TV = 0.5*sum |p-q|. Transfer mass from highest-score atoms to lowest-score
    atoms until the budget or beneficial transfer is exhausted.
    """
    p=np.asarray(p,dtype=float); scores=np.asarray(scores,dtype=float)
    if p.ndim!=1 or p.shape!=scores.shape or not np.isfinite(scores).all() or not np.isfinite(p).all():
        raise ValueError("invalid vectors")
    if np.any(p<0) or not np.isclose(p.sum(),1) or not 0<=radius<=1:
        raise ValueError("invalid probability or radius")
    q=p.copy()
    order=np.argsort(scores,kind="stable")
    low=0;high=len(order)-1; left=float(radius)
    while left>1e-13 and low<high:
        i,j=order[low],order[high]
        if scores[i]>=scores[j]:break
        amount=min(left,1-q[i],q[j])
        q[i]+=amount; q[j]-=amount; left-=amount
        if q[i]>=1-1e-13: low+=1
        if q[j]<=1e-13: high-=1
    return q

def robust_value(p,scores,radius):
    # Same exact greedy algorithm, with validated inputs at solve entry.
    order=np.argsort(scores,kind="stable")
    q=p.copy(); low=0; high=len(order)-1; left=radius
    while left>1e-13 and low<high:
        i,j=order[low],order[high]
        if scores[i]>=scores[j]:break
        amount=min(left,1-q[i],q[j])
        q[i]+=amount;q[j]-=amount;left-=amount
        if q[i]>=1-1e-13:low+=1
        if q[j]<=1e-13:high-=1
    return float(q@scores)

def solve_robust(p,cfg=Config(),radius=.05):
    validate_kernel(p)
    if not 0<=radius<=1:raise ValueError("radius outside [0,1]")
    if radius==0:return solve(p,cfg)
    qs=list(range(-cfg.max_inventory,cfg.max_inventory+1))
    v=np.zeros((cfg.horizon+1,len(qs),3))
    choices=np.zeros(v.shape,dtype=np.int16)
    v[0]=np.array([-cfg.liquidation_cost*abs(q) for q in qs])[:,None]
    # Precompute for all feasible inventory/actions; same game as nominal DP.
    transitions={}
    nz=np.array([SIGNAL_INDEX[o.side] for o in OUTCOMES])
    for q in qs:
        for ai,a in enumerate(ACTIONS):
            if not action_valid(q,a,cfg):continue
            rows=[transition(q,a,o,cfg) for o in OUTCOMES]
            transitions[q,ai]=(np.array([r[0]+cfg.max_inventory for r in rows]),np.array([r[2] for r in rows]))
    for t in range(1,cfg.horizon+1):
        for qi,q in enumerate(qs):
            for zi in range(3):
                best=-np.inf; idx=0
                for ai,a in enumerate(ACTIONS):
                    if (q,ai) not in transitions:continue
                    dst,r=transitions[q,ai]
                    score=robust_value(p[zi],r+v[t-1,dst,nz],radius)
                    if score>best:
                        best=score;idx=ai
                v[t,qi,zi]=best;choices[t,qi,zi]=idx
    return DPSolution(cfg,v,choices)

def evaluate_exact(policy,p,cfg=Config(),metric="utility"):
    """Policy evaluation under a specified synthetic kernel, no Monte Carlo noise."""
    validate_kernel(p)
    if metric not in ("utility","pnl"):raise ValueError("unsupported metric")
    qs=range(-cfg.max_inventory,cfg.max_inventory+1)
    v=np.zeros((cfg.horizon+1,2*cfg.max_inventory+1,3))
    v[0]=np.array([-cfg.liquidation_cost*abs(q) for q in qs])[:,None]
    for t in range(1,cfg.horizon+1):
        for q in qs:
            for z in SIGNALS:
                a=policy(t,q,z)
                val=0.
                for prob,o in zip(p[SIGNAL_INDEX[z]],OUTCOMES):
                    q2,pnl,u,_=transition(q,a,o,cfg)
                    val+=prob*((u if metric=="utility" else pnl)+v[t-1,q2+cfg.max_inventory,SIGNAL_INDEX[o.side]])
                v[t,q+cfg.max_inventory,SIGNAL_INDEX[z]]=val
    return float(v[cfg.horizon,cfg.max_inventory,SIGNAL_INDEX[0]])

def exploratory(output):
    """Post-primary-run model diagnostics, explicitly not a confirmatory test."""
    from pathlib import Path
    from .model import REGIMES,tape,fit_kernel,true_kernel
    from .policy import fixed,skew
    from .experiment import write_csv
    output=Path(output);cfg=Config()
    train=[tape(REGIMES[0],i,cfg.horizon) for i in range(11000,11200)]
    cond=fit_kernel(train);pool=fit_kernel(train,pooled=True)
    nominal=solve(cond,cfg);pooled=solve(pool,cfg)
    policies={"abstain":fixed(0,cfg),"inventory_skew":skew(cfg),"pooled_dp":pooled.quote,
              "conditional_dp":nominal.quote}
    radii=(.02,.05,.10)
    for rad in radii:
        s=solve_robust(cond,cfg,rad)
        policies[f"tv_robust_{rad:.2f}"]=s.quote
        print("built robust DP radius",rad,flush=True)
    rows=[]
    for regime in REGIMES:
        true=true_kernel(regime)
        # Oracle has knowledge of the synthetic generator, NOT an implementable comparator.
        oracle=solve(true,cfg)
        expected_oracle=float(oracle.values[cfg.horizon,cfg.max_inventory,SIGNAL_INDEX[0]])
        for name,policy in policies.items():
            ev=evaluate_exact(policy,true,cfg)
            rows.append(dict(regime=regime.name,policy=name,exact_expected_utility=ev,
                             oracle_upper_bound=expected_oracle,oracle_gap=expected_oracle-ev))
        print("evaluated exact values",regime.name,flush=True)
    write_csv(output/"exploratory_exact_values.csv",rows)
    lines=["# Exploratory exact policy evaluation and total-variation robustness","",
           "**Post-primary-run diagnostic.** Not a prespecified hypothesis test. No new data were used to fit policies.",
           "Values below are computed exactly under the known synthetic generator, not estimated from realized paths. The oracle uses unavailable generator parameters and is only an upper bound.",
           "The robust policies are trained only on baseline data; the total-variation radius is varied without selecting a winner on the test set.",
           "", "| Regime | Policy | Exact expected utility | Oracle gap |","|---|---|---:|---:|"]
    for r in rows:lines.append(f"| {r['regime']} | {r['policy']} | {r['exact_expected_utility']:.4f} | {r['oracle_gap']:.4f} |")
    lines+=["","A TV ball is not evidence of real market robustness. It is a deliberately pessimistic local ambiguity model; too large a radius can make abstention optimal."]
    (output/"EXPLORATORY.md").write_text("\n".join(lines)+"\n")

if __name__=="__main__":
    import sys
    exploratory(sys.argv[1] if len(sys.argv)>1 else "results")
