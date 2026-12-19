"""Stream authorized Databento batch ZIP members into C++20 replay.
All grid/count files are local derivatives and must not be redistributed.
"""
import argparse,hashlib,json,re,subprocess,zipfile
from pathlib import Path
import zstandard as zstd

TRAIN=('20250203','20250204','20250205')
VALID=('20250206','20250207')
TEST=('20250210','20250211','20250212','20250213','20250214')
ALL=TRAIN+VALID+TEST

class HashReader:
    def __init__(self,fp):self.fp=fp;self.h=hashlib.sha256()
    def read(self,n=-1):
        b=self.fp.read(n);self.h.update(b);return b
    def readable(self):return True

def process_archive(path,dates,output,exe):
    path=Path(path);out=Path(output);out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path) as z:
        meta=json.loads(z.read('metadata.json'));query=meta['query']
        if query['dataset']!='XNAS.ITCH' or query['schema']!='mbo' or query['symbols']!=['AAPL'] or query['encoding']!='csv':
            raise ValueError('unexpected dataset/schema/symbol/encoding')
        manifest=json.loads(z.read('manifest.json'))
        filemap={x['filename']:x for x in manifest['files']}
        for day in dates:
            filename=f'xnas-itch-{day}.mbo.csv.zst';prefix=out/day
            if filename not in z.namelist() or filename not in filemap:raise ValueError(f'missing daily member {day}')
            print('replaying',day,flush=True)
            proc=subprocess.Popen([str(exe),str(prefix)],stdin=subprocess.PIPE,stderr=subprocess.PIPE)
            with z.open(filename) as f:
                h=HashReader(f)
                with zstd.ZstdDecompressor().stream_reader(h) as stream:
                    try:
                        while chunk:=stream.read(1<<20):proc.stdin.write(chunk)
                        proc.stdin.close()
                    except BrokenPipeError:pass
            err=proc.stderr.read().decode(errors='replace');status=proc.wait()
            if status:raise RuntimeError(f'{day} replay failed: {err}')
            digest=h.h.hexdigest()
            if 'sha256:'+digest!=filemap[filename]['hash']:raise ValueError(f'provider member hash mismatch {day}')
            d=json.loads((prefix.with_suffix('.diag.json')).read_text())
            d.update({'member_sha256':digest,'member_bytes':filemap[filename]['size'],'batch':path.name,
                      'schema':'XNAS.ITCH MBO','source_symbol':'AAPL'})
            prefix.with_suffix('.diag.json').write_text(json.dumps(d,indent=2)+'\n')
            print(day,d['raw_rows'],'raw rows,',d['regular_events'],'regular marks',flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--dates',nargs='+',required=True)
    p.add_argument('--output',required=True);p.add_argument('--exe',required=True)
    a=p.parse_args()
    if any(x not in ALL for x in a.dates):p.error('dates outside frozen protocol')
    process_archive(a.archive,a.dates,a.output,a.exe)
if __name__=='__main__':main()
