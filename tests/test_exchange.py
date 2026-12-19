import unittest
from bisque.exchange import OrderBook
from bisque.sim import execute_round, simulate
from bisque.model import Config, OUTCOMES, ACTIONS, action_valid, transition, tape, REGIMES
from bisque.policy import fixed, skew

class ExchangeTests(unittest.TestCase):
    def test_price_priority(self):
        b=OrderBook()
        b.submit("a","A","sell",103,1)
        b.submit("b","B","sell",101,1)
        t=b.submit("x","X","buy",103,2,rest=False)
        self.assertEqual([x.maker_id for x in t],["b","a"])
    def test_fifo(self):
        b=OrderBook()
        b.submit("a","A","sell",101,2);b.submit("b","B","sell",101,2)
        t=b.submit("x","X","buy",101,3,rest=False)
        self.assertEqual([(x.maker_id,x.quantity) for x in t],[("a",2),("b",1)])
        self.assertEqual(b.orders["b"].remaining,1)
    def test_maker_price(self):
        b=OrderBook();b.submit("a","A","buy",101,1)
        t=b.submit("x","X","sell",99,1)
        self.assertEqual(t[0].price,101)
    def test_cancel(self):
        b=OrderBook();b.submit("a","A","buy",100,5)
        self.assertEqual(b.cancel("a"),5);self.assertEqual(b.cancel("a"),0)
        self.assertIsNone(b.best("buy"));b.assert_invariants()
    def test_cancel_fifo(self):
        b=OrderBook();b.submit("a","A","sell",101,2);b.submit("b","B","sell",101,2)
        b.cancel("a");t=b.submit("x","X","buy",101,1)
        self.assertEqual(t[0].maker_id,"b")
    def test_unfilled_ioc_does_not_rest(self):
        b=OrderBook();b.submit("x","X","buy",100,2,rest=False)
        self.assertNotIn("x",b.orders)
    def test_limit_price(self):
        b=OrderBook();b.submit("a","A","sell",101,1);b.submit("b","B","sell",102,2)
        t=b.submit("x","X","buy",101,3,rest=False)
        self.assertEqual(sum(x.quantity for x in t),1);self.assertIn("b",b.orders)
    def test_marketable_remainder_rests(self):
        b=OrderBook();b.submit("a","A","sell",101,1)
        b.submit("x","X","buy",101,3)
        self.assertEqual(b.orders["x"].remaining,2);b.assert_invariants()
    def test_duplicate_id_rejected(self):
        b=OrderBook();b.submit("a","A","sell",100,1);b.cancel("a")
        with self.assertRaises(ValueError): b.submit("a","A","sell",100,1)
    def test_invalid_quantity_rejected(self):
        with self.assertRaises(ValueError): OrderBook().submit("a","A","buy",100,0)
    def test_invalid_price_rejected(self):
        with self.assertRaises(ValueError): OrderBook().submit("a","A","buy",1.5,2)
    def test_no_crossed_book(self):
        b=OrderBook();b.submit("a","A","buy",100,1);b.submit("b","B","sell",99,1)
        b.assert_invariants();self.assertFalse(b.orders)
    def test_exhaustive_transition_matches_exchange(self):
        cfg=Config();count=0
        for q in range(-cfg.max_inventory,cfg.max_inventory+1):
            for a in ACTIONS:
                if not action_valid(q,a,cfg): continue
                for o in OUTCOMES:
                    q2,pnl,u,fill=transition(q,a,o,cfg)
                    trades=execute_round(10000,a,o)
                    signed=sum(t.quantity if t.buyer=="agent" else -t.quantity for t in trades)
                    cash=sum((-1 if t.buyer=="agent" else 1)*t.quantity*t.price-cfg.fee*t.quantity for t in trades)
                    expected=cash+(q+signed)*(10000+o.move)-q*10000
                    self.assertEqual(fill,signed)
                    self.assertEqual(q2,q+signed)
                    self.assertAlmostEqual(expected,pnl,places=8)
                    self.assertAlmostEqual(u,pnl-cfg.risk*q2*q2,places=10)
                    count+=1
        self.assertGreater(count,2000)
    def test_cash_ledger_and_liquidation(self):
        cfg=Config(horizon=30)
        path=tape(REGIMES[0],100,cfg.horizon)
        r,rows=simulate(path,skew(cfg),cfg,trace=True)
        self.assertAlmostEqual(sum(x["pnl_step"] for x in rows)-r.liquidation,r.pnl)
        self.assertAlmostEqual(r.utility,r.pnl-r.risk_penalty)
        self.assertLessEqual(r.max_inventory,cfg.max_inventory)
    def test_independent_paths_match(self):
        cfg=Config(horizon=20)
        for regime in REGIMES:
            for seed in range(3):
                path=tape(regime,seed,cfg.horizon)
                for strategy in (fixed(1,cfg),skew(cfg)):
                    a=simulate(path,strategy,cfg);b=simulate(path,strategy,cfg,book_execution=False)
                    for k,v in a.as_dict().items():
                        if v is None:self.assertIsNone(b.as_dict()[k])
                        else:self.assertAlmostEqual(v,b.as_dict()[k])
