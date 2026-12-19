"""Regenerate v0.3 aggregate charts from saved CSVs (no raw data needed)."""
import argparse,csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def read(p):return list(csv.DictReader(p.open()))
def run(root):
    root=Path(root);out=root/'figures';out.mkdir(exist_ok=True)
    p=read(root/'historical/metrics.csv');m=read(root/'exploratory_multiscale/metrics.csv')
    names=[x['session'].split('_')[0] for x in p if x['model']=='full']
    def vals(rows,mode,key):return np.array([float(x[key]) for x in rows if x['model']==mode])
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                        'axes.titleweight':'bold','text.color':'#172a38','axes.labelcolor':'#172a38'})
    x=np.arange(len(names));width=.25
    fig,ax=plt.subplots(figsize=(9,4.6),layout='constrained')
    full=vals(p,'full','test_log_score_per_event')
    for j,(mode,label,c) in enumerate([('poisson','Stationary Poisson','#a3b2ba'),('diagonal','Independent Hawkes','#47758a'),('activity','Shared activity','#b38148')]):
        ax.bar(x+(j-1)*width,full-vals(p,mode,'test_log_score_per_event'),width,label=label,color=c)
    ax.set_xticks(x,names);ax.set_ylabel('Full minus baseline · nats/event');ax.set_title('Mutual excitation improves the held-out count score',loc='left')
    ax.legend(frameon=False,ncols=3,loc='upper center');ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    fig.savefig(out/'primary_contrasts.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4.6),layout='constrained')
    a=vals(p,'full','total_resid_acf1');b=vals(m,'multiscale_full','resid_acf1')
    ax.bar(x-.18,a,.36,label='Single kernel (primary)',color='#8099a6');ax.bar(x+.18,b,.36,label='Multiscale (exploratory)',color='#1e6f6b')
    ax.axhline(0,color='black',lw=.75);ax.set_xticks(x,names);ax.set_ylabel('Lag-1 autocorrelation of 1 s count residuals');ax.set_title('Multiscale history reduces residual serial dependence',loc='left')
    ax.legend(frameon=False);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    fig.savefig(out/'residual_autocorrelation.png',dpi=180);plt.close(fig)
    params=read(root/'exploratory_multiscale/parameters.csv');sel=[r for r in params if r['session'].startswith('AAPL_') and r['model']=='multiscale_full']
    marks=['add_bid','add_ask','cancel_bid','cancel_ask','execute_bid','execute_ask','other'];nice=['Add bid','Add ask','Cancel bid','Cancel ask','Exec bid','Exec ask','Other']
    taus=sorted({float(r['tau_seconds']) for r in sel});A=np.zeros((len(taus),7,7))
    for row in sel:A[taus.index(float(row['tau_seconds'])),marks.index(row['target']),marks.index(row['source'])]=float(row['branching_mass'])
    fig,axs=plt.subplots(2,2,figsize=(10.8,8.5),layout='constrained');vmax=A.max()
    for k,(ax,t) in enumerate(zip(axs.flat,taus)):
        im=ax.imshow(A[k],cmap='Blues',vmin=0,vmax=vmax);ax.set_title(f'τ = {t:g} s',loc='left')
        ax.set_xticks(range(7),nice,rotation=40,ha='right');ax.set_yticks(range(7),nice);ax.set_xlabel('Source mark');ax.set_ylabel('Target mark')
    fig.colorbar(im,ax=axs.ravel().tolist(),label='Integrated branching mass',shrink=.8)
    fig.suptitle('AAPL exploratory multiscale excitation matrices',fontweight='bold',fontsize=13)
    fig.savefig(out/'aapl_excitation_multiscale.png',dpi=170);plt.close(fig)
    r=read(root/'synthetic/parameters.csv');fig,ax=plt.subplots(figsize=(6.2,5.1),layout='constrained')
    for kind,c in [('continuous','#285c77'),('discrete','#b38148')]:
        g=[x for x in r if x['kind']==kind]
        ax.scatter([float(x['true_alpha']) for x in g],[float(x['fit_alpha']) for x in g],alpha=.7,label=kind.capitalize(),color=c)
    ax.plot([0,.36],[0,.36],ls='--',color='#657681');ax.set(xlim=(0,.36),ylim=(0,.36),xlabel='True branching mass',ylabel='Estimated branching mass');ax.set_title('Recovery on independent synthetic mechanisms',loc='left')
    ax.legend(frameon=False);ax.grid(alpha=.15)
    fig.savefig(out/'synthetic_recovery.png',dpi=180);plt.close(fig)
    # Sensitivity of the matched full model contrast, not raw score across bins.
    fig,ax=plt.subplots(figsize=(7.7,4.3),layout='constrained');bins=[1,10,50]
    for mode,c in [('activity','#b38148'),('diagonal','#47758a')]:
        dd=[]
        for b in bins:
            rr=p if b==10 else read(root/f'sensitivity_{b}ms/metrics.csv')
            g=[r for r in rr if r['session'].startswith('AAPL_')]
            f=next(float(r['test_log_score_per_event']) for r in g if r['model']=='full')
            base=next(float(r['test_log_score_per_event']) for r in g if r['model']==mode);dd.append(f-base)
        ax.plot(bins,dd,'o-',color=c,label=mode.capitalize(),lw=2)
    ax.set_xscale('log');ax.set_xticks(bins,[str(b) for b in bins]);ax.set_xlabel('Bin width (ms, log scale)');ax.set_ylabel('Full minus baseline · nats/event');ax.set_title('AAPL bin-resolution sensitivity',loc='left');ax.legend(frameon=False);ax.grid(alpha=.18)
    fig.savefig(out/'bin_sensitivity.png',dpi=180);plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v03');run(p.parse_args().results)
