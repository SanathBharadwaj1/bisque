"""Latency-aware shadow-quote diagnostics, not counterfactual executions."""
from dataclasses import dataclass,asdict
import numpy as np
from .lob import locate_depth

@dataclass(frozen=True)
class QuoteResult:
    decision_index:int
    activation_index:int|None
    side:int
    price:int
    latency_ms:int
    cancel_credit:bool
    status:str
    initial_ahead:int|None=None
    fill_index:int|None=None
    markout_bps:float|None=None

def quote(s,decision,side,latency_ms,ttl_ms=100,cancel_credit=False,markout_horizon=20):
    if side not in (-1,1) or not 0<=decision<s.n or latency_ms<0 or ttl_ms<=0:raise ValueError("invalid shadow quote")
    price=int(s.bid[decision] if side==1 else s.ask[decision])
    def result(status,act=None,ahead=None,fill=None,markout=None):
        return QuoteResult(decision,act,side,price,latency_ms,cancel_credit,status,ahead,fill,markout)
    if not s.valid[decision]:return result("invalid_decision")
    # Snapshot at activation is last complete external event. Ties at positive
    # latency are processed externally first. Zero latency follows decision event.
    activation=s.time[decision]+latency_ms/1000
    if activation>s.time[-1]:return result("censored_end")
    act=decision if latency_ms==0 else max(decision,int(np.searchsorted(s.time,activation,side="right")-1))
    if not s.valid[act] or (side==1 and price>=s.ask[act]) or (side==-1 and price<=s.bid[act]):
        return result("stale_at_activation",act)
    ahead=locate_depth(s,act,side,price)
    if ahead is None or ahead<=0:return result("not_resting_at_activation",act)
    initial=ahead
    expiry=activation+(ttl_ms+latency_ms)/1000
    for i in range(act+1,s.n):
        if s.time[i]>=expiry:
            return result("expired",act,initial)
        if not s.valid[i]:
            return result("censored_invalid_book",act,initial)
        if s.side[i]==side and s.price[i]==price:
            size=int(s.size[i])
            if s.kind[i]==4:
                # An execution exactly equal to visible queue ahead does NOT fill us.
                if size>ahead:
                    j=i+markout_horizon
                    markout=None
                    if j<s.n and bool(s.valid[i:j+1].all()):
                        markout=float(side*(s.mid[j]-price)/price*10000)
                    return result("shadow_filled",act,initial,i,markout)
                ahead-=size
            elif cancel_credit and s.kind[i] in (2,3):
                ahead=max(0,ahead-size)
        # Historical quote crossing or disappearance beyond top N levels is
        # counterfactual contamination; censor rather than invent a fill.
        if (side==1 and price>=s.ask[i]) or (side==-1 and price<=s.bid[i]):
            return result("censored_crossed",act,initial)
        if locate_depth(s,i,side,price) is None:
            return result("censored_outside_depth",act,initial)
    return result("censored_end",act,initial)
