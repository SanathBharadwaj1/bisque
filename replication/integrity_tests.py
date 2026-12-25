"""Negative controls for the aggregate verifier. Run with python3 integrity_tests.py."""
import unittest
from verify_totals import read,verify
class Guardrails(unittest.TestCase):
    def setUp(self):
        self.card=read('results.json')
        self.rows=read('inventory.json')
    def check(self):verify(self.card,self.rows,False)
    def test_original(self): self.check()
    def test_duplicate_file(self):
        self.rows[0]['member_sha256']=self.rows[1]['member_sha256']
        self.assertRaises(ValueError,self.check)
    def test_overlapping_date(self):
        self.card['apple_extension']['daily'][0]['train'].append('20250407')
        self.assertRaises(ValueError,self.check)
    def test_score_change(self):
        self.card['original_protocol']['daily']['20250410']['AAPL']['log_likelihood']['cross_nb2']-=1
        self.assertRaises(ValueError,self.check)
    def test_count_change(self):
        self.card['original_protocol']['daily']['20250603']['NVDA']['marks']+=1
        self.assertRaises(ValueError,self.check)
    def test_mislabeled_statistic(self):
        self.card['original_protocol']['june']['contrasts']['cross_nb2_vs_cross_geometric']['reduction_percent']+=.02
        self.assertRaises(ValueError,self.check)
    def test_dropped_date(self):
        del self.card['original_protocol']['daily']['20250411']
        self.assertRaises(ValueError,self.check)
    def test_mispriced_alert(self):
        self.card['apple_extension']['daily'][5]['burst']['direct_full']['decisions']['4']['fn']+=1
        self.assertRaises(ValueError,self.check)
if __name__=='__main__':unittest.main()
