import unittest
import numpy as np
from bisque.robust import worst_distribution,robust_value,solve_robust,evaluate_exact
from bisque.model import Config,true_kernel,REGIMES
from bisque.policy import solve,fixed

class RobustTests(unittest.TestCase):
    def test_known_mass_transfer(self):
        p=np.array([.2,.3,.5]);scores=np.array([0.,1.,2.])
        q=worst_distribution(p,scores,.4)
        np.testing.assert_allclose(q,[.6,.3,.1])
        self.assertAlmostEqual(q@scores,.5)
    def test_zero_radius(self):
        p=np.array([.2,.3,.5]);s=np.array([0.,1.,2.])
        np.testing.assert_allclose(worst_distribution(p,s,0),p)
    def test_full_radius(self):
        p=np.array([.2,.3,.5]);s=np.array([0.,1.,2.])
        np.testing.assert_allclose(worst_distribution(p,s,1),[1,0,0])
    def test_ties_do_not_change_value(self):
        p=np.array([.2,.3,.5]);s=np.ones(3)
        self.assertAlmostEqual(robust_value(p,s,.5),1.)
    def test_feasibility(self):
        rng=np.random.default_rng(42)
        for _ in range(40):
            p=rng.dirichlet(np.ones(8));v=rng.normal(size=8)
            eps=float(rng.uniform(0,1));q=worst_distribution(p,v,eps)
            self.assertTrue(np.all(q>=-1e-12));self.assertAlmostEqual(q.sum(),1)
            self.assertLessEqual(.5*np.abs(q-p).sum(),eps+1e-12)
            self.assertLessEqual(q@v,p@v+1e-12)
            self.assertAlmostEqual(q@v,robust_value(p,v,eps))
    def test_independent_linprog_dual_check(self):
        try:from scipy.optimize import linprog
        except ImportError:self.skipTest("SciPy optional independent check")
        rng=np.random.default_rng(5)
        for _ in range(20):
            n=6;p=rng.dirichlet(np.ones(n));c=rng.normal(size=n);eps=float(rng.uniform(0,1))
            # Variables q,d: d >= |q-p|; sum d <= 2 eps.
            a=np.vstack([np.hstack([np.eye(n),-np.eye(n)]),
                         np.hstack([-np.eye(n),-np.eye(n)]),
                         np.hstack([np.zeros(n),np.ones(n)])])
            b=np.r_[p,-p,2*eps]
            res=linprog(np.r_[c,np.zeros(n)],A_ub=a,b_ub=b,
                        A_eq=np.array([np.r_[np.ones(n),np.zeros(n)]]),b_eq=[1],
                        bounds=[(0,None)]*(2*n),method="highs")
            self.assertTrue(res.success)
            self.assertAlmostEqual(res.fun,robust_value(p,c,eps),places=8)
    def test_exact_policy_evaluation(self):
        p=true_kernel(REGIMES[0]);cfg=Config(horizon=3,max_inventory=2)
        dp=solve(p,cfg)
        self.assertAlmostEqual(evaluate_exact(dp.quote,p,cfg),dp.values[3,2,1])
        self.assertAlmostEqual(evaluate_exact(fixed(0,cfg),p,cfg),0)
    def test_zero_radius_reproduces_nominal(self):
        p=true_kernel(REGIMES[0]);cfg=Config(horizon=4,max_inventory=1)
        v=solve(p,cfg);r=solve_robust(p,cfg,0)
        np.testing.assert_allclose(v.values,r.values)
    def test_robust_value_nonincreasing(self):
        p=true_kernel(REGIMES[0]);cfg=Config(horizon=4,max_inventory=1)
        v=solve(p,cfg);r1=solve_robust(p,cfg,.05);r2=solve_robust(p,cfg,.2)
        self.assertTrue(np.all(r1.values<=v.values+1e-12))
        self.assertTrue(np.all(r2.values<=r1.values+1e-12))
