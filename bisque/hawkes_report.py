"""Build v0.3 research report from aggregate output tables."""
import argparse,csv,json
from pathlib import Path
import numpy as np

def read(path):return list(csv.DictReader(path.open()))
def run(root):
    root=Path(root)
    p=read(root/'historical/metrics.csv');m=read(root/'exploratory_multiscale/metrics.csv')
    c=read(root/'historical/contrasts.csv');e=read(root/'exploratory_multiscale/contrasts.csv')
    syn=read(root/'synthetic/recovery.csv');res=read(root/'synthetic/continuous_rescaling.csv')
    meta=json.loads((root/'historical/metadata.json').read_text())
    n=sum(s['events'] for s in meta['sessions']);test=meta['test_events']
    names=[s['name'] for s in meta['sessions']]
    def row(rows,s,mode):return next(r for r in rows if r['session']==s and r['model']==mode)
    def value(rows,s,mode,k):return float(row(rows,s,mode)[k])
    def weighted(rows,mode):
        rr=[r for r in rows if r['model']==mode];nn=np.array([int(r['test_events']) for r in rr])
        return np.dot(nn,[float(r['test_log_score_per_event']) for r in rr])/nn.sum()
    lines=["# Bisque v0.3 — Forecasting marked order flow with stable Hawkes count models",
           "", "## Abstract",
           f"On {n:,} LOBSTER depth-five message records across five equities on one historical trading day, we "
           f"fit and evaluate causal multivariate order-flow count forecasts. The fixed protocol uses 10 ms bins, "
           f"chronological common-clock partitions, and {test:,} held-out events. The full model improves "
           "conditional log score against three competing intensity models. Known-parameter recovery and "
           "continuous-time compensator diagnostics validate the numerical methods. A post-primary multiscale "
           "extension reduces residual serial dependence but remains imperfectly calibrated. No economic "
           "performance or across-day inference is established.",
           "", "## 1. Inputs and experimental controls",
           f"- {sum(s['total_bins'] for s in meta['sessions']):,} total bins, "
           f"{sum(s['occupied_bins'] for s in meta['sessions']):,} occupied, "
           f"{sum(s['multi_event_bins'] for s in meta['sessions']):,} with multiple events; "
           f"{sum(s['same_timestamp_events'] for s in meta['sessions']):,} adjacent equal-time events.",
           "- AAPL, AMZN, GOOG, INTC, MSFT, 2012-06-21, 09:30–16:00 Eastern. "
           "Five depth-five files, one per asset; extra depth variants are not independent observations.",
           "- Training before 13:24, validation 13:24–14:42, test 14:42–16:00; "
           "only observed prior bins enter sequential predictions. Decay chosen using validation only.",
           "- All empty-bin penalties included; no arbitrary tie breaking, no same-bin future exposure. "
           "Source filenames and SHA-256 recorded in historical/metadata.json.",
           "", "## 2. Locked primary result", "",
           "Test log score in nats per event, **higher (less negative) is better**.", "",
           "| Stock | Test events | Poisson | Shared activity | Diagonal Hawkes | Full Hawkes | Full spectral radius |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for s in names:
        vals=[value(p,s,mode,'test_log_score_per_event') for mode in ('poisson','activity','diagonal','full')]
        lines.append(f"| {s.split('_')[0]} | {int(row(p,s,'full')['test_events']):,} | "+" | ".join(f"{v:.4f}" for v in vals)+f" | {value(p,s,'full','rho'):.4f} |")
    lines.append(f"| **Event-weighted** | **{test:,}** | "+" | ".join(f"**{weighted(p,k):.4f}**" for k in ('poisson','activity','diagonal','full'))+" | — |")
    lines+=["","Paired held-out improvements, joint 60-second block-bootstrap interval (conditional on this day):",
            "", "| Baseline | Full minus baseline (nats/event) | 95% descriptive interval |",
            "|---|---:|---:|"]
    for r in c:lines.append(f"| {r['baseline']} | {float(r['full_minus_baseline_score_per_event']):+.5f} | [{float(r['block_interval_low']):+.5f}, {float(r['block_interval_high']):+.5f}] |")
    lines+=["","![Primary comparison](figures/primary_contrasts.png)","",
            "All five instruments improve under the full model compared with all three baselines. The dynamic "
            "shared-activity control is substantially stronger than stationary Poisson. All full models chose "
            "20 ms (the grid's shortest decay) and all five saturated the conservative unweighted row cap. "
            "The raw fitted spectral radii remain below one, but the next section's residuals reveal material "
            "misspecification. This is evidence of predictive associations, not structural causation.",
            "", "## 3. Known-parameter recovery", "",
            "Three independent continuous branching simulations and three independent conditional-count simulations, "
            "at known decay 100 ms. Train after 100 s burn-in through 2400 s, test final 800 s. "
            "Recovery error is relative Frobenius norm for the branching matrix.", "",
            "| Mechanism | Seed | Training events | Test events | Excitation error | Base error | Fitted ρ | Fit minus Poisson |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in syn:lines.append(f"| {r['kind']} | {r['seed']} | {int(r['train_events']):,} | {int(r['test_events']):,} | {float(r['alpha_relative_frobenius_error']):.2%} | {float(r['base_relative_l2_error']):.2%} | {float(r['fit_rho']):.4f} | {float(r['fit_minus_poisson_score_per_event']):+.4f} |")
    lines+=["","![Synthetic recovery](figures/synthetic_recovery.png)","",
            "True spectral radius is 0.49556. Continuous fitted rescaled interval KS distances to Exp(1) "
            f"range from {min(float(r['ks_distance_to_exp1']) for r in res if r['model']=='fitted'):.4f} to "
            f"{max(float(r['ks_distance_to_exp1']) for r in res if r['model']=='fitted'):.4f}, versus "
            f"{min(float(r['ks_distance_to_exp1']) for r in res if r['model']=='poisson'):.4f}–"
            f"{max(float(r['ks_distance_to_exp1']) for r in res if r['model']=='poisson'):.4f} for the Poisson fit. "
            "Descriptive diagnostic only; known decay and well-specified synthetic truth do not establish "
            "historical identifiability. The fitted and true model score differences are near zero; "
            "small positive differences can occur on finite test samples.",
            "", "## 4. Fixed bin-resolution sensitivity (AAPL only)", "",
            "| Bin width | Test events | Full vs shared activity | Full vs diagonal |",
            "|---:|---:|---:|---:|"]
    for b in (1,10,50):
        rr=p if b==10 else read(root/f'sensitivity_{b}ms/metrics.csv')
        ss=names[0];f=value(rr,ss,'full','test_log_score_per_event');a=value(rr,ss,'activity','test_log_score_per_event');d=value(rr,ss,'diagonal','test_log_score_per_event')
        lines.append(f"| {b} ms | {int(row(rr,ss,'full')['test_events']):,} | {f-a:+.5f} | {f-d:+.5f} |")
    lines+=["","![Resolution sensitivity](figures/bin_sensitivity.png)","",
            "Compare paired contrasts only within a bin width; raw log scores across different bin widths "
            "are not comparable. The same observed events are used each time, not independent replicates.",
            "", "## 5. Exploratory multiscale extension", "",
            "After seeing the primary result, we fit four fixed geometric bases (2 ms, 50 ms, 1 s, 30 s) and "
            "a pretest-rate-weighted stability constraint. We evaluate against a weighted single kernel, "
            "multiscale diagonal, and multiscale shared activity, all on the already-inspected period. "
            "This is explicitly post-primary exploratory evidence.", "",
            "| Model | Event-weighted log score | Test count forecast / observed |",
            "|---|---:|---:|"]
    for rr,mode in [(p,'full'),(m,'weighted_single'),(m,'multiscale_activity'),(m,'multiscale_diagonal'),(m,'multiscale_full')]:
        a=[r for r in rr if r['model']==mode];ratio=sum(float(r.get('expected',r.get('total_expected'))) for r in a)/sum(int(r['test_events']) for r in a)
        lines.append(f"| {mode} | {weighted(rr,mode):.5f} | {ratio:.3f} |")
    lines+=["","| Exploratory baseline | Full multiscale improvement | Conditional block interval |",
            "|---|---:|---:|"]
    for r in e:lines.append(f"| {r['baseline']} | {float(r['delta_nats_per_event']):+.5f} | [{float(r['block_low']):+.5f}, {float(r['block_high']):+.5f}] |")
    lines+=["","| Stock | Single scale residual ACF(1) | Multiscale residual ACF(1) | Multiscale residual SD | Multiscale ρ |",
            "|---|---:|---:|---:|---:|"]
    for s in names:lines.append(f"| {s.split('_')[0]} | {value(p,s,'full','total_resid_acf1'):.4f} | {value(m,s,'multiscale_full','resid_acf1'):.4f} | {value(m,s,'multiscale_full','resid_sd'):.3f} | {value(m,s,'multiscale_full','rho'):.4f} |")
    lines+=["","![Residual diagnostic](figures/residual_autocorrelation.png)","","![Excitation matrices](figures/aapl_excitation_multiscale.png)","",
            "The more flexible model improves upon the original full model and the stronger multiscale baselines. "
            "Aggregate expected count improves from about 84.5% to 102.9% of observed count. "
            "Lag-one second-level residual correlation is near zero, but residual dispersions remain substantially "
            "above one and per-second means are negative; extreme positive bursts and quieter typical seconds "
            "are not adequately captured. Near-zero autocorrelation is not proof of correct model specification. "
            "The rate-weighted single-kernel variant alone does not improve aggregate log score over the original "
            "full model, an important negative control. The longest decay may capture changing background activity, "
            "not genuine long-run self-excitation.",
            "", "## 6. Conclusions and limits",
            "- The primary and exploratory findings demonstrate within-day count prediction, not directional accuracy, "
            "realized profit, or an investable strategy.",
            "- The synthetic result tests fitting and compensator implementation under known truth. "
            "Its data-generating assumptions are intentionally simplified.",
            "- Five equities on one calendar date cannot establish robustness across market days or regimes. "
            "LOBSTER depth filtering, ties, binning and nonnegative constraints restrict interpretation.",
            "- Next scientific milestone: pre-register a multi-day external holdout using newly obtained sessions, "
            "then test state-dependent or inhibitory models and execution-linked stochastic control.",
            "", "For mathematics, see [METHODS_V03](../../research/METHODS_V03.md); "
            "for frozen experiment and explicitly exploratory extension see [protocol](../../research/PROTOCOL_V03.md) "
            "and [multiscale protocol](../../research/EXPLORATORY_V03.md)."]
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v03');run(p.parse_args().results)
