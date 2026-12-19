"""Optional reproducible result plots, no interactive or live market data."""
def plots(output,summary,contrasts):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    primary=[x for x in summary if x["regime"]=="baseline"]
    x=np.arange(len(primary))
    fig,ax=plt.subplots(figsize=(10,4.7),layout="constrained")
    ax.bar(x-.18,[r["mean_pnl"] for r in primary],.36,label="Net liquidation P&L",color="#8aa6b6")
    ax.bar(x+.18,[r["mean_utility"] for r in primary],.36,label="Risk-adjusted utility",color="#126b60")
    ax.set_xticks(x,[r["policy"].replace("_"," ") for r in primary],rotation=15,ha="right")
    ax.set_ylabel("Mean tick-lot units"); ax.axhline(0,color="#888",lw=.9)
    ax.set_title("Bisque • baseline synthetic market")
    ax.legend(frameon=False); ax.text(.99,.02,"Simulation only",transform=ax.transAxes,ha="right",color="#666")
    fig.savefig(output/"baseline.png",dpi=160); plt.close(fig)
    c=[r for r in contrasts if r["metric"]=="utility"]; y=np.arange(len(c))
    mean=np.array([r["mean_difference"] for r in c])
    lo=np.array([r["ci_low"] for r in c]); hi=np.array([r["ci_high"] for r in c])
    fig,ax=plt.subplots(figsize=(9,4.6),layout="constrained")
    ax.errorbar(mean,y,xerr=[mean-lo,hi-mean],fmt="o",color="#126b60",capsize=4)
    ax.axvline(0,color="#888",lw=1,ls="--"); ax.set_yticks(y,[r["regime"].replace("_"," ") for r in c]); ax.invert_yaxis()
    ax.set_xlabel("Mean utility difference, conditional − pooled DP (tick-lot units)")
    ax.set_title("Sensitivity to market regime • paired 95% bootstrap intervals")
    ax.text(.99,.02,"Synthetic paths only",transform=ax.transAxes,ha="right",color="#666")
    fig.savefig(output/"stress_contrasts.png",dpi=160); plt.close(fig)
