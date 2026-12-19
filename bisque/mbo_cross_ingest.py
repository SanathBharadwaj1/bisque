"""Authorized individual/split batch reader, streaming replay, manifest checks."""
import argparse,bisect,concurrent.futures,datetime as dt,hashlib,io,json,subprocess,zipfile
from contextlib import contextmanager
from pathlib import Path
from zoneinfo import ZoneInfo
import zstandard as zstd
from .mbo import HashReader

SYMBOLS=('AAPL','MSFT','NVDA','QQQ')
DEVELOPMENT=('20250303','20250304','20250305','20250306','20250307')
VALIDATION=('20250310','20250311','20250312','20250313','20250314')
HOLDOUT=('20250407','20250408','20250409','20250410','20250411',
         '20250602','20250603','20250604','20250605','20250606')

class SplitReader(io.RawIOBase):
    """Read a split binary ZIP as one seekable stream, without copying GBs."""
    def __init__(self,paths):
        super().__init__()
        self.paths=[Path(x) for x in paths]
        if not self.paths:raise ValueError('no parts')
        self.files=[p.open('rb') for p in self.paths]
        self.offsets=[0]
        for p in self.paths:self.offsets.append(self.offsets[-1]+p.stat().st_size)
        if any(a==b for a,b in zip(self.offsets,self.offsets[1:])):raise ValueError('empty part')
        self.pos=0
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,offset,whence=0):
        if whence not in (0,1,2):raise ValueError('invalid seek')
        n=offset if whence==0 else (self.pos if whence==1 else self.offsets[-1])+offset
        if n<0:raise ValueError('negative seek')
        self.pos=n;return n
    def read(self,n=-1):
        left=max(0,min(self.offsets[-1]-self.pos,n if n>=0 else self.offsets[-1]-self.pos))
        out=[]
        while left:
            i=bisect.bisect_right(self.offsets,self.pos)-1
            self.files[i].seek(self.pos-self.offsets[i])
            b=self.files[i].read(min(left,self.offsets[i+1]-self.pos))
            if not b:raise EOFError('truncated split part')
            self.pos+=len(b);left-=len(b);out.append(b)
        return b''.join(out)
    def close(self):
        if not self.closed:
            for f in self.files:f.close()
        super().close()

class DirectoryBatch:
    def __init__(self,root):self.root=Path(root)
    def read(self,n):return (self.root/n).read_bytes()
    def open(self,n):return (self.root/n).open('rb')

@contextmanager
def batch(source):
    if 'parts' in source:
        with SplitReader(source['parts']) as f,zipfile.ZipFile(f) as z:yield z
    elif 'directory' in source:yield DirectoryBatch(source['directory'])
    else:
        with zipfile.ZipFile(source['archive']) as z:yield z

def open_seconds(day):
    d=dt.datetime.strptime(day,'%Y%m%d').date()
    t=dt.datetime.combine(d,dt.time(9,30),ZoneInfo('America/New_York')).astimezone(dt.timezone.utc)
    return t.hour*3600+t.minute*60

def validate_meta(z,symbol):
    m=json.loads(z.read('metadata.json'));q=m['query'];c=m['customizations']
    expected={'dataset':'XNAS.ITCH','schema':'mbo','symbols':[symbol],'encoding':'csv','compression':'zstd'}
    if any(q.get(k)!=v for k,v in expected.items()):raise ValueError(f'unexpected metadata for {symbol}: {q}')
    if not all(c.get(k) for k in ('pretty_px','pretty_ts','map_symbols')):raise ValueError('pretty price/time and mapped symbol required')
    return {x['filename']:x for x in json.loads(z.read('manifest.json'))['files']}

def replay(source,symbol,day,out,exe):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    n=f'xnas-itch-{day}.mbo.csv.zst';pref=out/f'{symbol}_{day}'
    with batch(source) as z:
        files=validate_meta(z,symbol)
        if n not in files:raise ValueError(f'{symbol} {day} missing from provider manifest')
        expected=files[n]['hash']
        if pref.with_suffix('.diag.json').exists():
            d=json.loads(pref.with_suffix('.diag.json').read_text())
            if 'sha256:'+d.get('member_sha256','')==expected and all(pref.with_suffix(s).exists() for s in ('.grid.csv','.counts.csv')):
                return d
        with z.open(n) as f:
            h=HashReader(f)
            proc=subprocess.Popen([str(exe),str(pref),str(open_seconds(day))],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                with zstd.ZstdDecompressor().stream_reader(h) as s:
                    while chunk:=s.read(4<<20):proc.stdin.write(chunk)
                proc.stdin.close()
            except BrokenPipeError:
                pass
            except BaseException:
                proc.kill();proc.wait();raise
            err=proc.stderr.read().decode(errors='replace');rc=proc.wait()
            if rc:raise RuntimeError(f'{symbol} {day} replay failed: {err.splitlines()[0]}')
            digest=h.h.hexdigest()
            if 'sha256:'+digest!=expected:raise ValueError(f'{symbol} {day} checksum mismatch')
            d=json.loads(pref.with_suffix('.diag.json').read_text())
            if d['symbol']!=symbol or d['date']!=dt.datetime.strptime(day,'%Y%m%d').date().isoformat():raise ValueError('wrong decoded symbol/date')
            d.update({'member_sha256':digest,'member_bytes':files[n]['size'],'session_open_utc_seconds':open_seconds(day),'count_bin_ms':100})
            pref.with_suffix('.diag.json').write_text(json.dumps(d,indent=2)+'\n')
            return d

def discover_archives(directory,symbols=SYMBOLS):
    result={}
    for p in sorted(Path(directory).glob('*.zip')):
        try:
            with zipfile.ZipFile(p) as z:q=json.loads(z.read('metadata.json'))['query']
        except (KeyError,zipfile.BadZipFile,ValueError):
            continue
        names=q.get('symbols',[])
        if len(names)==1 and names[0] in symbols and q.get('dataset')=='XNAS.ITCH' and q.get('schema')=='mbo':
            name=names[0]
            if name in result:raise ValueError(f'multiple source ZIPs for {name}; use one week per folder')
            result[name]={'archive':str(p.resolve())}
    if set(result)!=set(symbols):raise ValueError(f'missing source ZIPs: {sorted(set(symbols)-set(result))}')
    return result

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--sources');g.add_argument('--batch-dir');p.add_argument('--output',required=True);p.add_argument('--exe',required=True);p.add_argument('--workers',type=int,default=4)
    p.add_argument('--dates',nargs='+',default=DEVELOPMENT);p.add_argument('--symbols',nargs='+',default=SYMBOLS)
    a=p.parse_args();sources=json.loads(Path(a.sources).read_text()) if a.sources else discover_archives(a.batch_dir,a.symbols)
    if any(d not in DEVELOPMENT+VALIDATION+HOLDOUT for d in a.dates):p.error('date outside research partitions')
    for symbol in a.symbols:
        with batch(sources[symbol]) as z:
            validate_meta(z,symbol)
            print('validated metadata',symbol,flush=True)
    failed=[]
    # Interleave symbols by date to produce complete aligned sessions early.
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        pending={pool.submit(replay,sources[s],s,d,a.output,a.exe):(s,d) for d in a.dates for s in a.symbols}
        for f in concurrent.futures.as_completed(pending):
            s,d=pending[f]
            try:
                r=f.result();print(s,d,'verified',r['raw_rows'],'normalized records',r['regular_events'],'marks',flush=True)
            except Exception as e:
                failed.append((s,d,str(e)));print('FAILED',s,d,str(e),flush=True)
    if failed:raise SystemExit(f'{len(failed)} source sessions failed integrity; do not pool until resolved')

if __name__=='__main__':main()
