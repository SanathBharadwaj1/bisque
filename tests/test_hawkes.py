import unittest
import numpy as np
from scipy.special import gammaln
from bisque.hawkes import (Binned,Data,Fit,design,fit,score,second_scores,
                           row_objective,continuous_data,bin_events,fit_activity,CAP)
from bisque.hawkes_study import bootstrap,acf
from bisque.hawkes_synthetic import simulate_continuous,simulate_discrete

class DesignTests(unittest.TestCase):
    def setUp(self):
        self.b=Binned(4,3,np.array([0,2,3,8,11]),np.array([[2,0],[1,2],[0,1],[3,0],[0,1]]))
    def test_bruteforce_history_and_empty_bin_exposure(self):
        tau=.5;d=design(self.b,tau);q=np.exp(-1/(4*tau))
        y=np.zeros((12,2));y[self.b.idx]=self.b.counts
        h=np.array([sum(((1-q)*q**(t-k-1)*y[k] for k in range(t)),np.zeros(2)) for t in range(12)])
        np.testing.assert_allclose(d.h,h[self.b.idx]);np.testing.assert_allclose(d.hs,h.reshape(3,4,2).sum(axis=1))
        np.testing.assert_allclose(d.segment(1,3).hsum,h[4:].sum(axis=0))
    def test_history_never_sees_current_bin(self):
        d=design(self.b,.1)
        np.testing.assert_equal(d.h[0],[0,0])
        b=Binned(4,3,self.b.idx,self.b.counts.copy());b.counts[-1]+=1000
        e=design(b,.1)
        np.testing.assert_equal(d.h,e.h)
    def test_exact_dense_score(self):
        d=design(self.b,.3);m=Fit(np.array([.1,.2]),np.array([[.2,.1],[.3,.2]]),())
        ll,obs,expect=second_scores(d,m,0,3)
        self.assertAlmostEqual(ll.sum(),score(d.segment(0,3),m))
        self.assertEqual(obs.sum(),self.b.counts.sum())
        q=np.exp(-1/(4*.3));state=np.zeros(2);truth=0.
        y=np.zeros((12,2));y[self.b.idx]=self.b.counts
        for x in y:
            mu=m.base+m.alpha@state
            truth+=np.sum(x*np.log(mu)-mu-gammaln(x+1))
            state=q*state+(1-q)*x
        self.assertAlmostEqual(truth,ll.sum())
    def test_segment_includes_presegment_history(self):
        d=design(self.b,.5);s=d.segment(1,3)
        self.assertGreater(s.h[0].sum(),0)
        self.assertEqual(s.exposure,8)
    def test_mark_mapping_and_ties(self):
        b=bin_events(np.array([10.,10.,10.01,10.02,10.99,11.]),np.array([1,1,2,4,5,1]),np.array([1,-1,-1,1,-1,1]),10,1,100)
        self.assertEqual(b.counts.sum(),5)
        np.testing.assert_equal(b.counts[0],[1,1,0,0,0,0,0])
        self.assertEqual(b.counts[1,3],1);self.assertEqual(b.counts[2,4],1);self.assertEqual(b.counts[3,6],1)
    def test_occupied_index_validation(self):
        with self.assertRaises(ValueError):Binned(4,3,np.array([2,2]),np.ones((2,2)))
    def test_total_design_linear(self):
        d=design(self.b,.5);tot=d.total()
        np.testing.assert_allclose(tot.h[:,0],d.h.sum(axis=1))
        np.testing.assert_allclose(tot.hs[:,0],d.hs.sum(axis=1))
    def test_bootstrap_exact_proportional(self):
        x=np.arange(1,241,dtype=float)
        np.testing.assert_allclose(bootstrap([.2*x,.2*x],[x,x],draws=10),[.2,.2,.2])

class LikelihoodTests(unittest.TestCase):
    def test_analytic_gradient(self):
        rng=np.random.default_rng(5);h=rng.random((20,3));y=rng.integers(1,4,size=20);hs=h.sum(axis=0)*2
        p=np.array([.4,.1,.2,.3]);args=(h,y,50.,hs,.2)
        _,g=row_objective(p,*args);fd=[]
        for i in range(len(p)):
            a=p.copy();b=p.copy();a[i]+=1e-6;b[i]-=1e-6
            fd.append((row_objective(a,*args)[0]-row_objective(b,*args)[0])/2e-6)
        np.testing.assert_allclose(g,fd,atol=1e-7)
    def test_continuous_compensator_exact(self):
        t=np.array([.1,.4,1.1]);m=np.array([0,1,0]);tau=.5
        x=continuous_data(t,m,2,tau,.2,1.2)
        self.assertAlmostEqual(x.h[0,0],np.exp(-.3/tau)/tau)
        self.assertAlmostEqual(x.h[0,1],0)
        self.assertAlmostEqual(x.hsum[0],np.exp(-.1/tau)-np.exp(-1.1/tau)+1-np.exp(-.1/tau))
        self.assertAlmostEqual(x.hsum[1],1-np.exp(-.8/tau))
        f=Fit(np.array([1.,2.]),np.array([[.2,.1],[.3,.2]]),())
        manual=np.log(2+.3*np.exp(-.3/tau)/tau)+np.log(1+.2*np.exp(-1/tau)/tau+.1*np.exp(-.7/tau)/tau)-3-f.alpha.sum(axis=0)@x.hsum
        self.assertAlmostEqual(score(x,f,discrete=False),manual)
    def test_continuous_reject_ties(self):
        with self.assertRaises(ValueError):continuous_data([.1,.1],[0,1],2,.2,0,1)
    def test_poisson_known_mle(self):
        x=Data(np.array([[1,0],[0,3],[2,0]]),np.zeros((3,2)),20,np.zeros(2))
        m=fit(x,'constant');np.testing.assert_allclose(m.base,[3/20,3/20]);np.testing.assert_equal(m.alpha,0)
    def test_recovery_and_stability_small(self):
        b=simulate_discrete(123,150,20,base=np.array([5.,5.]),alpha=np.array([[.4,.1],[.1,.4]]),tau=.2)
        d=design(b,.2);tr=d.segment(10,100);te=d.segment(100,150)
        f=fit(tr);p=fit(tr,'constant')
        self.assertLessEqual(f.row_max,CAP+1e-7);self.assertLess(f.rho,1.)
        self.assertGreater(score(te,f),score(te,p))
        diag=fit(tr,'diagonal');self.assertEqual(diag.alpha[0,1],0)
        activity=fit_activity(d,10,100);self.assertLess(activity.rho,1)
    def test_activity_proportions(self):
        b=simulate_discrete(42,50,20);d=design(b,.1);m=fit_activity(d,0,40)
        np.testing.assert_allclose(m.alpha[:,0],m.alpha[:,1])
        self.assertLess(m.rho,1.)
    def test_simulation_determinism(self):
        t,m=simulate_continuous(42,20);u,n=simulate_continuous(42,20)
        np.testing.assert_equal(t,u);np.testing.assert_equal(m,n);self.assertTrue(np.all(np.diff(t)>0))
    def test_constant_residual_acf(self):
        self.assertEqual(acf(np.ones(20)),0)

class MultiScaleTests(unittest.TestCase):
    def test_multiscale_linear_design(self):
        from bisque.hawkes_multiscale import multi_design
        b=Binned(4,2,np.array([0,2,5]),np.array([[1,2],[3,0],[0,2]]))
        d=multi_design(b,(.1,.5))
        np.testing.assert_allclose(d.h,np.c_[design(b,.1).h,design(b,.5).h])
        np.testing.assert_allclose(d.total().h[:,0],design(b,.1).h.sum(axis=1))
    def test_weighted_stability(self):
        from bisque.hawkes_multiscale import multi_design,fit_multi,seconds,fit_activity
        b=simulate_discrete(42,100,20);d=multi_design(b,(.05,.5));m=fit_multi(d.segment(0,80),2)
        self.assertLessEqual(m.weighted_max,CAP+1e-7);self.assertLess(m.rho,1.)
        ll,obs,expect=seconds(d,m,80,100)
        self.assertTrue(np.isfinite(ll).all());self.assertTrue(np.all(expect>0))
        a=fit_activity(d,0,80);self.assertLess(a.rho,1)
        diag=fit_multi(d.segment(0,80),2,'diagonal')
        for mat in diag.matrices:np.testing.assert_allclose(mat,np.diag(np.diag(mat)))
    def test_rescaling_constant_hazard(self):
        from bisque.hawkes_synthetic import rescaled_intervals
        f=Fit(np.array([1.,2.]),np.zeros((2,2)),())
        np.testing.assert_allclose(rescaled_intervals(np.array([.1,.2,.5,1.0]),np.array([0,1,0,1]),f,.5,.15,.6),[.15,.9])
    def test_rescaling_excitation(self):
        from bisque.hawkes_synthetic import rescaled_intervals
        m=Fit(np.array([1.]),np.array([[.5]]),())
        z=rescaled_intervals(np.array([0.,1.]),np.array([0,0]),m,.5,.5,2.)
        self.assertAlmostEqual(z[0],.5+.5*(np.exp(-1)-np.exp(-2)))

class ChronologicalTests(unittest.TestCase):
    def test_later_data_cannot_change_training_fit(self):
        b=simulate_discrete(123,80,20)
        d=design(b,.1);y=b.counts.copy();y[b.idx>=60*20]*=10
        e=design(Binned(20,80,b.idx,y),.1)
        a,z=d.segment(0,60),e.segment(0,60)
        np.testing.assert_equal(a.h,z.h);np.testing.assert_equal(a.hsum,z.hsum)
        f,g=fit(a),fit(z)
        np.testing.assert_equal(f.base,g.base);np.testing.assert_equal(f.alpha,g.alpha)
    def test_multiscale_weighted_bound_equals_similarity_transform(self):
        from bisque.hawkes_multiscale import multi_design,fit_multi
        b=simulate_discrete(43,50,20);d=multi_design(b,(.02,.5));data=d.segment(0,40)
        m=fit_multi(data,2);r=data.y.sum(axis=0)/data.exposure
        B=m.mass*r[None,:]/r[:,None]
        self.assertAlmostEqual(B.sum(axis=1).max(),m.weighted_max)
        self.assertAlmostEqual(max(abs(np.linalg.eigvals(B))),m.rho)
