"""Chronological forecast, marked intensity and shadow quote study."""
import argparse,csv,json
from pathlib import Path
from dataclasses import asdict
import numpy as np
from .lob import read_zip, read_pair, validate_sessions
from .fixture import make_session
from .features import split,Split,NAMES
from .softmax import choose,metrics,losses
from .intensity import records,estimate,score,KINDS
from .shadow import quote

def save_csv(path,rows):
    if not rows:return
    with open(path,"w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def combine(parts):
    return Split(np.concatenate([x.x for x in parts]),np.concatenate([x.y for x in parts]),np.concatenate([x.idx for x in parts]))

def block_ci(deltas,block=200,draws=1000,seed=93201):
    # Nonoverlapping contiguous blocks; bootstrap within session, keeping size
    # (up to edge-block length) rather than treating overlapping labels as IID.
    rng=np.random.default_rng(seed);num=np.zeros(draws);den=np.zeros(draws)
    for d in deltas:
        d=np.asarray(d,float)
        groups=[d[i:i+block] for i in range(0,len(d),block)]
        idx=rng.integers(0,len(groups),(draws,len(groups)))
        sums=np.array([x.sum() for x in groups]);sizes=np.array([len(x) for x in groups])
        num+=sums[idx].sum(axis=1);den+=sizes[idx].sum(axis=1)
    means=num/den
    return float(np.concatenate(deltas).mean()),float(np.quantile(means,.025)),float(np.quantile(means,.975))

def run(sessions,output,*,horizon=20,quick=False,include_details=False):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    validate_sessions(sessions)
    labels={s.synthetic for s in sessions}
    if len(labels)!=1:raise ValueError("do not pool fixture sessions with real-origin files")
    synthetic=labels.pop()
    parts=[split(s,horizon) for s in sessions]
    train=combine([p[0] for p in parts]); val=combine([p[1] for p in parts]);test=combine([p[2] for p in parts])
    names={"imbalance":np.array([0,1]),"full":np.arange(len(NAMES))}
    models={};selection=[]
    for name,cols in names.items():
        m,choices=choose(train,val,cols);models[name]=(m,cols)
        for loss,lam in choices:selection.append({"model":name,"penalty":lam,"validation_log_loss":loss,"chosen":lam==m.penalty})
    prior=(np.bincount(np.r_[train.y,val.y],minlength=3)+.5)/(len(train.y)+len(val.y)+1.5)
    summaries=[];deltas=[];pred_rows=[];hrows=[];qrows=[];rate_rows=[]
    for name,(m,cols) in models.items():
        for j,feature in enumerate(["intercept"]+[NAMES[k] for k in cols]):
            for k in range(3):
                rate_rows.append({"model":name,"feature":feature,"class":("down","flat","up")[k],"standardized_coefficient":float(m.weights[j,k]),"mean":float(m.mean[j-1]) if j else 0.,"scale":float(m.scale[j-1]) if j else 1.})
    for s,p in zip(sessions,parts):
        tr,va,te=p
        probs={"prior":np.broadcast_to(prior,(len(te.y),3))}
        for name,(m,cols) in models.items():probs[name]=m.predict(te.x[:,cols])
        for name,pr in probs.items():
            summaries.append({"session":s.name,"model":name,"n":len(te.y),**metrics(pr,te.y)})
        deltas.append(losses(probs["full"],te.y)-losses(probs["imbalance"],te.y))
        for j,i in enumerate(te.idx) if include_details else ():
            pred_rows.append({"session":s.name,"event_index":int(i),"target":int(te.y[j]),
                              **{f"{name}_{k}":float(pr[j,k]) for name,pr in probs.items() for k in range(3)}})
        i,state,kind,dt=records(s); cutoff=int(.8*s.n)
        trmask=i<cutoff; temask=i>cutoff
        for pooled in (True,False):
            rate=estimate(state[trmask],kind[trmask],dt[trmask],pooled=pooled)
            hrows.append({"session":s.name,"model":"pooled" if pooled else "state_conditioned","test_events":int(temask.sum()),
                          "mean_test_log_likelihood":score(rate,state[temask],kind[temask],dt[temask])})
        start=int(.8*s.n)
        for decision in range(start,s.n-1,100):
            for side in (-1,1):
                for lag in (0,5,25):
                    for credit in (False,True):
                        qrows.append({"session":s.name,**asdict(quote(s,decision,side,lag,cancel_credit=credit,markout_horizon=horizon))})
        print("completed chronological evaluation",s.name,flush=True)
    pooled_prob={"prior":np.broadcast_to(prior,(len(test.y),3))}
    pooled_prob.update({name:m.predict(test.x[:,cols]) for name,(m,cols) in models.items()})
    for name,p in pooled_prob.items():summaries.append({"session":"ALL","model":name,"n":len(test.y),**metrics(p,test.y)})
    delta,lo,hi=block_ci(deltas,draws=100 if quick else 1000)
    queue_summary=[]
    for lag in (0,5,25):
        for credit in (False,True):
            q=[r for r in qrows if r["latency_ms"]==lag and r["cancel_credit"]==credit]
            fills=[r for r in q if r["status"]=="shadow_filled"]
            marked=[r["markout_bps"] for r in fills if r["markout_bps"] is not None]
            counts={k:sum(r["status"]==k for r in q) for k in sorted({r["status"] for r in q})}
            queue_summary.append({"latency_ms":lag,"cancel_credit":credit,"attempted":len(q),"shadow_fills":len(fills),
                                  "fill_fraction":len(fills)/len(q),"mean_markout_bps":float(np.mean(marked)) if marked else None,
                                  "statuses":json.dumps(counts,sort_keys=True)})
    for name,rows in (("forecast_metrics",summaries),("model_selection",selection),("coefficients",rate_rows),
                      ("predictions",pred_rows),("intensity_scores",hrows),("quote_replay",qrows if include_details else []),("quote_summary",queue_summary)):
        save_csv(output/(name+".csv"),rows)
    meta={"data_kind":"synthetic fixture, NOT historical" if synthetic else "user-supplied LOBSTER-format input; archive metadata and SHA-256 recorded",
          "synthetic":synthetic,"sessions":[s.diagnostics() for s in sessions],"forecast_horizon_events":horizon,
          "train_n":len(train.y),"validation_n":len(val.y),"test_n":len(test.y),
          "primary_delta_full_minus_imbalance_log_loss":delta,"paired_block_bootstrap_ci_95":[lo,hi],
          "bootstrap_block_examples":200,"bootstrap_draws":100 if quick else 1000,
          "quick":quick,"split":"chronological within each session; not cross-date holdout"}
    (output/"metadata.json").write_text(json.dumps(meta,indent=2)+"\n")
    report(output,meta,summaries,hrows,queue_summary)
    print("results",output,flush=True)
    return meta

def report(output,meta,metrics_rows,hazards,qs):
    p=meta["primary_delta_full_minus_imbalance_log_loss"];lo,hi=meta["paired_block_bootstrap_ci_95"]
    lines=["# Bisque 0.2 — order-flow and execution research",
           "",f"**Data classification: {meta['data_kind']}.**",
           "This is a chronological, within-session validation, not a live trading backtest or cross-day generalization test.",
           "",f"Train / validation / test examples: {meta['train_n']:,} / {meta['validation_n']:,} / {meta['test_n']:,}.",
           f"Primary full-minus-imbalance log-loss difference: {p:.6f}; 95% session-stratified block bootstrap interval [{lo:.6f}, {hi:.6f}].",
           "", "| Model | Test examples | Log loss | Brier | Accuracy |","|---|---:|---:|---:|---:|"]
    for r in metrics_rows:
        if r["session"]=="ALL":lines.append(f"| {r['model']} | {r['n']} | {r['log_loss']:.6f} | {r['brier']:.6f} | {r['accuracy']:.2%} |")
    lines+=["","## Competing event rates","Higher mean test log likelihood is better under the working intensity model.",
            "| Session | Model | Mean event log likelihood |","|---|---|---:|"]
    for r in hazards:lines.append(f"| {r['session']} | {r['model']} | {r['mean_test_log_likelihood']:.6f} |")
    lines+=["","## Shadow quote replay",
            "Assumption sensitivity only; not historical executions. Markout is raw signed midpoint-minus-quote basis points for observable filled quotes only.",
            "| Delay (ms) | Credit cancellations ahead | Attempts | Shadow fills | Fill fraction | Mean markout (bp) |","|---:|---|---:|---:|---:|---:|"]
    for r in qs:
        mark="n/a" if r["mean_markout_bps"] is None else f"{r['mean_markout_bps']:.3f}"
        lines.append(f"| {r['latency_ms']} | {r['cancel_credit']} | {r['attempted']} | {r['shadow_fills']} | {r['fill_fraction']:.2%} | {mark} |")
    lines+=["","## Limitations","- A shadow quote does not modify the observed external order flow; the replay is explicitly counterfactual and censored when book visibility fails.",
            "- Windows overlap; contiguous-block inference only partly addresses dependence. With few sessions, intervals must not be construed as evidence of real-world generalization.",
            "- The intensity model is an approximate piecewise-constant competing Poisson model, not a fitted Hawkes process.",
            "- Forecast performance is not economic performance. No portfolio profit is reported.",
            "- Only if actual data is received and verified may the input be described as market-origin data. The bundled synthetic run is implementation evidence only."]
    (output/"REPORT.md").write_text("\n".join(lines)+"\n")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--zip",nargs="+",help="LOBSTER archives")
    p.add_argument("--pair",nargs=2,metavar=("MESSAGE","ORDERBOOK"))
    p.add_argument("--fixture",action="store_true")
    p.add_argument("--quick",action="store_true")
    p.add_argument("--output",default="results/v02")
    p.add_argument("--include-event-details",action="store_true",help="optional local event-level derived outputs; do not redistribute licensed input derivatives")
    a=p.parse_args()
    if sum(bool(x) for x in (a.zip,a.pair,a.fixture))!=1:p.error("choose exactly one input mode")
    if a.zip:
        sessions=[]
        for path in a.zip:
            ss=read_zip(path);sessions.extend(ss)
            print("loaded",[(s.name,s.n,s.depth) for s in ss],flush=True)
    elif a.pair:sessions=[read_pair(*a.pair)]
    else:sessions=[make_session(seed,2500 if a.quick else 24000) for seed in (43001,43002,43003)]
    run(sessions,a.output,quick=a.quick,include_details=a.include_event_details)
if __name__=="__main__":main()
