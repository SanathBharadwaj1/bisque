import unittest,tempfile
from pathlib import Path
from bisque.realdata import inspect

class RealDataTests(unittest.TestCase):
    def test_format_and_aggressor_direction(self):
        with tempfile.TemporaryDirectory() as t:
            m=Path(t)/"m.csv";b=Path(t)/"b.csv"
            m.write_text("1.1,1,5,10,1000000,1\n1.2,4,5,4,1000000,1\n")
            b.write_text("1000100,2,1000000,10\n1000100,2,1000000,6\n")
            r=inspect(m,b)
            self.assertEqual(r["rows"],2);self.assertEqual(r["aggressor_signed_execution_volume"],-4)
            self.assertAlmostEqual(r["mean_positive_spread_dollars"],.01)
    def test_reject_unpaired_files(self):
        with tempfile.TemporaryDirectory() as t:
            m=Path(t)/"m.csv";b=Path(t)/"b.csv"
            m.write_text("1,1,5,3,1000000,1\n");b.write_text("")
            with self.assertRaises(ValueError):inspect(m,b)
    def test_reject_nonmonotone_timestamps(self):
        with tempfile.TemporaryDirectory() as t:
            m=Path(t)/"m.csv";b=Path(t)/"b.csv"
            m.write_text("2,1,5,3,1000000,1\n1,1,6,3,1000000,1\n")
            b.write_text("1000100,2,1000000,10\n1000100,2,1000000,10\n")
            with self.assertRaises(ValueError):inspect(m,b)
