"""Recreate v0.6 figures solely from aggregate public-release CSVs."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

def render(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root=Path(root);o=root/'figures';o.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold'})
    teal='#256B67';gold='#C18A52';gray='#64778A';red='#A14E45'
    f=pd.read_csv(root/'frozen_mean_scores.csv');f=f[f.symbol=='ALL'].pivot(index='date',columns='model',values='log_score_per_execution')
    a=pd.read_csv(root/'timing_ablation.csv')
    fig,ax=plt.subplots(1,2,figsize=(10.1,4.3))
    dates=['Mar '+str(x)[-2:] for x in f.index]
    ax[0].plot(dates,f.cross-f.own,'o-',color=teal,label='vs within-instrument')
    ax[0].plot(dates,f.cross-f.pooled_external,'o-',color=gold,label='vs pooled activity')
    ax[0].axhline(0,color='#555',lw=.9);ax[0].set_ylabel('Gain (nats / execution)');ax[0].set_title('Frozen means | later validation');ax[0].legend(frameon=False,loc='upper right')
    y=a.live_minus_delayed_nats_per_execution.to_numpy()
    e=np.vstack([y-a.conditional_low.to_numpy(),a.conditional_high.to_numpy()-y])
    ax[1].errorbar(a.external_delay_seconds.astype(str),y,yerr=e,fmt='o',capsize=5,color=teal)
    ax[1].set_xlabel('External-history delay (seconds)');ax[1].set_ylabel('Live minus delayed log score');ax[1].axhline(0,color='#555',lw=.9)
    ax[1].set_title('Timing ablation | 5-min block intervals')
    fig.suptitle('Cross-asset predictive timing and generalization',fontsize=15,fontweight='bold',x=.03,ha='left')
    fig.text(.03,.01,'Five calendar days. Block intervals are conditional on those dates; not causal inference.',fontsize=9,color='#555')
    fig.tight_layout(rect=(0,.05,1,.9));fig.savefig(o/'frozen_and_timing.png',dpi=180,bbox_inches='tight');plt.close(fig)
    p=pd.read_csv(root/'distribution_scores.csv');p=p[p.mean_model=='cross'].groupby('distribution').agg({'joint_log_likelihood':'sum','scored_executions':'sum'})
    p['nll']=-p.joint_log_likelihood/p.scored_executions
    modes=['poisson','independent_nb','instrument_gamma','market_gamma'];names=['Poisson','Independent NB2','Instrument gamma','Market gamma']
    c=pd.read_csv(root/'marginal_calibration.csv');fig,ax=plt.subplots(1,2,figsize=(10.1,4.3))
    bars=ax[0].barh(names,[p.loc[m,'nll'] for m in modes],color=[gray,teal,gold,gold]);ax[0].invert_yaxis();ax[0].bar_label(bars,fmt='%.3f',padding=3);ax[0].set_xlim(0,1.82);ax[0].set_xlabel('Negative joint log score (nats/execution)');ax[0].set_title('Same frozen conditional means')
    xx=np.arange(10)/10+.05
    for m,col,lbl in [('poisson',gray,'Poisson'),('independent_nb',teal,'Independent NB2')]:
        h=c[c.distribution==m][[f'pit_bin_{i}' for i in range(10)]].sum().to_numpy();h=h/h.sum()
        ax[1].plot(xx,h,'o-',color=col,label=lbl)
    ax[1].axhline(.1,color='#555',ls='--',lw=1,label='Uniform reference')
    ax[1].set_xlabel('Randomized PIT decile');ax[1].set_ylabel('Observed fraction');ax[1].set_title('Marginal probability calibration');ax[1].set_xlim(0,1);ax[1].legend(frameon=False,fontsize=9)
    fig.suptitle('Distributional modeling: complexity versus calibration',fontsize=15,fontweight='bold',x=.03,ha='left')
    fig.text(.03,.01,'Fit dispersion March 10–11; assess March 12–14. Independent NB2 wins; dependence remains misspecified.',fontsize=9,color='#555')
    fig.tight_layout(rect=(0,.05,1,.9));fig.savefig(o/'distribution_and_pit.png',dpi=180,bbox_inches='tight');plt.close(fig)
    d=pd.read_csv(root/'direction_contrasts.csv');x=d.cross_log_loss_reduction.to_numpy();err=np.vstack([x-d.conditional_low.to_numpy(),d.conditional_high.to_numpy()-x])
    fig,ax=plt.subplots(1,2,figsize=(9.8,3.4),gridspec_kw={'width_ratios':[1,1.15]})
    ax[0].barh(['Book only'],[x[0]],color=teal);ax[0].set_xlim(0,.046);ax[0].set_xlabel('Log-loss reduction / decision');ax[0].set_title('Versus simple baseline')
    ax[0].errorbar([x[0]],[0],xerr=err[:,[0]],fmt='none',ecolor='#222',capsize=4)
    ax[1].errorbar(x[1:],[0,1],xerr=err[:,1:],fmt='o',color=teal,capsize=5);ax[1].set_yticks([0,1],['Own-flow','Pooled activity']);ax[1].invert_yaxis();ax[1].axvline(0,color='#555',lw=.8);ax[1].set_xlim(-.0002,.0038);ax[1].set_xlabel('Log-loss reduction / decision');ax[1].set_title('Incremental signal vs stronger models')
    fig.suptitle('Exploratory next-midpoint classification',fontsize=15,fontweight='bold',x=.03,ha='left')
    fig.text(.03,.015,'547,080 decisions across 3 dates; no trades, returns or execution-profit claim.',fontsize=9,color='#555')
    fig.tight_layout(rect=(0,.06,1,.88));fig.savefig(o/'direction.png',dpi=180,bbox_inches='tight');plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v06');render(p.parse_args().results)
