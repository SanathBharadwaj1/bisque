"""Independent aggregate price-level reconstruction at fixed checkpoints.
No order-ID logic or C++ code reused. A/C are the only XNAS book mutations;
for each checkpoint independently sum signed displayed size by side/price.
"""
import argparse,json,zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import zstandard as zstd
from .mbo import TRAIN,VALID,TEST
from .empirical import save_csv

CHECKPOINTS=('14:35:00.000000000','17:00:00.000000000','20:54:59.500000000')

def audit(archive,days,root):
    out=[]
    with zipfile.ZipFile(archive) as z:
        for day in days:
            ymd=f'{day[:4]}-{day[4:6]}-{day[-2:]}'
            stamps=[ymd+'T'+t+'Z' for t in CHECKPOINTS]
            state=[defaultdict(int) for _ in stamps]
            with z.open(f'xnas-itch-{day}.mbo.csv.zst') as f,zstd.ZstdDecompressor().stream_reader(f) as stream:
                for chunk in pd.read_csv(stream,usecols=['ts_recv','action','side','price','size'],chunksize=300000):
                    sub=chunk[chunk.action.isin(['A','C']) & (chunk.ts_recv<stamps[-1])].copy()
                    if sub.empty:continue
                    sub['px']=np.rint(sub.price*1e9).astype(np.int64)
                    sub['dq']=np.where(sub.action=='A',sub['size'],-sub['size'])
                    for i,stamp in enumerate(stamps):
                        a=sub[sub.ts_recv<stamp].groupby(['side','px'])['dq'].sum()
                        for k,v in a.items():state[i][k]+=int(v)
            grid=np.loadtxt(Path(root)/f'{day}.grid.csv',skiprows=1,delimiter=',',dtype=np.int64)
            for t,depth in zip(CHECKPOINTS,state):
                if any(v<0 for v in depth.values()):raise ValueError('independent negative price level')
                bid=max(p for (s,p),v in depth.items() if s=='B' and v>0)
                ask=min(p for (s,p),v in depth.items() if s=='A' and v>0)
                # exact integer nanoseconds
                clock=(int(t[:2])*3600+int(t[3:5])*60+int(t[6:8]))*10**9+int(t[9:])
                idx=np.searchsorted(grid[:,0],clock)
                if idx==len(grid) or grid[idx,0]!=clock:raise ValueError('checkpoint not on grid')
                if [bid,ask,depth['B',bid],depth['A',ask]]!=grid[idx,1:5].tolist():raise ValueError(f'independent BBO mismatch {day} {t}')
                out.append({'date':day,'checkpoint_utc':t,'matched':True,'all_four_fields':True})
            print(day,'3 independent book checkpoints match',flush=True)
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--dates',nargs='+',required=True)
    p.add_argument('--data',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();save_csv(Path(a.output),audit(a.archive,a.dates,a.data))
