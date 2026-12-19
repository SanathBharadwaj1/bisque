"""A separate exchange simulation with a self-financing marked portfolio ledger."""
from dataclasses import dataclass, asdict
from .exchange import OrderBook
from .model import Config, action_valid

@dataclass
class Result:
    pnl: float
    utility: float
    fills: int
    max_inventory: int
    terminal_inventory: int
    mean_markout: float | None
    fees: float
    risk_penalty: float
    liquidation: float
    def as_dict(self): return asdict(self)

def execute_round(mid, action, o):
    book=OrderBook()
    for d in (1,2,3):
        book.submit(f"b{d}","background","buy",mid-d,2)
        book.submit(f"a{d}","background","sell",mid+d,2)
    b,a=action
    if b: book.submit("mb","agent","buy",mid-b,1)
    if a: book.submit("ma","agent","sell",mid+a,1)
    trades=[] if not o.side else book.submit("flow","aggressor","buy" if o.side==1 else "sell",
                         mid+o.side*o.depth,2*o.depth+1,rest=False)
    book.assert_invariants()
    return tuple(t for t in trades if t.buyer=="agent" or t.seller=="agent")

def simulate(tape, policy, cfg=Config(), *, trace=False, book_execution=True):
    if len(tape)!=cfg.horizon:
        raise ValueError("tape length differs from horizon")
    # Offset is deliberately much greater than worst possible horizon move.
    mid=10000+cfg.horizon
    cash=0.
    q=0; z=0; fees=0.; risk=0.; fills=0; max_q=0
    markouts=[]; records=[]
    for i,o in enumerate(tape):
        before=cash+q*mid
        action=policy(cfg.horizon-i,q,z)
        if not action_valid(q,action,cfg): raise ValueError("invalid quote")
        fill=0
        previous_q=q
        if book_execution:
            trades=execute_round(mid,action,o)
            for tr in trades:
                signed=tr.quantity if tr.buyer=="agent" else -tr.quantity
                cash-=signed*tr.price+cfg.fee*abs(signed)
                fees+=cfg.fee*abs(signed); q+=signed; fill+=signed
                fills+=abs(signed)
                markouts.append((mid+o.move-tr.price)*signed-cfg.fee*abs(signed))
        else:
            # Faster, algebraic execution path; verified independently in tests.
            from .model import transition
            _,_,_,fill=transition(q,action,o,cfg)
            if fill:
                price=mid-(action[0] if fill==1 else -action[1])
                cash-=fill*price+cfg.fee; q+=fill; fees+=cfg.fee; fills+=1
                markouts.append((mid+o.move-price)*fill-cfg.fee)
        mid+=o.move
        assert abs(q)<=cfg.max_inventory
        max_q=max(max_q,abs(q)); risk+=cfg.risk*q*q
        if trace:
            records.append(dict(step=i,signal=z,bid=action[0],ask=action[1],aggressor=o.side,
                                depth=o.depth,move=o.move,fill=fill,q_before=previous_q,q=q,
                                pnl_step=cash+q*mid-before,pnl_marked=cash+q*mid))
        z=o.side
    liquidation=cfg.liquidation_cost*abs(q)
    pnl=cash+q*mid-liquidation
    result=Result(pnl,pnl-risk,fills,max_q,q,
                  sum(markouts)/len(markouts) if markouts else None,fees,risk,liquidation)
    return (result,records) if trace else result
