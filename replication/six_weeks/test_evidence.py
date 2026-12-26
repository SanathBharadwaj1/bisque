"""Failure cases for the public evidence and post-score benchmarks."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from benchmarks import alternatives
from verify import EVIDENCE, validate_rows, check_summary, binary


class Evidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in (EVIDENCE/'daily.jsonl').read_text().splitlines()]
        self.summary = json.loads((EVIDENCE/'summary.json').read_text())

    def test_repeated_date(self):
        self.rows[-1] = self.rows[0]
        self.assertRaises(ValueError, validate_rows, self.rows)

    def test_nonfinite_score(self):
        self.rows[-1]['scores']['300']['cross_nb2'][1] = float('nan')
        self.assertRaises(ValueError, validate_rows, self.rows)

    def test_missing_model(self):
        del self.rows[0]['scores']['300']['own_activity_only']
        self.assertRaises(ValueError, validate_rows, self.rows)

    def test_zero_count(self):
        self.rows[3]['marks'][0] = 0
        self.assertRaises(ValueError, validate_rows, self.rows)

    def test_changed_likelihood(self):
        self.rows[7]['scores']['300']['cross_nb2'][2] -= 1.
        self.assertRaises(ValueError, check_summary, self.rows, self.summary)

    def test_activity_identity(self):
        self.rows[2]['scores']['300']['cross_activity_only'][2] -= 1.
        self.assertRaises(ValueError, binary, self.rows, EVIDENCE/'binary.csv', self.summary)

    def test_duplicate_gate(self):
        lines = (EVIDENCE/'binary.csv').read_text().splitlines()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'tamper.csv'
            path.write_text('\n'.join(lines + [lines[1]]))
            self.assertRaises(ValueError, binary, self.rows, path, self.summary)

    def test_response_lag(self):
        p = np.full((20, 2), .25)
        y = np.zeros_like(p)
        base = alternatives(y, p)
        y[5:, 0] = 4
        for old, new in zip(base, alternatives(y, p)):
            np.testing.assert_array_equal(old[:6], new[:6])
            np.testing.assert_array_equal(old[:, 1], new[:, 1])
            self.assertGreater(new[6, 0], old[6, 0])

    def test_explicit_prior_history(self):
        rng = np.random.default_rng(17)
        y = rng.poisson(.8, size=(45, 2))
        p = rng.uniform(.01, .99, size=y.shape)
        tail, adjusted = alternatives(y, p)
        for t in range(len(y)):
            weights = 2 ** (-np.arange(t)[::-1] / 600.)
            a, b = weights @ (y[:t] > 0), weights @ p[:t]
            scale = ((100+a)/(100+weights.sum()-a)) / ((100+b)/(100+weights.sum()-b))
            np.testing.assert_allclose(tail[t], (.5+a)/(1+weights.sum()))
            np.testing.assert_allclose(adjusted[t], scale*p[t]/(1-p[t]+scale*p[t]))


if __name__ == '__main__':
    unittest.main()
