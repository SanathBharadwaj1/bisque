"""Check the ten-session study from daily aggregates. Standard Python 3.10+, no data access."""
from pathlib import Path
import hashlib,json,math
ROOT=Path(__file__).resolve().parent
SYMS=('AAPL','MSFT','NVDA','QQQ')
DATES=['202504%02d'%i for i in range(7,12)]+['202506%02d'%i for i in range(2,7)]
def require(ok,reason):
    if not ok: raise ValueError(reason)
def same(x,y):
    require(math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-10),str((x,y)))
def read(n):return json.loads((ROOT/n).read_text())
def verify(obj,inventory,verbose=True):
    c=obj['original_protocol'];a=obj['apple_extension'];data=c['daily']
    require(list(data)==DATES,'date mismatch')
    require([d['date'] for d in a['daily']]==DATES,'Apple dates')
    require(all(set(r)==set(SYMS) for r in data.values()),'missing ticker')
    require(len(inventory)==90==len({(q['symbol'],q['date']) for q in inventory})==len({q['member_sha256'] for q in inventory}),'not 90 distinct files')
    fresh=[q for q in inventory if q['date'] in DATES]
    receipt=obj['receipt']
    require(len(fresh)==receipt['unique_members']==receipt['book_checks']==40,'incomplete receipt')
    require(sum(v['raw_rows'] for v in fresh)==receipt['raw_records'],'messages')
    require(sum(v['executions'] for v in fresh)==receipt['full_day_executions'],'full-day executions')
    require(sum(v['executions'] for v in inventory if v not in fresh)==9360712,'historical executions')
    require(sum(v['raw_rows'] for v in inventory if v not in fresh)==710370053,'historical messages')
    for v in fresh:
        d,s=v['date'],v['symbol']
        require(v['scored']==data[d][s]['marks'] and v['scored']<=v['executions']<=v['raw_rows'],'marks')
        for k,q in c['data_checks'][d][s].items(): require(q==v[k],'source '+k)
    pairs=[('cross_nb2',k) for k in ('cross_poisson','cross_geometric','pooled_external_nb2','own_nb2','seasonal_nb2')]+[('cross_poisson','pooled_external_poisson')]
    modes={m+'_'+k for m in ['seasonal','own','pooled_external','cross'] for k in ['poisson','geometric','nb2']}
    for block,days,apple in [('april',DATES[:5],a['weeks'][0]),('june',DATES[5:],a['weeks'][1]),('combined',DATES,a['overall'])]:
        summary=c[block]
        def count(ds,syms):return sum(data[d][s]['marks'] for d in ds for s in syms)
        def ll(k,ds,syms):return math.fsum(data[d][s]['log_likelihood'][k] for d in ds for s in syms)
        n=count(days,SYMS)
        require(n==summary['marks'],'scored total')
        if verbose: print(f'{block:9s} | {n:,} visible executions')
        require(set(summary['loss_per_mark'])==modes,'model coverage')
        for k in modes:same(-ll(k,days,SYMS)/n,summary['loss_per_mark'][k])
        for x,y in pairs:
            t=summary['contrasts'][x+'_vs_'+y]
            def gain(ds,syms):return (ll(x,ds,syms)-ll(y,ds,syms))/count(ds,syms)
            delta=gain(days,SYMS); pct=100*(1-ll(x,days,SYMS)/ll(y,days,SYMS))
            same(delta,t['nats_per_mark']);same(pct,t['reduction_percent'])
            per=[gain([d],SYMS) for d in days];same(sum(per)/len(days),t['equal_date'])
            wins=sum(v>0 for v in per);require(wins==t['dates_won'],'wins')
            for s in SYMS:
                same(gain(days,[s]),t['by_target'][s])
                same(gain(days,[a for a in SYMS if a!=s]),t['omit_target'][s])
            if verbose:print(f'  {x:15s} vs {y:25s} {pct:+9.4f}%   {wins}/{len(days)} dates')
        b=summary['apple_bursts']
        require(b['overall']['executions']==count(days,['AAPL']),'Apple burst denominator')
        for k,stats in b['overall']['models'].items():
            for key in ('false_positives','misses','alerts'):
                require(stats[key]==sum(b[d]['models'][k][key] for d in days),'binary errors')
            for key in ('brier','log_loss','predicted'):
                same(stats[key],sum(b[d]['models'][k][key]*b[d]['bins'] for d in days)/b['overall']['bins'])
            same(stats['cost_per_1000'],1000*(stats['false_positives']+4*stats['misses'])/b['overall']['bins'])
        rows=[q for q in a['daily'] if q['date'] in days];n=sum(v['marks'] for v in rows)
        require(n==apple['marks'] and apple['bins']==45600*len(days) and all(max(q['train'])<'20250407' for q in rows),'Apple window')
        for key,val in apple['loss'].items():same(-math.fsum(v['ll'][key] for v in rows)/n,val)
        for key,stats in apple['burst'].items():
            same(stats['brier'],sum(v['burst'][key]['sq'] for v in rows)/apple['bins'])
            for ratio in [1,4,9]:
                dec=[v['burst'][key]['decisions'][str(ratio)] for v in rows]
                same(stats['cost_per_1000'][str(ratio)],1000*sum(v['fp']+ratio*v['fn'] for v in dec)/apple['bins'])
        if verbose: print('  Apple book vs intensity %+.4f%%' % (100*(1-apple['loss']['gate_full']/apple['loss']['gate_intensity'])))
    if verbose: print('PASS | 90 unique instrument-days. Percentages use summed log likelihoods. Block intervals need the raw replay.')
if __name__=='__main__':
    for line in (ROOT.parent/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1)
        require(hashlib.sha256((ROOT.parent/n).read_bytes()).hexdigest()==h,'package digest '+n)
    verify(read('results.json'),read('inventory.json'))
