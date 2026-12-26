"""Deterministic identities for the post-hoc Poisson diagnostic."""
import csv
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from attribution import reconcile, split


class Decomposition(unittest.TestCase):
    def test_only_scale(self):
        volume, timing = split([0, 3], [2, 4], [1, 2])
        self.assertLess(volume, 0)
        self.assertAlmostEqual(timing, 0)

    def test_only_time(self):
        volume, timing = split([0, 3], [1, 2], [2, 1])
        self.assertAlmostEqual(volume, 0)
        self.assertGreater(timing, 0)

    def test_all_empty(self):
        self.assertEqual(split([0, 0], [1, 2], [2, 2]), (1, 0))

    def test_antisymmetry(self):
        a = split([3, 6], [2, 1], [3, 1])
        b = split([3, 6], [3, 1], [2, 1])
        for left, right in zip(a, b):
            self.assertAlmostEqual(left, -right)

    def test_nonpositive(self):
        with self.assertRaises(ValueError):
            split([3], [0], [3])

    def test_modified_attribution(self):
        daily = json.loads((HERE/'results.json').read_text())['original_protocol']['daily']
        with (HERE/'tables/attribution.csv').open() as f:
            rows = list(csv.DictReader(f))
        reconcile(rows, daily, False)
        rows[0]['timing_nats'] = float(rows[0]['timing_nats']) + 0.01
        with self.assertRaises(ValueError):
            reconcile(rows, daily, False)


if __name__ == '__main__':
    unittest.main()
