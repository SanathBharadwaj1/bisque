"""Validate paired executions against F rows alone. Only reads authorized local data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import subprocess as sp, numpy as np, json, sys
DAYS=['2025040'+str(i) for i in range(7,10)]+['20250410','20250411']+['2025060'+str(i) for i in range(2,7)]
SYMS=['AAPL','MSFT','NVDA','QQQ']
HERE=Path(__file__).resolve().parent
def check(x,msg):
    if not x:raise ValueError(msg)
def call(job):
    tape,grid,s,d,exe=job
    week='2025-04-07' if d[5]=='4' else '2025-06-02'
    iso=f'{d[:4]}-{d[4:6]}-{d[6:]}'
    p=tape/week/s/f'xnas-itch-{d}.mbo.csv.zst'
    q=grid/(s+'_'+d)
    diag=json.loads(q.with_suffix('.diag.json').read_text())
    with sp.Popen(['zstd','-dc',str(p.resolve())],stdout=sp.PIPE) as z:
        output=sp.check_output([str(exe),s,iso],stdin=z.stdout)
        check(z.wait()==0,'zstd')
    line,a=output.split(b'\n',1)
    n,v,flagged,scored,bad=map(int,line.split())
    check((n,v)==(diag['raw_rows'],diag['executions']),'daily total')
    direct=np.fromstring(a,dtype=np.int64,sep=' ').reshape(234000,2)
    ref=np.zeros_like(direct)
    r=np.loadtxt(q.with_suffix('.counts.csv'),skiprows=1,delimiter=',',dtype=np.int64,usecols=[0,5,6])
    ref[r[:,0]]=r[:,1:]
    check(np.array_equal(direct,ref),f'counts disagree for {s} {d}')
    print('Matched',s,d,flush=True)
    return dict(symbol=s,date=d,messages=n,full_day=v,flagged_full_day=flagged,scored=scored,flagged_scored=bad)
def compile_one(exe):
    sp.run(['c++','-std=c++20','-O3',str(HERE/'direct.cpp'),'-o',str(exe)],check=True)
if __name__=='__main__':
    import tempfile
    tape,grid,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
    with tempfile.TemporaryDirectory() as t,ThreadPoolExecutor(3) as pool:
        exe=Path(t)/'direct'
        compile_one(exe)
        result=list(pool.map(call,[(tape,grid,s,d,exe) for d in DAYS for s in SYMS]))
        with out.open('x') as f: json.dump(result,f,indent=2)
