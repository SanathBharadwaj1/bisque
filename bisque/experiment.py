"""Locked experiment: train/test separation, paired tapes, path-level inference."""
from dataclasses import asdict
import csv, json, platform, sys, math
from pathlib import Path
import numpy as np
from .model import (Config, REGIMES, SIGNAL_INDEX, OUTCOMES, OUTCOME_INDEX,
                    tape, fit_kernel, predict_move)
from .policy import solve, fixed, skew
from .sim import simulate

def paired_ci(a,b,seed,draws=2000):
    d=np.asarray(a)-np.asarray(b)
    rng=np.random.default_rng(seed)
    boot=d[rng.integers(0,len(d),(draws,len(d)))].mean(axis=1)
    return float(d.mean()),float(np.quantile(boot,.025)),float(np.quantile(boot,.975))

def write_csv(path,rows):
    with open(path,"w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def scores(paths,p):
    mse=0.; logloss=0.; brier=0.; actual=[]; pred=[]; n=0
    moves=np.array([o.move for o in OUTCOMES])
    for path in paths:
        z=0
        for o in path:
            row=p[SIGNAL_INDEX[z]]
            mu=float(row@moves)
            mse+=(o.move-mu)**2
            prob=np.array([row[moves==m].sum() for m in (-1,0,1)])
            one=np.array([o.move==m for m in (-1,0,1)],dtype=float)
            brier+=float(((prob-one)**2).sum())
            logloss-=math.log(max(float(prob[o.move+1]),1e-15))
            actual.append(o.move); pred.append(mu); n+=1; z=o.side
    return dict(observations=n,mse=mse/n,brier=brier/n,log_loss=logloss/n,
                mean_prediction=float(np.mean(pred)),mean_move=float(np.mean(actual)))

def summarize(regime,policy,results):
    a=np.array([x.pnl for x in results])
    markouts=[x.mean_markout for x in results if x.mean_markout is not None]
    return dict(regime=regime,policy=policy,paths=len(a),
                mean_pnl=float(a.mean()),sd_pnl=float(a.std(ddof=1)),
                mean_utility=float(np.mean([x.utility for x in results])),
                q05_pnl=float(np.quantile(a,.05)),loss_fraction=float((a<0).mean()),
                mean_fills=float(np.mean([x.fills for x in results])),
                mean_max_inventory=float(np.mean([x.max_inventory for x in results])),
                mean_risk_penalty=float(np.mean([x.risk_penalty for x in results])),
                mean_fees=float(np.mean([x.fees for x in results])),
                mean_liquidation=float(np.mean([x.liquidation for x in results])),
                mean_path_markout=float(np.mean(markouts)) if markouts else None,
                max_inventory_observed=max(x.max_inventory for x in results))

def run(output: Path,quick=False):
    output.mkdir(parents=True,exist_ok=True)
    cfg=Config()
    ntrain=10 if quick else 200
    ntest=10 if quick else 500
    train=[tape(REGIMES[0],s,cfg.horizon) for s in range(11000,11000+ntrain)]
    cond=fit_kernel(train); pooled=fit_kernel(train,pooled=True)
    sol_cond=solve(cond,cfg); sol_pool=solve(pooled,cfg)
    policies={"abstain":fixed(0,cfg),"fixed_1":fixed(1,cfg),"fixed_2":fixed(2,cfg),
              "inventory_skew":skew(cfg),"pooled_dp":sol_pool.quote,"conditional_dp":sol_cond.quote}
    all_rows=[]; summary=[]; contrasts=[]; forecast=[]; book_checks=0
    for ri,regime in enumerate(REGIMES):
        paths=[tape(regime,s,cfg.horizon) for s in range(21000,21000+ntest)]
        for name,p in (("pooled",pooled),("conditional",cond)):
            forecast.append({"regime":regime.name,"model":name,**scores(paths,p)})
        by={}
        for name,policy in policies.items():
            rs=[]
            for j,path in enumerate(paths):
                r=simulate(path,policy,cfg,book_execution=False)
                # Full book re-execution on a predetermined held-out path in every cell.
                if j==0:
                    ref=simulate(path,policy,cfg,book_execution=True)
                    for key,val in r.as_dict().items():
                        other=ref.as_dict()[key]
                        if val is None: assert other is None
                        else: assert abs(val-other)<1e-8,(key,val,other)
                    book_checks+=1
                rs.append(r)
                all_rows.append(dict(regime=regime.name,policy=name,seed=21000+j,**r.as_dict()))
            by[name]=rs
            summary.append(summarize(regime.name,name,rs))
        for metric in ("utility","pnl"):
            a=[getattr(x,metric) for x in by["conditional_dp"]]
            b=[getattr(x,metric) for x in by["pooled_dp"]]
            mean,lo,hi=paired_ci(a,b,81000+ri*2+(metric=="pnl"),200 if quick else 2000)
            contrasts.append(dict(regime=regime.name,metric=metric,mean_difference=mean,ci_low=lo,ci_high=hi,
                                  primary=(ri==0 and metric=="utility")))
        print("completed",regime.name,flush=True)
    write_csv(output/"path_results.csv",all_rows)
    write_csv(output/"summary.csv",summary)
    write_csv(output/"paired_contrasts.csv",contrasts)
    write_csv(output/"forecast_scores.csv",forecast)
    write_csv(output/"estimated_kernel.csv",[
        {"model":name,"prior_signal":z,"aggressor":o.side,"depth":o.depth,"move":o.move,
         "probability":float(p[SIGNAL_INDEX[z],i])}
        for name,p in (("pooled",pooled),("conditional",cond))
        for z in (-1,0,1) for i,o in enumerate(OUTCOMES)])
    meta={"version":"0.1.0","synthetic":True,"quick":quick,"config":asdict(cfg),
          "regimes":[asdict(x) for x in REGIMES],"train_seed_range":[11000,10999+ntrain],
          "test_seed_range":[21000,20999+ntest],"paths_per_regime":ntest,
          "policy_count":len(policies),"bootstrap_draws":200 if quick else 2000,
          "book_full_path_cross_checks":book_checks,
          "python":sys.version.split()[0],"numpy":np.__version__,"platform":platform.platform(),
          "conditional_fitted_expected_value":float(sol_cond.values[cfg.horizon,cfg.max_inventory,SIGNAL_INDEX[0]]),
          "pooled_fitted_expected_value":float(sol_pool.values[cfg.horizon,cfg.max_inventory,SIGNAL_INDEX[0]]),
          "conditional_expected_mid_move_by_signal":{str(z):predict_move(cond,z) for z in (-1,0,1)}}
    (output/"metadata.json").write_text(json.dumps(meta,indent=2)+"\n")
    report(output,meta,summary,contrasts,forecast)
    try:
        from .plot import plots
        plots(output,summary,contrasts)
    except ImportError:
        pass
    print("wrote",output,flush=True)

def report(output,meta,summary,contrasts,forecast):
    p=contrasts[0]
    direction="positive" if p["ci_low"]>0 else "negative" if p["ci_high"]<0 else "inconclusive at this precision"
    lines=["# Bisque 0.1 — synthetic experiment results","",
           "**Simulation only. No real-market profitability claim.**",
           f"{meta['paths_per_regime']} held-out paths per regime; {meta['config']['horizon']} rounds per path; {meta['policy_count']} strategies.",
           "", "## Primary result",
           f"Conditional minus pooled DP mean utility: **{p['mean_difference']:.3f} tick-lot units** "
           f"(paired bootstrap 95% interval {p['ci_low']:.3f} to {p['ci_high']:.3f}). "
           f"The interval is {direction}.",
           "Utility is terminal liquidation-adjusted P&L less running quadratic inventory penalties. "
           "Do not equate simulated utility gains with live alpha.",
           "", "## Baseline policy comparison",
           "| Policy | Mean P&L | Mean utility | 5th percentile P&L | Mean fills | Mean max inventory |",
           "|---|---:|---:|---:|---:|---:|"]
    for x in summary:
        if x["regime"]=="baseline":
            lines.append(f"| {x['policy']} | {x['mean_pnl']:.3f} | {x['mean_utility']:.3f} | {x['q05_pnl']:.3f} | {x['mean_fills']:.2f} | {x['mean_max_inventory']:.2f} |")
    lines+=["","## Distribution shift",
            "| Regime | Conditional − pooled utility | 95% interval |",
            "|---|---:|---:|"]
    for x in contrasts:
        if x["metric"]=="utility":
            lines.append(f"| {x['regime']} | {x['mean_difference']:.3f} | [{x['ci_low']:.3f}, {x['ci_high']:.3f}] |")
    lines+=["","## Forecasting diagnostics",
            "Lower MSE, Brier score and log loss are better. The target is the next integer midpoint move.",
            "| Regime | Model | MSE | Brier | Log loss |","|---|---|---:|---:|---:|"]
    for x in forecast:
        lines.append(f"| {x['regime']} | {x['model']} | {x['mse']:.5f} | {x['brier']:.5f} | {x['log_loss']:.5f} |")
    lines+=["","## Interpretation and limitations",
            "- The generator creates an explicit information channel through the previous aggressor sign. A gain in the baseline only demonstrates that the policy can exploit the information present in this toy model.",
            "- Regime shifts change the signal and execution law while policies remain trained on the original distribution; deterioration is a meaningful negative result.",
            "- Prices and flows are exogenous; queue replenishment is stylized. The model omits strategic interaction, endogenous price impact, latency, hidden liquidity and exchange-specific fees.",
            "- The confidence intervals resample independent complete synthetic paths and quantify simulation-sampling variation conditional on this generator; they are not real-market confidence intervals.",
            f"- {meta['book_full_path_cross_checks']} full path simulations were replayed with the independent price-time order book and matched the analytical execution ledger.",
            "- The raw path-level CSV and fitted transition kernel are included so every reported number can be independently recomputed.",
            "- Historical LOBSTER data was unavailable in the build environment. The paired-file import diagnostics are implemented, but this run is not calibrated to historical observations."]
    (output/"REPORT.md").write_text("\n".join(lines)+"\n")
