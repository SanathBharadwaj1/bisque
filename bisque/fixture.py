"""Independent, labeled synthetic LOBSTER-like event stream for pipeline tests.

This is not a calibrated historical market. It produces coherent order IDs,
partial executions/cancellations and post-event snapshots using an event-driven
order book; state-dependent aggressions create a deliberately learnable signal.
"""
import hashlib
import numpy as np
from .exchange import OrderBook
from .lob import Session

def make_session(seed,n=24000,depth=5):
    rng=np.random.default_rng(seed)
    book=OrderBook();oid=0;tick=100;mid=1_000_000
    def add(side,price,size):
        nonlocal oid
        oid+=1
        book.submit(str(oid),"background",side,price,size)
        return oid
    for d in range(depth):
        for side,price in (("buy",mid-(d+1)*tick),("sell",mid+(d+1)*tick)):
            for _ in range(2):add(side,price,int(rng.integers(3,15)))
    def snapshot():
        out=[]
        ask=sorted(book.levels["sell"])[:depth]
        bid=sorted(book.levels["buy"],reverse=True)[:depth]
        for i in range(depth):
            for levels,side,sentinel in ((ask,"sell",9999999999),(bid,"buy",-9999999999)):
                if i<len(levels):
                    p=levels[i];size=sum(book.orders[x].remaining for x in book.levels[side][p])
                    out.extend((p,size))
                else:out.extend((sentinel,0))
        return out
    times=[];messages=[];books=[];t=34200.
    for _ in range(n):
        ap=book.best("sell");bp=book.best("buy")
        # The synthetic next-event clock is faster in deep, active states.
        bq=sum(book.orders[x].remaining for x in book.levels["buy"][bp]) if bp is not None else 0
        aq=sum(book.orders[x].remaining for x in book.levels["sell"][ap]) if ap is not None else 0
        ob=(bq-aq)/max(1,bq+aq)
        t+=float(rng.exponential(.006+.006*(abs(ob)<.15)))
        if ap is None or bp is None:
            side="sell" if ap is None else "buy";kind=1
        else:
            kind=int(rng.choice([1,2,4],p=[.36,.24,.40]))
            # Aggression toward the thinner side yields a synthetic predictive mechanism.
            if kind==4:
                side="sell" if rng.random()<np.clip(.5+.30*ob,.1,.9) else "buy"
            else:side="buy" if rng.random()<.5 else "sell"
        direction=1 if side=="buy" else -1
        # Preserve a continuously observable two-sided synthetic book.
        if kind!=1 and sum(len(q) for q in book.levels[side].values())<=1:kind=1
        if kind==1:
            best=book.best(side)
            opposite=book.best("sell" if side=="buy" else "buy")
            if best is None:price=opposite-direction*tick
            elif opposite is None:price=best
            elif abs(opposite-best)>tick and rng.random()<.55:price=best+direction*tick
            else:price=best-direction*tick*int(rng.choice([0,1,2],p=[.74,.2,.06]))
            size=int(rng.integers(3,18));order_id=add(side,price,size)
        elif kind==2:
            # Random cancel among currently visible levels; if absent, cancel other side.
            levels=sorted(book.levels[side],reverse=side=="buy")[:depth]
            if not levels:
                side="sell" if side=="buy" else "buy";direction=-direction
                levels=sorted(book.levels[side],reverse=side=="buy")[:depth]
            candidates=[x for p in levels for x in book.levels[side][p]]
            maker=book.orders[str(rng.choice(candidates))]
            order_id=int(maker.order_id);price=maker.price
            size=maker.remaining if rng.random()<.70 else int(rng.integers(1,maker.remaining+1))
            if size==maker.remaining:kind=3;book.cancel(maker.order_id)
            else:maker.remaining-=size
        else:
            best=book.best(side)
            if best is None:
                side="sell" if side=="buy" else "buy";direction=-direction;best=book.best(side)
            maker=book.orders[book.levels[side][best][0]]
            size=maker.remaining if rng.random()<.70 else int(rng.integers(1,maker.remaining+1));price=maker.price;order_id=int(maker.order_id)
            trades=book.submit(f"t{len(times)}","aggressor","sell" if side=="buy" else "buy",price,size,rest=False)
            assert len(trades)==1 and trades[0].maker_id==str(order_id)
        times.append(t);messages.append((kind,order_id,size,price,direction));books.append(snapshot())
        if len(times)%500==0:book.assert_invariants()
    ar=np.asarray(messages,dtype=np.int64);bk=np.asarray(books,dtype=np.int64).reshape(-1,depth,4);tm=np.asarray(times)
    digest=hashlib.sha256(ar.tobytes()+bk.tobytes()+tm.tobytes()).hexdigest()
    return Session(f"synthetic_{seed}","independent queue-reactive fixture generator",digest,tm,ar[:,0],ar[:,1],ar[:,2],ar[:,3],ar[:,4],bk,True)
