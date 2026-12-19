"""Minimal deterministic price-time priority limit-order matching engine.

Ticks and lots are integers. Fees belong to the external portfolio ledger.
The book supports limit submissions (including marketable limits), cancellation,
and FIFO within a price. It is intentionally single-instrument and synchronous.
"""
from dataclasses import dataclass
from collections import deque
from typing import Literal

Side = Literal["buy", "sell"]

@dataclass
class Order:
    order_id: str
    owner: str
    side: Side
    price: int
    remaining: int

@dataclass(frozen=True)
class Trade:
    maker_id: str
    taker_id: str
    buyer: str
    seller: str
    price: int
    quantity: int

class OrderBook:
    def __init__(self):
        self.levels: dict[Side, dict[int, deque[str]]] = {"buy": {}, "sell": {}}
        self.orders: dict[str, Order] = {}
        self.seen: set[str] = set()

    def best(self, side: Side) -> int | None:
        levels = self.levels[side]
        return (max(levels) if side == "buy" else min(levels)) if levels else None

    def cancel(self, order_id: str) -> int:
        order = self.orders.pop(order_id, None)
        if order is None:
            return 0
        queue = self.levels[order.side][order.price]
        queue.remove(order_id)
        if not queue:
            del self.levels[order.side][order.price]
        return order.remaining

    def submit(self, order_id: str, owner: str, side: Side, price: int,
               quantity: int, *, rest: bool = True) -> list[Trade]:
        if order_id in self.seen:
            raise ValueError("duplicate order ID")
        if side not in ("buy", "sell") or type(price) is not int or type(quantity) is not int:
            raise ValueError("invalid side or noninteger price/quantity")
        if price <= 0 or quantity <= 0:
            raise ValueError("price and quantity must be positive")
        self.seen.add(order_id)
        opposite: Side = "sell" if side == "buy" else "buy"
        trades = []
        remaining = quantity
        while remaining:
            best = self.best(opposite)
            if best is None or (side == "buy" and best > price) or (side == "sell" and best < price):
                break
            maker_id = self.levels[opposite][best][0]
            maker = self.orders[maker_id]
            n = min(remaining, maker.remaining)
            buyer, seller = (owner, maker.owner) if side == "buy" else (maker.owner, owner)
            trades.append(Trade(maker_id, order_id, buyer, seller, best, n))
            remaining -= n
            maker.remaining -= n
            if not maker.remaining:
                self.cancel(maker_id)
        if rest and remaining:
            self.orders[order_id] = Order(order_id, owner, side, price, remaining)
            self.levels[side].setdefault(price, deque()).append(order_id)
        return trades

    def assert_invariants(self):
        ids = []
        for side, levels in self.levels.items():
            for price, queue in levels.items():
                assert queue
                for oid in queue:
                    o = self.orders[oid]
                    assert (o.side, o.price) == (side, price)
                    assert o.remaining > 0
                    ids.append(oid)
        assert len(ids) == len(set(ids)) == len(self.orders)
        assert set(ids) == set(self.orders)
        bid, ask = self.best("buy"), self.best("sell")
        assert bid is None or ask is None or bid < ask
