"""Independent per-price signed-size audit at 09:35 New York, all days."""
import argparse,datetime as dt,json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import zstandard as zstd
from .mbo_cross_ingest import batch,open_seconds,SYMBOLS,DEVELOPMENT,discover_archives
from .empirical import save_csv

def check(source,symbol,day,root):
    t=open_seconds(day)+300
    stamp=dt.datetime.strptime(day,'%Y%m%d').date().isoformat()+f'T{t//3600:02d}:{t//60%60:02d}:{t%60:02d}.000000000Z'
    levels=defaultdict(int)
    with batch(source) as z,z.open(f'xnas-itch-{day}.mbo.csv.zst') as f,zstd.ZstdDecompressor().stream_reader(f) as stream:
        for chunk in pd.read_csv(stream,usecols=['ts_recv','action','side','price','size'],chunksize=300000):
            sub=chunk.loc[chunk.ts_recv<stamp]
            reset=np.flatnonzero(sub.action.to_numpy()=='R')
            if len(reset):
                levels.clear();sub=sub.iloc[reset[-1]+1:]
            sub=sub[sub.action.isin(['A','C'])].copy()
            if len(sub):
                sub['px']=np.rint(sub.price*1e9).astype(np.int64)
                sub['dq']=np.where(sub.action=='A',sub['size'],-sub['size'])
                for k,v in sub.groupby(['side','px'])['dq'].sum().items():levels[k]+=int(v)
            if len(chunk) and chunk.ts_recv.iloc[-1]>=stamp:break
    if any(v<0 for v in levels.values()):raise ValueError('negative independent depth')
    bid=max(p for (side,p),v in levels.items() if side=='B' and v>0)
    ask=min(p for (side,p),v in levels.items() if side=='A' and v>0)
    top=[bid,ask,levels[('B',bid)],levels[('A',ask)]]
    g=np.loadtxt(Path(root)/f'{symbol}_{day}.grid.csv',delimiter=',',skiprows=1,dtype=np.int64,max_rows=1)
    if g[0]!=t*10**9 or list(g[1:5])!=top:raise ValueError(f'independent audit mismatch {symbol} {day}')
    print('independent audit',symbol,day,'MATCH',flush=True)
    return {'symbol':symbol,'date':day,'checkpoint_utc':stamp,'all_four_fields_match':True}

if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--sources');g.add_argument('--batch-dir');p.add_argument('--dates',nargs='+',default=DEVELOPMENT);p.add_argument('--data',required=True);p.add_argument('--output',required=True);p.add_argument('--workers',type=int,default=4)
    a=p.parse_args();s=json.loads(Path(a.sources).read_text()) if a.sources else discover_archives(a.batch_dir)
    jobs=[(s[x],x,d,a.data) for d in a.dates for x in SYMBOLS]
    with ThreadPoolExecutor(max_workers=a.workers) as ex:rows=list(ex.map(lambda j:check(*j),jobs))
    save_csv(Path(a.output),rows)
