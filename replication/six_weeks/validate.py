"""Private evaluation overlay for Bisque revision 9c1eb9a. No downloads."""
from datetime import datetime, timedelta
from pathlib import Path
import argparse, csv, hashlib, json, platform, subprocess as sp, sys
import numpy as np
import scipy

HERE=Path(__file__).resolve().parent
WEEKS=('20250714','20250811','20250908','20251013','20251110','20251208')
DEV=('20250407','20250602')
SYMS=('AAPL','MSFT','NVDA','QQQ')
def days(week):
    start=datetime.strptime(week,'%Y%m%d')
    return [(start+timedelta(days=i)).strftime('%Y%m%d') for i in range(5)]

def require(ok,msg):
    if not ok: raise ValueError(msg)

def save(path,obj):
    with path.open('x') as fh: json.dump(obj,fh,indent=2,allow_nan=False)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest(root):
    files=['bisque/'+p.name for p in sorted((root/'bisque').glob('*.py'))]
    files+=['cpp/replay_buffered.cpp','cpp/mbo_replay_v05.cpp','replication/calibrate.py',
            'replication/attribution.py','results/v05/development_models.json',
            'results/v06/gamma_calibration.json']
    return dict(revision='9c1eb9a54e657441b257aafb41141501c91a6028',
        dates=[d for w in WEEKS for d in days(w)],symbols=SYMS,primary_half_life_s=300,prior=100,
        baseline={p:digest(root/p) for p in files},
        overlay={p:digest(HERE/p) for p in ('validate.py','test_validate.py','session_check.cpp','NEXT_TEST.md')},
        python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
        compiler=sp.check_output(['c++','--version'],text=True).splitlines()[0])

def replay_checked(root,inputs,output,weeks):
    from bisque.mbo_cross_ingest import replay,open_seconds
    from bisque.mbo_cross_audit import check
    grid=output/'grid'
    grid.mkdir()
    for path,name in [(root/'cpp/replay_buffered.cpp','engine'),(HERE/'session_check.cpp','checker')]:
        sp.run(['c++','-std=c++20','-O3',str(path),'-o',str(output/name)],check=True)
    seen=set()
    for w in weeks:
        for d in days(w):
            iso=datetime.strptime(d,'%Y%m%d').date().isoformat()
            for s in SYMS:
                src=inputs/datetime.strptime(w,'%Y%m%d').date().isoformat()/s
                cond=json.loads((src/'condition.json').read_text())
                require([t['condition'] for t in cond if t['date']==iso]==['available'],'availability '+d+s)
                source={'directory':str(src)}
                meta=replay(source,s,d,grid,output/'engine')
                require(meta['member_sha256'] not in seen,'duplicate tape')
                seen.add(meta['member_sha256'])
                require(meta['clamped_receive_timestamps']==meta['regular_invalid_or_crossed_groups']==0,'clock/book')
                check(source,s,d,grid)
                raw=src/f'xnas-itch-{d}.mbo.csv.zst'
                with sp.Popen(['zstd','-dc',str(raw)],stdout=sp.PIPE) as z:
                    buf=sp.check_output([str(output/'checker'),s,iso,str(open_seconds(d))],stdin=z.stdout)
                    require(z.wait()==0,'decompression')
                totals,data=buf.split(b'\n',1)
                n,v,flagged,scored,bad=map(int,totals.split())
                require((n,v)==(meta['raw_rows'],meta['executions']) and bad==0,'fill audit')
                direct=np.fromstring(data,dtype=np.int64,sep=' ').reshape(234000,2)
                reference=np.zeros_like(direct)
                r=np.loadtxt(grid/f'{s}_{d}.counts.csv',skiprows=1,delimiter=',',dtype=np.int64,usecols=[0,5,6])
                reference[r[:,0]]=r[:,1:]
                require(np.array_equal(direct,reference),'100 ms counts')
                with (output/'audit.jsonl').open('a') as f:
                    print(json.dumps(dict(day=d,symbol=s,flags=flagged,scored=scored,metadata=meta)),file=f)
    return grid

def summarize(rows,weeks):
    require([r['date'] for r in rows]==[d for w in weeks for d in days(w)],'missing or reordered dates')
    require(all(r['fills']>0 and np.isfinite(r['delta']) for r in rows),'invalid row')
    def gain(sel):
        return sum(x['delta'] for x in sel)/sum(x['fills'] for x in sel)
    g=gain(rows)
    weekly={w:gain([x for x in rows if x['date'] in days(w)]) for w in weeks}
    omitted={w:gain([x for x in rows if x['date'] not in days(w)]) for w in weeks}
    consistent=g>0 and min(omitted.values())>0 and sum(v>0 for v in weekly.values())>=5
    return dict(gain_nats_per_fill=g,days_won=sum(x['delta']>0 for x in rows),
                weekly=weekly,leave_one_week_out=omitted,
                consistency_rule=bool(consistent) if weeks==WEEKS else None)

def score(root,grid,weeks,matched):
    from bisque.cross_hawkes import load_day,BURN
    from bisque.cross_validation import frozen_models
    from bisque.calibration import adapt
    from bisque.mbo_cross_ingest import open_seconds,SYMBOLS
    from replication.calibrate import scores, diagnostics, SEED
    from replication.attribution import split
    require(tuple(SYMBOLS)==SYMS and BURN==240,'wrong model order')
    c=json.loads((root/'results/v06/gamma_calibration.json').read_text())
    models=frozen_models(root/'results/v05/development_models.json',c['frozen_mean_sha256'])
    models={k:models[k] for k in ('cross','own','pooled_external')}
    models['matched']=matched
    daily=[]
    for w in weeks:
        for d in days(w):
            for s in SYMS:
                m=json.loads((grid/f'{s}_{d}.diag.json').read_text())
                require(m['session_open_utc_seconds']==open_seconds(d),'incorrect UTC open')
            y=load_day(grid,d).counts
            obs=y[BURN:]
            require(obs.shape==(46560,8),'incomplete date')
            marks=obs.reshape(-1,4,2).sum(axis=(0,2))
            require(min(marks)>0,'empty symbol')
            base={k:v.predict(y) for k,v in models.items()}
            u=np.random.default_rng(SEED+int(d)).random(obs.shape)
            record=dict(date=d,fills=int(marks.sum()),marks=marks.tolist(),scores={},pit=[],split={})
            original={}
            for h in (0,60,300,900):
                preds={k:(adapt(y,v,h,100.) if h else v)[BURN:] for k,v in base.items()}
                totals={}
                for k,mu in preds.items():
                    shape=None if k=='matched' else np.array(c['shapes'][k]['independent_nb'])
                    for law,ll in scores(obs,mu,shape).items():
                        totals[k+'_'+law]=ll.reshape(-1,4,2).sum(axis=(0,2)).tolist()
                    if shape is not None and h in (0,300):
                        logzero=-shape*np.log1p(mu/shape)
                        gate=np.where(obs>0,np.log(-np.expm1(logzero)),logzero)
                        if h==0:
                            original[k]=gate
                        else:
                            increment=(gate-original[k]).reshape(-1,4,2).sum(axis=(0,2))
                            fixed=np.asarray(record['scores'][0][k+'_nb2'])
                            hybrid=fixed+increment
                            require(np.isfinite(hybrid).all(),'two-part likelihood')
                            totals[k+'_activity_only']=hybrid.tolist()
                    if k=='cross' and h in (0,300):
                        for j in range(8):
                            ix=slice(j,j+1)
                            for r in diagnostics(d,obs[:,ix],mu[:,ix],shape[ix],h,u[:,ix]):
                                if r['law']=='nb2':record['pit'].append(dict(r,stream=j))
                record['scores'][h]=totals
                parts=np.sum([split(obs[:,i],preds['cross'][:,i],preds['matched'][:,i])
                              for i in range(8)],axis=0)
                require(abs(parts.sum()-sum(totals['cross_poisson'])+sum(totals['matched_poisson']))<1e-6,'split')
                record['split'][h]=parts.tolist()
            ll=record['scores']
            record['delta']=sum(ll[300]['cross_nb2'])-sum(ll[0]['cross_nb2'])
            daily.append(record)
    return daily

def secondary(rows,weeks):
    output={}
    for w in [*weeks,'all']:
        sel=[r for r in rows if w=='all' or r['date'] in days(w)]
        marks=np.array([r['marks'] for r in sel])
        out={}
        for h in (0,60,300,900):
            losses={}
            for k in sel[0]['scores'][h]:
                a=-np.array([r['scores'][h][k] for r in sel])
                losses[k]=dict(fills=float(a.sum()/marks.sum()),dates=float((a.sum(1)/marks.sum(1)).mean()),
                               symbols=float((a.sum(0)/marks.sum(0)).mean()))
            out[h]=dict(losses=losses,volume_timing=(np.sum([r['split'][h] for r in sel],axis=0)/marks.sum()).tolist())
            if h in (0,300):
                out[h]['streams']=[]
                for j in range(8):
                    pit=[p for r in sel for p in r['pit'] if p['seconds']==h and p['stream']==j]
                    n=sum(p['bins'] for p in pit)
                    require(n==len(sel)*46560,'stream coverage')
                    out[h]['streams'].append(dict(symbol=SYMS[j//2],side=['bid','ask'][j%2],
                        observed_zero=sum(p['zeros'] for p in pit)/n,expected_zero=sum(p['expected_zeros'] for p in pit)/n,
                        pit=[sum(p['d%d'%i] for p in pit)/n for i in range(10)]))
        output[w]=out
    return output

def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('mode',choices=['prepare','fixture','evaluate'])
    parser.add_argument('out',type=Path)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--march',type=Path)
    parser.add_argument('--lock',type=Path)
    args=parser.parse_args()
    root=args.repo.resolve()
    sys.path.insert(0,str(root))
    from replication.calibrate import refit
    from bisque.cross_validation import frozen_models
    lock=manifest(root)
    if args.mode=='prepare':
        save(args.out,lock)
        return
    require(args.march and args.input,'supply --march and --input')
    out=args.out.resolve()
    require(not out.is_relative_to(root),'use private folder outside repo')
    if args.mode=='evaluate':
        require(args.lock and json.loads(args.lock.read_text())==json.loads(json.dumps(lock)), 'manifest mismatch')
    out.mkdir(mode=0o700,exist_ok=False,parents=True)
    save(out/'manifest.json',lock)
    c=json.loads((root/'results/v06/gamma_calibration.json').read_text())
    control=frozen_models(root/'results/v05/development_models.json',c['frozen_mean_sha256'])['pooled_external']
    matched=refit(args.march,control)
    weeks=DEV if args.mode=='fixture' else WEEKS
    grid=args.input if weeks==DEV else replay_checked(root,args.input,out,weeks)
    rows=score(root,grid,weeks,matched)
    if weeks==DEV:
        with (root/'replication/tables/likelihoods.csv').open() as f:
            old={(r['date'],r['symbol']):r for r in csv.DictReader(f)}
        for r in rows:
            for j,s in enumerate(SYMS):
                ref=old[r['date'],s]
                require(int(ref['marks'])==r['marks'][j],'fill count')
                for k,v in r['scores'][0].items():
                    if k!='matched_poisson':require(abs(float(ref[k])-v[j])<1e-6,'fixture likelihood')
    result=dict(mode=args.mode,primary=summarize(rows,weeks),secondary=secondary(rows,weeks),daily=rows)
    for k in ['own','pooled_external','cross']:
        for h in [0,300]:
            contrast=[]
            for row in rows:
                a=sum(row['scores'][300][k+'_activity_only'])
                b=sum(row['scores'][h][k+'_nb2'])
                contrast.append(dict(date=row['date'],fills=row['fills'],delta=a-b))
            stats=summarize(contrast,weeks)
            stats.pop('consistency_rule')
            result.setdefault('exploratory',{})[k+'_vs_'+str(h)]=stats
    save(out/'report.json',result)
    print('Completed',args.mode,len(rows),'dates')
if __name__=='__main__':run()
