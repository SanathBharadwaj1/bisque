import unittest
import numpy as np
from scipy.stats import nbinom,poisson
from bisque.cross_distribution import (gamma_group_ll,poisson_ll,fit_shapes,
    joint_ll,conditional_second_moments,observed_second_moments,marginal_diagnostics)
from bisque.cross_validation import block_ratio,delayed_predict
from bisque.cross_hawkes import Model,D

class GammaPoissonTests(unittest.TestCase):
    def test_single_mark_matches_scipy(self):
        y=np.arange(40).reshape(-1,1);mu=np.full_like(y,3.4,dtype=float);r=2.7
        np.testing.assert_allclose(gamma_group_ll(y,mu,r),nbinom.logpmf(y[:,0],r,r/(r+mu[:,0])),rtol=1e-11,atol=1e-11)
    def test_independent_poisson_formula(self):
        y=np.arange(12).reshape(4,3);mu=np.ones_like(y,dtype=float)*2.5
        np.testing.assert_allclose(poisson_ll(y,mu),poisson.logpmf(y,mu).sum(axis=1))
    def test_large_shape_poisson_limit(self):
        y=np.array([[0,1],[10,20],[7,9]]);mu=np.array([[.1,.3],[10.,17.],[8.,8.]])
        np.testing.assert_allclose(gamma_group_ll(y,mu,1e7),poisson_ll(y,mu),atol=2e-5)
    def test_joint_normalization(self):
        y=np.array([(a,b) for a in range(80) for b in range(80)])
        mu=np.broadcast_to([1.0,2.0],y.shape)
        self.assertAlmostEqual(np.exp(gamma_group_ll(y,mu,2.0)).sum(),1.,places=10)
    def test_synthetic_shared_shape_recovery_and_covariance(self):
        rng=np.random.default_rng(2025);n=50000;r=2.5
        mu=np.broadcast_to([2.,5.],(n,2));g=rng.gamma(r,1/r,size=n)
        y=rng.poisson(g[:,None]*mu)
        estimated=fit_shapes(y,mu,'market_gamma')[0]
        self.assertLess(abs(estimated-r)/r,.08)
        e=observed_second_moments(y,mu)
        p=conditional_second_moments(mu,'market_gamma',[r])
        np.testing.assert_allclose(e,p,rtol=.065,atol=.15)
        # Proper joint likelihood rewards the known shared mixing law.
        self.assertGreater(joint_ll(y,mu,'market_gamma',[r]).mean(),joint_ll(y,mu,'independent_nb',[r,r]).mean())
    def test_pit_and_coverage_on_known_marginal(self):
        rng=np.random.default_rng(21);n=12000;r=1.7
        mu=np.full((n,1),3.2);y=rng.poisson(rng.gamma(r,1/r,(n,1))*mu)
        d=marginal_diagnostics(y,mu,'independent_nb',[r],rng.random(y.shape))
        self.assertLess(d['pit_l1_uniform'],.08)
        self.assertGreaterEqual(d['interval_90_coverage'],.89)
        self.assertLess(d['interval_90_coverage'],.99)

class ValidationTests(unittest.TestCase):
    def test_block_ratio_identical(self):
        c=[np.arange(3,1000),np.arange(7,704)]
        d=[.012*x for x in c]
        np.testing.assert_allclose(block_ratio(d,c,1,draws=100),[.012,.012,.012],atol=1e-10)
    def test_zero_delay_equivalence_and_past_only(self):
        y=np.random.default_rng(33).poisson(1,(400,D));m=Model('cross',np.ones(D),np.ones((13,D)),np.ones((4,D,D))*.01,[])
        np.testing.assert_allclose(delayed_predict(m,y,0),m.predict(y))
        changed=y.copy();changed[150:]*=100
        np.testing.assert_array_equal(delayed_predict(m,y,5)[:150],delayed_predict(m,changed,5)[:150])
    def test_external_delay_does_not_change_own(self):
        y=np.random.default_rng(33).poisson(1,(400,D));a=np.zeros((4,D,D));a[:,0,0]=.1
        m=Model('cross',np.ones(D),np.ones((13,D)),a,[])
        np.testing.assert_allclose(delayed_predict(m,y,120)[:,0],m.predict(y)[:,0])

from bisque.cross_direction import past_sum,flow_features,softmax_fit,predict

class PriceDirectionTests(unittest.TestCase):
    def test_flow_is_strictly_preboundary(self):
        a=np.arange(40).reshape(20,2)
        ix=np.array([3,5,10])
        q=past_sum(a,ix,2)
        np.testing.assert_array_equal(q,np.array([a[i-2:i].sum(axis=0) for i in ix]))
        changed=a.copy();changed[10:]*=1000
        np.testing.assert_array_equal(past_sum(changed,ix,2),q)
    def test_softmax_normalizes_and_learns(self):
        rng=np.random.default_rng(221);x=rng.normal(size=(1500,2))
        y=np.where(x[:,0]>.4,2,np.where(x[:,0]<-.4,0,1))
        m=softmax_fit(x,y);p=predict(x,m)
        np.testing.assert_allclose(p.sum(axis=1),1,atol=1e-10)
        self.assertGreater((p.argmax(axis=1)==y).mean(),.95)
    def test_flow_features_finite_at_zero(self):
        self.assertTrue(np.all(np.isfinite(flow_features(np.zeros((20,2))))))
