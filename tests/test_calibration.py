import unittest
import numpy as np
from scipy.optimize import approx_fprime
from scipy.stats import poisson, nbinom

from bisque.calibration import adapt
from bisque.cross_hawkes import RIDGE, expanded_ridge, objective, pool_matrix, history, fit
from replication.calibrate import diagnostics, scores
from replication.calibration_report import loss, index


class CalibrationTest(unittest.TestCase):
    def test_matches_streaming_loop(self):
        rng = np.random.default_rng(42)
        mu = rng.uniform(.01, 3., (222, 8))
        y = rng.poisson(2*mu)
        for half in (60.,300.,900.):
            actual = np.zeros(8)
            predicted = np.zeros(8)
            expected = []
            decay = 2**(-.5/half)
            for n, m in zip(y,mu):
                expected.append(m*(100+actual)/(100+predicted))
                actual = actual*decay + n
                predicted = predicted*decay + m
            np.testing.assert_allclose(adapt(y,mu,half),expected,rtol=1e-12)

    def test_no_lookahead_or_cross_side_contamination(self):
        y = np.ones((15, 2))
        mu = y.copy()
        y[5:,0] = 1000
        a = adapt(y,mu)
        np.testing.assert_array_equal(a[:6],mu[:6])
        self.assertGreater(a[6,0],mu[6,0])
        np.testing.assert_array_equal(a[:,1],mu[:,1])
        np.testing.assert_array_equal(adapt(y[6:],mu[6:])[0],mu[6])

    def test_bad_input(self):
        m = np.ones((4, 1))
        for args in [(m,m,0),(m,m,1,-1),(m,m*np.nan),(m*1.5,m),(m,-m),(m,m[:2])]:
            with self.assertRaises(ValueError):
                adapt(*args)

    def test_distributions(self):
        r = np.array([.11,.56])
        m = np.array([[1e-7, .1],[2., 100.]])
        y = np.array([[0,1],[1,310]])
        a = scores(y,m,r)
        np.testing.assert_allclose(a['poisson'],poisson.logpmf(y,m))
        np.testing.assert_allclose(a['nb2'],nbinom.logpmf(y,r,r/(m+r)),atol=1e-10)
        pit = list(diagnostics('test',y,m,r,0,np.full_like(m,.5)))
        self.assertEqual(len(pit),3)
        self.assertTrue(all(rec['zeros']==1 for rec in pit))
        self.assertAlmostEqual(pit[1]['expected_zeros'],(1/(m+1)).sum())

    def test_common_penalty(self):
        w = np.arange(1,13)/100
        for i in range(8):
            pm = pool_matrix(i,'pooled_external')
            expanded = pm @ w
            self.assertAlmostEqual(w@expanded_ridge(pm)@w, RIDGE*(expanded@expanded))
            np.testing.assert_allclose(np.diag(expanded_ridge(pm))/RIDGE,[1,1,1/6]*4)
            for k in ['own','cross']:
                x = pool_matrix(i,k)
                np.testing.assert_allclose(expanded_ridge(x), RIDGE*np.eye(x.shape[1]))

    def test_matched_gradient(self):
        rng = np.random.default_rng(16)
        h = rng.random((130,12))
        y = rng.poisson(2,130)
        seg = np.arange(130)%13
        args = (h,y,seg,h.sum(0),np.bincount(seg),1.)
        theta = np.r_[np.ones(13),np.arange(1,13)*.01]
        p = expanded_ridge(pool_matrix(1,'pooled_external'))
        a = objective(theta,*args,penalty=p)
        numerical = approx_fprime(theta,lambda x:objective(x,*args,penalty=p)[0],1e-7)
        np.testing.assert_allclose(a[1],numerical,atol=1e-7)

    def test_nested_own_and_directed_unchanged(self):
        rng = np.random.default_rng(17)
        y = rng.poisson(1,(650,8))
        args = (y,history(y),np.arange(650)%13)
        for mode in ('own','cross'):
            a = fit(*args,mode)
            b = fit(*args,mode,matched=True)
            np.testing.assert_allclose(a.predict(y),b.predict(y),atol=1e-7)

    def test_denominators(self):
        r = [dict(marks=1,k=-2,symbol='A'),dict(marks=9,k=-9,symbol='B')]
        self.assertAlmostEqual(loss(r,'k'),1.1)
        self.assertAlmostEqual(loss(r,'k','symbol'),1.5)
        with self.assertRaises(ValueError):
            index(r+r, ('symbol',), {('A',),('B',)})


class PublishedTablesTest(unittest.TestCase):
    def test_tampering_and_rank_reversal(self):
        from replication.calibration_report import read_table, TABLES, verify
        from replication.calibration_report import DAYS, WINDOWS
        old = read_table(TABLES / 'likelihoods.csv')
        rows = [dict(r, seconds=str(h), matched_poisson=r['cross_poisson'],
                     timing_nats='0', volume_nats='0') for r in old for h in WINDOWS]
        pit = [dict(date=d, seconds=h, law=law, bins='372480', zeros='100',
                    expected_zeros='100', **{'d%d'%i:'37248' for i in range(10)})
               for d in DAYS for h in ('0','300') for law in ('poisson','geometric','nb2')]
        verify(rows, pit, old)
        self.assertLess(loss(old,'own_nb2'),loss(old,'cross_nb2'))
        self.assertGreater(loss(old,'own_nb2','symbol'),loss(old,'cross_nb2','symbol'))
        for key in ['cross_nb2','timing_nats','marks']:
            with self.assertRaises(ValueError):
                verify([dict(rows[0], **{key:'-1'})]+rows[1:],pit,old)
        with self.assertRaises(ValueError):
            verify(rows, [dict(pit[0],d0='-1')]+pit[1:], old)
