"""Render the README figure from the public daily log likelihoods."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

root = Path(__file__).resolve().parent
with (root/'tables/likelihoods.csv').open() as f:
    values = list(csv.DictReader(f))
dates = sorted({r['date'] for r in values})
fig, panels = plt.subplots(1, 2, figsize=(11.6, 4.3))
fig.subplots_adjust(left=.075, right=.978, bottom=.20, top=.74, wspace=.22)
navy, teal, rust, grey = '#142f43', '#00756b', '#bc452a', '#526b79'
fig.text(.019, .905, 'Which changes held up across dates?', size=17, weight='bold', color=navy)
fig.text(.019, .829, 'Daily reduction in joint log loss on Nasdaq   /   Positive values favor the first model', size=11, color=grey)
for ax, candidate, baseline, title in [
    (panels[0], 'cross_nb2','cross_geometric','NB2 vs. geometric'),
    (panels[1], 'cross_poisson','pooled_external_poisson','Directed vs. pooled, Poisson')]:
    deltas = []
    for day in dates:
        a,b = (sum(float(r[k]) for r in values if r['date']==day) for k in [candidate,baseline])
        deltas.append(100*(1-a/b))
    ax.set_title(title, loc='left', weight='bold', size=12, pad=9, color=navy)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color='#dfE8e9',linewidth=.7)
    ax.bar(range(10),deltas,color=[teal if v>=0 else rust for v in deltas],width=.66)
    ax.axhline(0,color=grey,lw=.7)
    ax.axvline(4.5,ls='--',lw=.75,color='#9bafb7')
    ax.set_xticks(range(10),[str(int(d[-2:])) for d in dates])
    ax.set_xlim(-.6,9.6)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_: f'{v:g}%'))
    ax.tick_params(length=0,pad=5,labelsize=9,colors=grey)
    for spine in ax.spines.values():spine.set_visible(False)
    for frac,month in [(0.25,'April'),(.75,'June')]:
        ax.text(frac,-.195,month,ha='center',transform=ax.transAxes,color=navy,fontsize=10,weight='bold')
fig.text(.019,.029,'2025    /    AAPL, MSFT, NVDA, QQQ    /    500 ms    /    Each panel uses its own vertical scale.',size=9,color=grey)
fig.savefig(root/'daily.png',dpi=150)
