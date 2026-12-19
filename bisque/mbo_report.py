"""Generate v0.4 publication figures using only safe aggregate results."""
import argparse,csv
from pathlib import Path
import numpy as np

def rows(path):
    with path.open() as f:return list(csv.DictReader(f))

def generate(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold'})
    root=Path(root);dest=root/'figures';dest.mkdir(exist_ok=True)
    forecasts=rows(root/'forecast_test.csv');days=sorted({x['date'] for x in forecasts})
    lookup={(r['date'],r['model']):float(r['log_score_per_event']) for r in forecasts}
    fig,ax=plt.subplots(1,2,figsize=(10.5,4.3),gridspec_kw={'width_ratios':[1,1.35]})
    contrasts=rows(root/'forecast_contrasts.csv')
    names={'poisson':'Poisson','single':'Single-scale','activity':'Shared activity','diagonal':'Independent'}
    bar=ax[0].barh([names[x['baseline']] for x in contrasts],[float(x['weighted_delta']) for x in contrasts],color='#296765')
    ax[0].invert_yaxis();ax[0].bar_label(bar,fmt='%.4f',padding=4);ax[0].set_xlim(0,.355)
    ax[0].set_xlabel('Gain (nats / scored mark)');ax[0].set_title('All five holdout days pooled',loc='left')
    for b,c in [('activity','#296765'),('diagonal','#B56F44')]:
        ax[1].plot([d[-2:]+' Feb' for d in days],[lookup[d,'full']-lookup[d,b] for d in days],marker='o',label=names[b],color=c)
    ax[1].axhline(0,color='#888',lw=1);ax[1].set_ylabel('Full model gain (nats / mark)');ax[1].set_title('Daily gains vs strong baselines',loc='left');ax[1].legend(frameon=False);ax[1].set_ylim(bottom=0)
    fig.suptitle('Bisque | Later-date count forecasting',x=.04,ha='left',fontsize=15,fontweight='bold')
    fig.tight_layout(rect=(0,0,1,.91));fig.savefig(dest/'forecast.png',dpi=180,bbox_inches='tight');plt.close(fig)
    control=[r for r in rows(root/'control_test.csv') if r['latency_ms']=='5' and float(r['fee_ticks'])==.05]
    explore=rows(root/'exploratory_mandate'/'mandate_metrics.csv')
    fig,axs=plt.subplots(1,2,figsize=(11,4.6),sharex=True)
    for ax,pol,rr,title in [
        (axs[0],['symmetric','inventory_skew','pooled','book','raw','hawkes','abstain'],control,'Frozen primary policy'),
        (axs[1],['pooled','book','raw','hawkes','forced_skew'],explore,'Exploratory | mandatory one-side quote')]:
        data=[np.mean([float(r['mean_utility_ticks']) for r in rr if r['policy']==p]) for p in pol]
        names2={'inventory_skew':'Inventory skew','forced_skew':'Forced skew','symmetric':'Symmetric','pooled':'Pooled DP','book':'Book DP','raw':'Raw flow DP','hawkes':'Hawkes DP','abstain':'Abstain'}
        bars=ax.barh([names2[p] for p in pol],data,color=['#296765' if p=='hawkes' else '#9CA8AB' for p in pol]);ax.invert_yaxis();ax.axvline(0,color='#444',lw=.8);ax.set_xlim(-3.9,.75);ax.set_title(title,loc='left',fontsize=11);ax.bar_label(bars,labels=[f'{v:.2f}' for v in data],padding=3,fontsize=9);ax.set_xlabel('Mean 60 s penalized utility (cent units)')
    fig.suptitle('Predictability is not execution profitability',x=.04,ha='left',fontsize=15,fontweight='bold')
    fig.text(.04,.015,'Hypothetical one-share shadow outcomes; not realized P&L. Exploratory panel reuses the same dates.',fontsize=9,color='#555')
    fig.tight_layout(rect=(0,.05,1,.9));fig.savefig(dest/'control.png',dpi=180,bbox_inches='tight');plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v04');generate(p.parse_args().results)
