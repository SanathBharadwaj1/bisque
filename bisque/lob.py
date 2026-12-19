"""Validated LOBSTER session loader; raw prices are integer 1e-4-dollar units."""
from dataclasses import dataclass
from functools import cached_property
import csv, hashlib, io, zipfile
from itertools import zip_longest
from pathlib import Path
import numpy as np

@dataclass
class Session:
    name: str
    source: str
    sha256: str
    time: np.ndarray
    kind: np.ndarray
    oid: np.ndarray
    size: np.ndarray
    price: np.ndarray
    side: np.ndarray
    book: np.ndarray # shape n,depth,4; ask p,q,bid p,q
    synthetic: bool=False
    @property
    def n(self): return len(self.time)
    @property
    def depth(self): return self.book.shape[1]
    @property
    def ask(self): return self.book[:,0,0]
    @property
    def bid(self): return self.book[:,0,2]
    @property
    def aq(self): return self.book[:,0,1]
    @property
    def bq(self): return self.book[:,0,3]
    @cached_property
    def mid(self): return (self.ask.astype(float)+self.bid)/2
    @cached_property
    def valid(self):
        valid=(self.ask>0)&(self.bid>0)&(self.ask<9999999999)&(self.bid<9999999999)&(self.ask>self.bid)&(self.aq>0)&(self.bq>0)&(self.kind!=7)
        # LOBSTER halt messages: price -1 starts halt, 0 quote resumption,
        # 1 trading resumption. Exclude until trading resumes, conservatively.
        halted=False; start=0
        for i in np.flatnonzero(self.kind==7):
            if self.price[i] in (-1,0) and not halted:
                halted=True;start=i
            elif self.price[i]==1 and halted:
                valid[start:i+1]=False;halted=False
        if halted:valid[start:]=False
        return valid
    def diagnostics(self):
        kinds,counts=np.unique(self.kind,return_counts=True)
        valid=self.valid
        return {"name":self.name,"source":self.source,"sha256":self.sha256,"synthetic":self.synthetic,
                "rows":self.n,"depth":self.depth,"first_seconds":float(self.time[0]),
                "last_seconds":float(self.time[-1]),"valid_rows":int(valid.sum()),
                "invalid_rows":int((~valid).sum()),"same_timestamp_events":int((np.diff(self.time)==0).sum()),
                "event_counts":{str(k):int(n) for k,n in zip(kinds,counts)}}

def read_streams(messages,books,name,source,sha256,*,synthetic=False):
    time=[]; msg=[]; snapshots=[]
    d=None;last=-np.inf
    for i,(m,b) in enumerate(zip_longest(csv.reader(messages),csv.reader(books))):
        if m is None or b is None:raise ValueError(f"unpaired row {i}")
        if len(m)!=6 or len(b)<4 or len(b)%4:raise ValueError(f"bad shape row {i}")
        t=float(m[0]); row=[int(x) for x in m[1:]]; prices=[int(x) for x in b]
        if not np.isfinite(t) or t<last:raise ValueError(f"non-monotone timestamp row {i}")
        kind,oid,size,p,side=row
        if kind not in (1,2,3,4,5,6,7):raise ValueError(f"unknown event {kind}")
        if kind in (1,2,3,4,5) and (size<=0 or p<=0 or side not in (-1,1)):
            raise ValueError(f"bad active message row {i}")
        if d is None:d=len(b)//4
        if len(b)!=4*d:raise ValueError(f"variable book depth row {i}")
        for j in range(d):
            if prices[4*j+1]<0 or prices[4*j+3]<0:raise ValueError(f"negative depth row {i}")
        time.append(t);msg.append(row);snapshots.append(prices);last=t
    if not time:raise ValueError("no market rows")
    ar=np.asarray(msg,dtype=np.int64)
    return Session(name,source,sha256,np.asarray(time),ar[:,0],ar[:,1],ar[:,2],ar[:,3],ar[:,4],np.asarray(snapshots,dtype=np.int64).reshape(-1,d,4),synthetic)

def read_pair(messages,book):
    m,b=Path(messages),Path(book)
    digest=hashlib.sha256()
    for path in (m,b):
        with path.open("rb") as f:
            for chunk in iter(lambda:f.read(1<<20),b""):digest.update(chunk)
    with m.open(newline="") as mf,b.open(newline="") as bf:
        return read_streams(mf,bf,m.stem.replace("_message",""),f"{m.name}+{b.name}",digest.hexdigest())

def read_zip(path):
    path=Path(path)
    with path.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(path.read_bytes()).hexdigest()
    sessions=[]
    with zipfile.ZipFile(path) as z:
        entries={n.lower():n for n in z.namelist() if n.lower().endswith(".csv")}
        for low,n in sorted(entries.items()):
            if "_message_" not in low:continue
            counterpart=low.replace("_message_","_orderbook_")
            if counterpart not in entries:raise ValueError(f"missing orderbook pair: {n}")
            with z.open(n) as mf,z.open(entries[counterpart]) as bf:
                sessions.append(read_streams(io.TextIOWrapper(mf,encoding="utf-8-sig",newline=""),
                    io.TextIOWrapper(bf,encoding="utf-8-sig",newline=""),Path(n).stem.replace("_message",""),path.name,digest))
    if not sessions:raise ValueError("no paired LOBSTER message/orderbook CSV in archive")
    return sessions

def locate_depth(session,i,side,price):
    p=session.book[i,:,2 if side==1 else 0]
    q=session.book[i,:,3 if side==1 else 1]
    matched=np.flatnonzero((p==price)&(q>0))
    if len(matched):return int(q[matched[0]])
    # Unknown outside displayed depth; inside the visible range absent means zero.
    good=p[(q>0)&(p>0)&(p<9999999999)]
    if len(good)==0:return None
    if side==1 and price<min(good):return None
    if side==-1 and price>max(good):return None
    return 0

def validate_sessions(sessions):
    """Reject duplicate symbol/date variants rather than treating depth as data."""
    import re
    if not sessions:raise ValueError("no sessions")
    seen=set()
    for s in sessions:
        m=re.match(r"^([^_]+)_(\d{4}-\d{2}-\d{2})(?:_|$)",s.name)
        key=tuple(m.groups()) if m else (s.name,)
        if key in seen:raise ValueError(f"duplicate instrument/date: {key}; use one depth per symbol-day")
        seen.add(key)
