import unittest
import numpy as np
from bisque.model import (Config, REGIMES, SIGNAL_INDEX, OUTCOMES, ACTIONS, Outcome,
                          true_kernel,tape,fit_kernel,transition,action_valid,validate_kernel)
from bisque.policy import solve,fixed
from bisque.sim import simulate
from bisque.experiment import paired_ci,scores

class ModelTests(unittest.TestCase):
    def test_valid_kernels(self):
        for r in REGIMES: validate_kernel(true_kernel(r))
    def test_invalid_kernel(self):
        with self.assertRaises(ValueError): validate_kernel(np.zeros((3,len(OUTCOMES))))
    def test_deterministic_tape(self):
        self.assertEqual(tape(REGIMES[0],1,100),tape(REGIMES[0],1,100))
        self.assertNotEqual(tape(REGIMES[0],1,100),tape(REGIMES[0],2,100))
    def test_pooled_rows(self):
        p=fit_kernel([tape(REGIMES[0],1,100)],pooled=True)
        np.testing.assert_allclose(p[0],p[2])
    def test_positive_smoothed_probabilities(self):
        p=fit_kernel([tape(REGIMES[0],1,15)])
        self.assertTrue((p>0).all())
    def test_inventory_constraint(self):
        with self.assertRaises(ValueError):transition(4,(1,1),Outcome(-1,1,-1),Config())
    def test_no_fill_no_inventory(self):
        self.assertEqual(transition(0,(0,0),Outcome(1,3,1),Config()),(0,0,0,0))
    def test_adverse_selection_markout(self):
        cfg=Config()
        q,pnl,u,f=transition(0,(1,1),Outcome(1,1,1),cfg)
        self.assertEqual((q,f),(-1,-1));self.assertAlmostEqual(pnl,-cfg.fee)
    def test_terminal_values(self):
        cfg=Config(horizon=2,max_inventory=2)
        sol=solve(true_kernel(REGIMES[0]),cfg)
        self.assertAlmostEqual(sol.values[0,0,0],-2*cfg.liquidation_cost)
        self.assertAlmostEqual(sol.values[0,2,1],0)
    def test_dp_against_direct_recursive_enumeration(self):
        cfg=Config(horizon=2,max_inventory=1)
        p=true_kernel(REGIMES[0]); sol=solve(p,cfg)
        # Independently compute expectation with recursive Python loops.
        from functools import lru_cache
        @lru_cache(None)
        def brute(t,q,z):
            if t==0:return -cfg.liquidation_cost*abs(q)
            res=[]
            for a in ACTIONS:
                if not action_valid(q,a,cfg):continue
                v=0.
                for prob,o in zip(p[SIGNAL_INDEX[z]],OUTCOMES):
                    buy=int(bool(a[0]) and o.side==-1 and o.depth>=a[0])
                    sell=int(bool(a[1]) and o.side==1 and o.depth>=a[1])
                    q2=q+buy-sell
                    r=buy*(a[0]-cfg.fee)+sell*(a[1]-cfg.fee)+q2*o.move-cfg.risk*q2**2
                    v+=prob*(r+brute(t-1,q2,o.side))
                res.append(v)
            return max(res)
        for t in (1,2):
            for q in (-1,0,1):
                for z in (-1,0,1):
                    self.assertAlmostEqual(sol.values[t,q+1,SIGNAL_INDEX[z]],brute(t,q,z))
    def test_policy_never_breaks_bounds(self):
        cfg=Config(horizon=15);sol=solve(true_kernel(REGIMES[0]),cfg)
        for t in range(1,cfg.horizon+1):
            for q in range(-4,5):
                for z in (-1,0,1): self.assertTrue(action_valid(q,sol.quote(t,q,z),cfg))
    def test_abstention_has_zero_pnl(self):
        cfg=Config(horizon=20)
        r=simulate(tape(REGIMES[0],1,20),fixed(0,cfg),cfg)
        self.assertEqual((r.pnl,r.utility,r.fills),(0,0,0))
    def test_paired_bootstrap_zero(self):
        self.assertEqual(paired_ci([1,2,3],[1,2,3],4,50),(0,0,0))
    def test_paired_bootstrap_constant(self):
        self.assertEqual(paired_ci([2,3,4],[1,2,3],4,50),(1,1,1))
    def test_forecast_scoring(self):
        p=true_kernel(REGIMES[0])
        d=scores([tape(REGIMES[0],4,10)],p)
        self.assertEqual(d["observations"],10)
        self.assertGreaterEqual(d["log_loss"],0)
    def test_no_lookahead_policy_observes_previous_side(self):
        cfg=Config(horizon=3)
        path=(Outcome(1,1,1),Outcome(-1,1,-1),Outcome(0,0,0))
        seen=[]
        def policy(rem,q,z):
            seen.append((rem,q,z));return (0,0)
        simulate(path,policy,cfg)
        self.assertEqual(seen,[(3,0,0),(2,0,1),(1,0,-1)])
