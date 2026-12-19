"""Inspect paired LOBSTER files without inventing a real-market backtest.

Message format: seconds since midnight, event type, id, size, price in 1e-4
dollars, resting-order direction (+buy/-sell). Orderbook: ask price/size,
bid price/size repeated per depth level. Hidden liquidity is not reconstructed.
"""
import csv, hashlib, json
from pathlib import Path
from itertools import zip_longest

def inspect(message_path, book_path):
    counts={}
    crossed=0; spreads=[]; signed_flow=0; n=0; previous=None
    with open(message_path,newline="") as m, open(book_path,newline="") as b:
        for msg,row in zip_longest(csv.reader(m),csv.reader(b)):
            if msg is None or row is None: raise ValueError("unpaired message/book records")
            if len(msg)<6 or len(row)<4 or len(row)%4: raise ValueError("bad LOBSTER shape")
            timestamp=float(msg[0]); typ=int(msg[1]); size=int(msg[3]); direction=int(msg[5])
            if previous is not None and timestamp < previous: raise ValueError("nonmonotone timestamp")
            previous=timestamp; n+=1
            counts[str(typ)]=counts.get(str(typ),0)+1
            ask,asksize,bid,bidsize=map(int,row[:4])
            # Empty sides may be encoded with extreme sentinels.
            if ask>0 and bid>0 and ask<9999999999 and asksize>0 and bidsize>0:
                spread=(ask-bid)/10000
                if spread<=0: crossed+=1
                else: spreads.append(spread)
            if typ in (4,5):
                if direction not in (-1,1): raise ValueError("invalid execution direction")
                signed_flow-=direction*size
    if not n: raise ValueError("empty input")
    def sha(p):
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    return {"data_kind":"historical input diagnostics only","rows":n,"event_counts":counts,
            "valid_positive_spread_rows":len(spreads),"locked_or_crossed":crossed,
            "mean_positive_spread_dollars":sum(spreads)/len(spreads) if spreads else None,
            "aggressor_signed_execution_volume":signed_flow,
            "message_sha256":sha(message_path),"book_sha256":sha(book_path)}
