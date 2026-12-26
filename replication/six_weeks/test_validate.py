import subprocess as sp
import tempfile,unittest
from pathlib import Path
from validate import HERE, WEEKS, days, summarize

class Protocol(unittest.TestCase):
    def test_calendar(self):
        from datetime import date
        ds=[d for w in WEEKS for d in days(w)]
        self.assertEqual(len(set(ds)),30)
        for w in WEEKS:
            t=date.fromisoformat(w[:4]+'-'+w[4:6]+'-'+w[6:])
            self.assertTrue(8<=t.day<=14 and t.weekday()==0)
    def test_rule(self):
        rows=[dict(date=d,fills=10,delta=1.) for w in WEEKS for d in days(w)]
        self.assertTrue(summarize(rows,WEEKS)['consistency_rule'])
        rows[0]['delta']=-25
        a=summarize(rows,WEEKS)
        self.assertGreater(a['gain_nats_per_fill'],0)
        self.assertFalse(a['consistency_rule'])
        with self.assertRaises(ValueError):summarize(rows[:-1],WEEKS)
        with self.assertRaises(ValueError):summarize(rows[:-1]+rows[:1],WEEKS)
    def test_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'checker'
            sp.run(['c++','-O2','-std=c++20',str(HERE/'session_check.cpp'),'-o',str(exe)],check=True)
            for d,h in [('2025-07-14',13),('2025-10-13',13),('2025-11-10',14),('2025-12-08',14)]:
                header='ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,price,size,channel_id,order_id,flags,ts_in_delta,sequence,symbol'
                times=[f'{h}:29:59.999999999',f'{h}:30:00.000000000',f'{h}:32:00.000000000',f'{h+6}:59:59.999999999',f'{h+7}:00:00.000000000']
                inp=[header]+[f'{d}T{t}Z,0,0,0,0,F,B,100,1,0,2,0,0,1,AAPL' for t in times]
                data=sp.check_output([str(exe),'AAPL',d,str(h*3600+1800)],input=('\n'.join(inp)+'\n').encode()).splitlines()
                self.assertEqual(data[0],b'5 5 0 2 0')
                self.assertEqual([i for i,line in enumerate(data[1:]) if line!=b'0 0'],[0,1200,233999])
if __name__=='__main__':unittest.main()
