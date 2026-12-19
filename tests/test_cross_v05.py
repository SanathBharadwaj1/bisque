import io,tempfile,unittest,zipfile
from pathlib import Path
import numpy as np
from scipy.optimize import approx_fprime
from bisque.mbo_cross_ingest import SplitReader,open_seconds
from bisque.cross_hawkes import history,pool_matrix,objective,fit,segments,D,TAUS,CAP

class CrossIngestTests(unittest.TestCase):
    def test_split_zip_random_access(self):
        with tempfile.TemporaryDirectory() as td:
            buf=io.BytesIO()
            files={'one':b'ab'*97,'two':b'cd'*155}
            with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
                for name,data in files.items():z.writestr(name,data)
            paths=[];data=buf.getvalue()
            for i in range(0,len(data),11):
                p=Path(td)/str(i);p.write_bytes(data[i:i+11]);paths.append(p)
            with SplitReader(paths) as reader,zipfile.ZipFile(reader) as z:
                self.assertEqual(z.read('one'),files['one'])
                self.assertEqual(z.read('two'),files['two'])
                self.assertIsNone(z.testzip())
    def test_dst(self):
        self.assertEqual(open_seconds('20250307'),52200)
        self.assertEqual(open_seconds('20250310'),48600)
        self.assertEqual(open_seconds('20251103'),52200)

class CrossLikelihoodTests(unittest.TestCase):
    def test_history_no_leakage(self):
        y=np.zeros((10,D));y[4,0]=10.
        h=history(y)
        self.assertTrue(np.all(h[:5]==0))
        self.assertTrue(np.all(h[5,:,0]>0))
        self.assertTrue(np.all(h[:,:,1:]==0))
        changed=y.copy();changed[7:]*=100;changed[7,1]=10000
        np.testing.assert_array_equal(history(changed)[:8],h[:8])
    def test_pool_masks(self):
        for i in range(D):
            own=pool_matrix(i,'own');pool=pool_matrix(i,'pooled_external');full=pool_matrix(i,'cross')
            self.assertEqual(own.shape,(32,8))
            self.assertEqual(pool.shape,(32,12))
            np.testing.assert_equal(full,np.eye(32))
            np.testing.assert_allclose(pool.sum(axis=0),1)
            self.assertEqual(np.count_nonzero(pool[:,2]),6)
    def test_gradient_matches_finite_difference(self):
        rng=np.random.default_rng(53)
        h=rng.uniform(.1,2,(130,7));y=rng.poisson(3,130);seg=np.arange(130)%13;nseg=np.bincount(seg,minlength=13)
        # All bins used in hsum and nseg; nonempty subset for log term.
        x=np.r_[np.ones(13),np.ones(7)*.08]
        args=(h[y>0],y[y>0],seg[y>0],h.sum(axis=0),nseg,2.5)
        val,grad=objective(x,*args)
        num=approx_fprime(x,lambda t:objective(t,*args)[0],1e-6)
        np.testing.assert_allclose(grad,num,atol=2e-6)
    def test_stability_and_baseline(self):
        rng=np.random.default_rng(25)
        y=rng.poisson(np.linspace(.2,2,D),(650,D))
        h=history(y);seg=np.arange(len(y))%13
        for mode in ('seasonal','pooled_external'):
            m=fit(y,h,seg,mode)
            self.assertGreaterEqual(m.rho,0)
            self.assertLessEqual(m.rho,CAP+1e-6)
            self.assertLessEqual(m.cap,CAP+1e-6)
            self.assertTrue(np.all(m.base>0))
            self.assertTrue(np.all(m.kernels>=0))

import subprocess,shutil,json
@unittest.skipUnless(shutil.which('g++'),'C++20 compiler required')
class ReplayV05Tests(unittest.TestCase):
    def test_dst_and_100ms_counts(self):
        with tempfile.TemporaryDirectory() as root:
            exe=Path(root)/'replay';pref=Path(root)/'result'
            src=Path(__file__).resolve().parents[1]/'cpp/mbo_replay_v05.cpp'
            subprocess.run(['g++','-std=c++20','-O2',str(src),'-o',str(exe)],check=True,capture_output=True)
            header='ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,price,size,channel_id,order_id,flags,ts_in_delta,sequence,symbol'
            def row(t,act,side,px,qty,idx,seq,flag=128):
                stamp='2025-03-10T'+t+'Z'
                return ','.join(map(str,[stamp,stamp,160,2,38,act,side,px,qty,0,idx,flag,0,seq,'AAPL']))
            lines=[row('05:00:00.000000000','R','N','',0,0,0,8),
                   row('13:29:59.900000000','A','B','100.000000000',10,1,1),
                   row('13:29:59.900000001','A','A','101.000000000',10,2,2),
                   row('13:30:00.099999999','A','B','100.000000000',5,3,3),
                   row('13:30:00.100000000','A','A','101.000000000',4,4,4),
                   row('13:35:00.600000000','A','B','99.000000000',4,5,5)]
            res=subprocess.run([str(exe),str(pref),'48600','--partial'],input=header+'\n'+'\n'.join(lines)+'\n',text=True,capture_output=True)
            self.assertEqual(res.returncode,0,res.stderr)
            counts=np.loadtxt(pref.with_suffix('.counts.csv'),skiprows=1,delimiter=',',dtype=int)
            self.assertEqual(counts[0,0],0);self.assertEqual(counts[0,1],1)
            self.assertEqual(counts[1,0],1);self.assertEqual(counts[1,2],1)
            d=json.loads(pref.with_suffix('.diag.json').read_text());self.assertEqual(d['regular_events'],3)
            g=np.loadtxt(pref.with_suffix('.grid.csv'),skiprows=1,delimiter=',',dtype=np.int64,ndmin=2)
            self.assertEqual(g[0,0],48900*10**9)
            self.assertEqual(g[0,3],15);self.assertEqual(g[0,4],14)
