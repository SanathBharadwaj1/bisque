import argparse, json
from pathlib import Path
def main():
    p=argparse.ArgumentParser(prog="python -m bisque")
    sp=p.add_subparsers(dest="command",required=True)
    r=sp.add_parser("research",help="run fixed synthetic protocol")
    r.add_argument("--output",default="results")
    r.add_argument("--quick",action="store_true",help="smoke test only, not final protocol")
    i=sp.add_parser("inspect-lobster",help="inspect paired licensed LOBSTER CSV files")
    i.add_argument("messages"); i.add_argument("book")
    args=p.parse_args()
    if args.command=="research":
        from .experiment import run
        run(Path(args.output),quick=args.quick)
    elif args.command=="inspect-lobster":
        from .realdata import inspect
        print(json.dumps(inspect(args.messages,args.book),indent=2))
if __name__=="__main__": main()
