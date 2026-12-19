"""Render aggregate-only development research chart."""
import argparse,csv
from pathlib import Path
import numpy as np

def render(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root=Path(root);dest=root/'figures';dest.mkdir(exist_ok=True)
    with (root/'development_scores.csv').open() as f:rows=list(csv.DictReader(f))
    with (root/'development_contrasts.csv').open() as f:contrast=list(csv.DictReader(f))
    days=sorted({r['date'] for r in rows});symbols=['AAPL','MSFT','NVDA','QQQ']
    lookup={(r['date'],r['symbol'],r['model']):float(r['log_score_per_execution']) for r in rows}
    fig,ax=plt.subplots(1,2,figsize=(10.5,4.5),gridspec_kw={'width_ratios':[1,1.3]})
    cs=[r for r in contrast if r['symbol']=='ALL']
    names={'seasonal':'Seasonal Poisson','own':'Within instrument','pooled_external':'Pooled external'}
    bar=ax[0].barh([names[r['baseline']] for r in cs],[float(r['cross_delta_nats_per_execution']) for r in cs],color='#2B6866')
    ax[0].invert_yaxis();ax[0].bar_label(bar,fmt='%.4f',padding=3);ax[0].set_xlim(0,.265)
    ax[0].set_xlabel('Gain (nats / execution)');ax[0].set_title('Pooled development check',loc='left')
    for j,day in enumerate(days):
        v=[lookup[day,s,'cross']-lookup[day,s,'pooled_external'] for s in symbols]
        ax[1].barh(np.arange(4)+(j-.5)*.34,v,height=.32,label=f'Mar {day[-2:]}',color=['#2B6866','#BE8959'][j])
    ax[1].set_yticks(range(4),symbols);ax[1].invert_yaxis();ax[1].set_xlabel('Gain (nats / execution)');ax[1].set_title('Cross vs pooled external by date',loc='left');ax[1].legend(frameon=False)
    for a in ax:
        a.spines[['top','right']].set_visible(False);a.axvline(0,color='#333333',lw=.7)
    fig.suptitle('Bisque | Cross-instrument count forecasting',x=.04,y=.97,ha='left',fontsize=15,fontweight='bold')
    fig.text(.04,.01,'March 6–7 development checks only. March 10–14 validation and final holdouts remain unopened.',fontsize=9,color='#555')
    fig.tight_layout(rect=(0,.05,1,.9));fig.savefig(dest/'cross_development.png',dpi=180,bbox_inches='tight');plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v05');render(p.parse_args().results)
