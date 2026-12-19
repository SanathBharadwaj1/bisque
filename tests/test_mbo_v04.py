import csv,json,subprocess,tempfile,unittest,shutil
from pathlib import Path
import numpy as np
from bisque.mbo_control import Kernel,solve,Day,evaluate_policy,H,LIMIT,paired_blocks
from bisque.hawkes import Binned
from bisque.hawkes_multiscale import MultiFit
from bisque.mbo_forecast import intensity_at

HEADER='ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,price,size,channel_id,order_id,flags,ts_in_delta,sequence,symbol'
def row(t,action,side,price,qty,oid,seq,flags=128):
    timestamp='2025-02-03T'+t+'Z'
    return ','.join(map(str,[timestamp,timestamp,160,2,38,action,side,price,qty,0,oid,flags,0,seq,'AAPL']))

@unittest.skipUnless(shutil.which('g++'),'C++20 compiler required')
class MBOReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.exe=cls.root/'replay'
        source=Path(__file__).resolve().parents[1]/'cpp/mbo_replay.cpp'
        subprocess.run(['g++','-std=c++20','-O2',str(source),'-o',str(cls.exe)],check=True,capture_output=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def run_rows(self,lines):
        pre=self.root/'test';r=subprocess.run([str(self.exe),str(pre),'--partial'],input=HEADER+'\n'+'\n'.join(lines)+'\n',text=True,capture_output=True)
        return r,pre
    def base(self):
        return [row('09:00:00.000000000','R','N','',0,0,0,8),
                row('14:34:59.800000000','A','B','100.000000000',10,1,1),
                row('14:34:59.800000100','A','A','101.000000000',10,2,2)]
    def test_exact_ahead_and_dedup(self):
        L=self.base()+[
            row('14:35:00.010000000','A','B','100.000000000',10,3,3),
            row('14:35:00.020000000','C','B','100.000000000',10,1,4),
            row('14:35:00.030000000','T','A','100.000000000',10,0,5,0),
            row('14:35:00.030000000','F','B','100.000000000',10,3,5,0),
            row('14:35:00.030000000','C','B','100.000000000',10,3,5),
            row('14:35:00.400000000','A','B','100.000000000',5,4,6),
            row('14:35:00.600000000','A','B','99.000000000',5,5,7)]
        r,p=self.run_rows(L);self.assertEqual(r.returncode,0,r.stderr)
        d=json.loads(p.with_suffix('.diag.json').read_text())
        self.assertEqual(d['executions'],1);self.assertEqual(d['other'],0);self.assertEqual(d['cancels'],1)
        with p.with_suffix('.grid.csv').open() as stream:
            g=list(csv.DictReader(stream))
        self.assertEqual(g[0]['s0b'],'3');self.assertEqual(g[0]['s5b'],'3')
        self.assertEqual(g[0]['s25b'],'7');self.assertEqual(g[0]['next_bq'],'5')
    def test_unknown_cancel_fails(self):
        r,_=self.run_rows(self.base()+[row('14:35:00.010000000','C','B','100.000000000',1,999,3)])
        self.assertNotEqual(r.returncode,0);self.assertIn('unknown order',r.stderr)
    def test_duplicate_add_fails(self):
        r,_=self.run_rows(self.base()+[row('14:35:00.010000000','A','B','100.000000000',1,1,3)])
        self.assertNotEqual(r.returncode,0)
    def test_incomplete_fill_fails(self):
        r,_=self.run_rows(self.base()+[row('14:35:00.010000000','F','B','100.000000000',1,1,3)])
        self.assertNotEqual(r.returncode,0);self.assertIn('fill without decrement',r.stderr)
    def test_complete_multisequence_event(self):
        L=self.base()+[
            row('14:35:00.010000000','C','B','100.000000000',10,1,3,0),
            row('14:35:00.010000000','A','B','99.000000000',5,3,3,0),
            row('14:35:00.010000000','A','B','100.000000000',4,4,4),
            row('14:35:00.600000000','A','B','98.000000000',5,5,5)]
        r,p=self.run_rows(L);self.assertEqual(r.returncode,0,r.stderr)
        with p.with_suffix('.grid.csv').open() as stream:
            g=list(csv.DictReader(stream))
        self.assertEqual(g[0]['next_bq'],'4')
    def test_regular_reset_fails(self):
        r,_=self.run_rows(self.base()+[row('14:35:00.010000000','R','N','',0,0,3)])
        self.assertNotEqual(r.returncode,0)

class DecisionTests(unittest.TestCase):
    def test_exact_one_step_terminal_value(self):
        p=np.zeros((1,1,4));p[0,0,2]=1
        k=Kernel(p,np.zeros_like(p),p*2,p*.5,np.ones(1))
        ch,v=solve(k,fee=0,risk=0,horizon=1)
        self.assertAlmostEqual(v[1,LIMIT,0],1.5)
        self.assertEqual(ch[1,LIMIT,0],1)
        self.assertEqual(ch[1,2*LIMIT,0],0)
    def test_ledger_and_abstain(self):
        N=H;grid=np.zeros((N,15),dtype=int)
        grid[0,11]=3;grid[1,12]=3
        mid=np.ones(N)*100.;next_mid=mid.copy();half=np.ones(N)
        d=Day('fixture',grid,np.zeros((N,4)),np.ones(N,bool),mid,next_mid,half,half)
        ep=evaluate_policy(d,'symmetric',None,np.zeros(N,int),5,0)
        self.assertAlmostEqual(ep[0,0],2.)
        self.assertAlmostEqual(ep[0,1],1.99)
        np.testing.assert_equal(evaluate_policy(d,'abstain',None,np.zeros(N,int),5,0),np.zeros((1,7)))
    def test_bootstrap_identical_difference(self):
        np.testing.assert_allclose(paired_blocks([np.ones(20)*.3,np.ones(20)*.3],draws=25),[.3,.3,.3])
    def test_causal_intensity_at_boundary(self):
        b=Binned(10,2,np.array([1,2,3]),np.array([[2,4],[1,1],[9,9]]))
        m=MultiFit(np.array([.2,.3]),np.array([[[.3,.1],[.2,.3]]]),.5,())
        a=intensity_at(b,m,(.2,),np.array([2,3]))
        b.counts[-1]*=100
        np.testing.assert_equal(a,intensity_at(b,m,(.2,),np.array([2,3])))
