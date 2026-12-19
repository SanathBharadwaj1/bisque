"""The extra development check stays separate from the primary validation."""
from pathlib import Path
import unittest

from bisque.development_check import summarize
from bisque.verify import rows

ROOT = Path(__file__).resolve().parents[1]


class DevelopmentCheckTests(unittest.TestCase):
    def setUp(self):
        self.table = rows(ROOT / "results/v07/development_nb2.csv")

    def test_aggregate_against_previous_development_scores(self):
        result = summarize(self.table, ROOT)
        overall = result["models"]["cross"]
        self.assertEqual(overall["marks"], 1641945)
        self.assertAlmostEqual(overall["reduction_pct"], 56.8389703, places=6)
        self.assertEqual(result["directed_cells_improved"], 8)
        self.assertEqual(set(result["directed_by_date"]), {"20250306", "20250307"})

    def test_changed_interval_mask_raises(self):
        self.table[0]["marks"] = "1"
        with self.assertRaisesRegex(ValueError, "different scored marks"):
            summarize(self.table, ROOT)

    def test_changed_baseline_raises(self):
        self.table[0]["poisson_nll"] = "10"
        with self.assertRaisesRegex(ValueError, "Poisson reconciliation"):
            summarize(self.table, ROOT)

