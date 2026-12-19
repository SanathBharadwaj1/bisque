import io, tempfile, zipfile, unittest
from pathlib import Path
import numpy as np
from bisque.lob import Session,read_streams,read_zip,locate_depth
from bisque.features import feature_matrix,split,trailing_sum,WINDOW
from bisque.softmax import probabilities,loss_gradient,fit,metrics
from bisque.intensity import estimate,score,records
from bisque.fixture import make_session
from bisque.shadow import quote
from bisque.empirical import block_ci

def sess(times,kind,size,side,prices,books):
    n=len(times)
    return Session("fixture","test","x",np.array(times,float),np.array(kind),np.arange(n),np.array(size),np.array(prices),np.array(side),np.array(books,dtype=np.int64).reshape(n,-1,4),True)

class LoaderTests(unittest.TestCase):
    def test_archive_pair(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"f.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("X_message_5.csv","1.001,1,99,10,1000000,1\n")
                z.writestr("X_orderbook_5.csv","1000100,8,1000000,10\n")
            s=read_zip(p)[0]
            self.assertEqual(s.n,1);self.assertEqual(s.mid[0],1000050);self.assertTrue(s.valid[0])
    def test_reject_unpaired(self):
        with self.assertRaises(ValueError):read_streams(io.StringIO("1,1,1,3,100,1\n"),io.StringIO(""),"x","x","x")
    def test_reject_nonmonotone(self):
        with self.assertRaises(ValueError):read_streams(io.StringIO("2,1,1,3,100,1\n1,1,2,3,100,1\n"),io.StringIO("101,4,100,3\n"*2),"x","x","x")
    def test_reject_bad_event(self):
        with self.assertRaises(ValueError):read_streams(io.StringIO("1,9,1,3,100,1\n"),io.StringIO("101,4,100,3\n"),"x","x","x")
    def test_outside_depth_not_zero(self):
        s=sess([0],[1],[4],[1],[100],[[101,5,100,4,102,5,99,9]])
        self.assertIsNone(locate_depth(s,0,1,98))
        self.assertEqual(locate_depth(s,0,1,100),4)
        self.assertEqual(locate_depth(s,0,-1,102),5)
        self.assertEqual(locate_depth(s,0,1,101),0)

class FeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.s=make_session(1234,1000)
    def test_trailing_sums(self):
        np.testing.assert_equal(trailing_sum([1,2,3,4,5],3),[1,3,6,9,12])
    def test_ofi_equal_price_depth(self):
        s=sess([0,1],[1,1],[4,2],[1,1],[100,100],[[101,5,100,4],[101,5,100,6]])
        x=feature_matrix(s)
        self.assertAlmostEqual(x[1,5],2/11)
    def test_ofi_bid_price_improvement(self):
        s=sess([0,1],[1,1],[4,4],[1,1],[100,101],[[102,5,100,4],[102,5,101,4]])
        self.assertAlmostEqual(feature_matrix(s)[1,5],4/9)
    def test_causal_prefix(self):
        s=self.s;k=700
        a=Session(s.name,s.source,s.sha256,s.time[:k],s.kind[:k],s.oid[:k],s.size[:k],s.price[:k],s.side[:k],s.book[:k],True)
        np.testing.assert_allclose(feature_matrix(a),feature_matrix(s)[:k],rtol=0,atol=0)
    def test_split_purges_end(self):
        a,b,c=split(self.s,20);n=self.s.n
        self.assertLess(max(a.idx)+20,int(.6*n));self.assertGreaterEqual(min(b.idx),int(.6*n))
        self.assertLess(max(b.idx)+20,int(.8*n));self.assertGreaterEqual(min(c.idx),int(.8*n))
        self.assertLess(max(c.idx)+20,n)
    def test_labels_follow_sign(self):
        a,b,c=split(self.s)
        for d in (a,b,c):np.testing.assert_equal(d.y,np.sign(self.s.mid[d.idx+20]-self.s.mid[d.idx])+1)
    def test_fixture_deterministic(self):
        self.assertEqual(make_session(7,100).sha256,make_session(7,100).sha256)
    def test_fixture_nontrivial_labels(self):
        s=make_session(43001,2500)
        self.assertEqual(set(split(s)[0].y),{0,1,2})
        self.assertTrue(s.valid.all())

class ModelTests(unittest.TestCase):
    def test_stable_softmax(self):
        p=probabilities(np.array([[1000.,1001.,1002.]]))
        self.assertAlmostEqual(p.sum(),1);self.assertTrue(np.isfinite(p).all())
    def test_gradient_finite_difference(self):
        rng=np.random.default_rng(42);x=np.c_[np.ones(30),rng.normal(size=(30,3))];y=rng.integers(0,3,size=30);w=rng.normal(size=12)*.1
        _,g=loss_gradient(w,x,y,.05)
        fd=[]
        for i in range(len(w)):
            a=w.copy();b=w.copy();a[i]+=1e-6;b[i]-=1e-6
            fd.append((loss_gradient(a,x,y,.05)[0]-loss_gradient(b,x,y,.05)[0])/2e-6)
        np.testing.assert_allclose(g,fd,atol=2e-8)
    def test_fitter_recovers_signal(self):
        rng=np.random.default_rng(1);x=rng.normal(size=(600,1));y=np.digitize(x[:,0],[-.4,.4])
        model=fit(x[:450],y[:450],.01);p=model.predict(x[450:])
        self.assertGreater(metrics(p,y[450:])["accuracy"],.9)
        np.testing.assert_allclose(p.sum(axis=1),1)
    def test_constant_target_refused(self):
        with self.assertRaises(ValueError):fit(np.ones((20,2)),np.zeros(20,int),.01)
    def test_scaler_training_only(self):
        x=np.arange(144,dtype=float).reshape(72,2);y=np.arange(72)%3
        model=fit(x,y,.1);mu=model.mean.copy();model.predict(np.ones((3,2))*10000)
        np.testing.assert_equal(mu,model.mean)
    def test_intensity_exposure(self):
        state=np.array([0,0,1,1]);kind=np.array([0,0,0,1]);dt=np.array([1.,1,5,5])
        rate=estimate(state,kind,dt)
        self.assertGreater(rate[0,0],rate[1,0])
        pooled=estimate(state,kind,dt,pooled=True)
        np.testing.assert_equal(pooled[0],pooled[1]);self.assertTrue(np.isfinite(score(rate,state,kind,dt)))
    def test_intensity_reject_zero_dt(self):
        with self.assertRaises(ValueError):estimate(np.array([0,1]),np.array([0,1]),np.zeros(2))
    def test_intensity_resting_side(self):
        s=sess([0,1,2],[1,4,4],[4,1,1],[1,-1,1],[100,101,100],[[101,5,100,4]]*3)
        _,st,k,dt=records(s)
        np.testing.assert_equal(k,[5,4])
    def test_block_bootstrap_constant(self):
        x=block_ci([np.ones(501)*.2,np.ones(219)*.2],draws=20)
        np.testing.assert_allclose(x,[.2,.2,.2])

class ShadowTests(unittest.TestCase):
    def example(self):
        return sess([0,.01,.02,.03,.11],[1,2,4,4,1],[10,6,5,5,10],[1,1,1,1,1],[100]*5,
                    [[101,10,100,10],[101,10,100,4],[101,10,100,3],[101,10,100,3],[101,10,100,10]])
    def test_cancellation_sensitivity(self):
        s=self.example()
        opt=quote(s,0,1,0,cancel_credit=True,markout_horizon=1)
        pess=quote(s,0,1,0,cancel_credit=False,markout_horizon=1)
        self.assertEqual(opt.status,"shadow_filled");self.assertEqual(opt.fill_index,2)
        self.assertEqual(pess.status,"expired")
    def test_exact_queue_consumption_does_not_fill(self):
        s=sess([0,.01,.2],[1,4,1],[5,5,2],[1,1,1],[100]*3,[[101,2,100,5],[101,2,100,2],[101,2,100,4]])
        self.assertEqual(quote(s,0,1,0).status,"expired")
    def test_hidden_execution_ignored(self):
        s=sess([0,.01,.2],[1,5,1],[5,99,2],[1,1,1],[100]*3,[[101,2,100,5]]*3)
        self.assertEqual(quote(s,0,1,0).status,"expired")
    def test_stale_activation_rejected(self):
        s=sess([0,.01,.2],[1,1,1],[5,5,2],[1,-1,1],[100,100,100],[[101,2,100,5],[100,2,99,5],[100,2,99,5]])
        self.assertEqual(quote(s,0,1,25).status,"stale_at_activation")
    def test_no_market_data_after_activation_censored(self):
        s=sess([0,.01],[1,1],[5,2],[1,1],[100,100],[[101,2,100,5]]*2)
        self.assertEqual(quote(s,0,1,25).status,"censored_end")
    def test_markout_calculation(self):
        s=sess([0,.01,.02,.2],[1,4,1,1],[2,3,2,2],[1,1,1,1],[100,100,100,100],
               [[101,2,100,2],[101,2,100,2],[102,2,101,2],[102,2,101,2]])
        r=quote(s,0,1,0,markout_horizon=1)
        self.assertEqual(r.status,"shadow_filled");self.assertAlmostEqual(r.markout_bps,150)

class AdditionalSafetyTests(unittest.TestCase):
    def test_halt_interval(self):
        s=sess(list(range(7)),[1,7,1,7,1,7,1],[1]*7,[1]*7,
               [100,-1,100,0,100,1,100],[[101,5,100,4]]*7)
        np.testing.assert_equal(s.valid,[True,False,False,False,False,False,True])
    def test_duplicate_depth_refused(self):
        from bisque.lob import validate_sessions
        a=make_session(42,100);b=make_session(43,100)
        a.name='AAPL_2012-06-21_34200_57600_5'
        b.name='AAPL_2012-06-21_34200_57600_10'
        with self.assertRaises(ValueError):validate_sessions([a,b])
    def test_custom_clock_split(self):
        s=make_session(43001,2500)
        a,b,c=split(s,cuts=(0,1250,1900,2500))
        self.assertLess(max(a.idx)+20,1250);self.assertGreaterEqual(min(b.idx),1250)
        self.assertLess(max(b.idx)+20,1900);self.assertGreaterEqual(min(c.idx),1900)
    def test_balanced_accuracy_not_dominated_by_flat(self):
        from bisque.diagnostic import evaluate
        y=np.array([0,1,1,1,1,1,2]);p=np.tile([.1,.8,.1],(len(y),1))
        result=evaluate(p,y)
        self.assertAlmostEqual(result['accuracy'],5/7)
        self.assertAlmostEqual(result['balanced_accuracy'],1/3)
