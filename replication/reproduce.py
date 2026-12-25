"""Compare the outputs from a licensed replay and direct recount with this package."""
from verify_totals import read,require
from pathlib import Path
import math,sys,json

def match(actual,expected,path=''):
    if isinstance(expected,dict):
        require(isinstance(actual,dict) and actual.keys()==expected.keys(),path+' keys')
        for k in expected: match(actual[k],expected[k],path+'/'+k)
    elif isinstance(expected,list):
        require(isinstance(actual,list) and len(actual)==len(expected),path+' length')
        for j,(a,e) in enumerate(zip(actual,expected)):match(a,e,path+'/'+str(j))
    elif isinstance(expected,float):
        require(math.isclose(actual,expected,rel_tol=1e-8,abs_tol=1e-8),path+' value')
    else:require(actual==expected,path+' mismatch')

if __name__=="__main__":
    root = Path(__file__).resolve().parent
    sys.path.insert(0,str(root.parent))
    from holdout import score
    from study import next_run
    if len(sys.argv)!=2:
        raise SystemExit('usage: python replication/reproduce.py PRIVATE_GRID_DIRECTORY')
    source=Path(sys.argv[1])
    answer=read('results.json')
    for task,actual in [('original_protocol', score(source,root.parent)),
                        ('apple_extension',next_run(source))]:
        match(actual,answer[task],task)
        print(task, 'matched, including block intervals')
