from pathlib import Path
import shutil
import tempfile
import unittest
import numpy as np
from scipy.stats import nbinom

from bisque.cross_hawkes import Model
from bisque.matched import endpoints, mixture, fit_weight, estimate, apple_mean
from bisque.verify import verify, read
from bisque.replay_check import same, compare_full

ROOT = Path(__file__).resolve().parents[1]


class DependenceTests(unittest.TestCase):
    def test_endpoints_and_mixture_preserve_both_marginals(self):
        y = np.indices((65, 65)).reshape(2, -1).T
        mu = np.broadcast_to([1.0, 2.0], y.shape)
        a, b = endpoints(y, mu, 3.)
        for w in (0, .1, .7, 1):
            p = np.exp(mixture(a, b, w)).reshape(65, 65)
            self.assertAlmostEqual(p.sum(), 1, places=11)
            for j in (0, 1):
                expected = nbinom.pmf(np.arange(65), 3., 3./(3. + mu[0, j]))
                np.testing.assert_allclose(p.sum(axis=1-j), expected, atol=1e-12)
            cov = (p.ravel() * (y[:, 0] - 1) * (y[:, 1] - 2)).sum()
            self.assertAlmostEqual(cov, w * 2/3, places=10)

    def test_synthetic_weight_recovery(self):
        rng = np.random.default_rng(2307)
        mu = np.broadcast_to([3.0, 4.0], (40000, 2))
        shocks = rng.gamma(1.6, 1/1.6, size=mu.shape)
        use_shared = rng.random(len(mu)) < .42
        shocks[use_shared, 1] = shocks[use_shared, 0]
        y = rng.poisson(shocks * mu)
        params = estimate(y, mu)
        self.assertAlmostEqual(params["marginal_shape"], 1.6, delta=.08)
        self.assertAlmostEqual(params["shared_weight"], .42, delta=.035)

    def test_weight_can_hit_boundaries(self):
        x = np.array([-3., -1., -2.])
        self.assertEqual(fit_weight(x, x - 1), 0)
        self.assertEqual(fit_weight(x - 1, x), 1)

    def test_extreme_log_probability(self):
        a, b = np.array([-3000.]), np.array([-4500.])
        self.assertAlmostEqual(mixture(a, b, .5)[0], a[0] - np.log(2))

    def test_invalid_mixture(self):
        for w in (-1, 1.1, np.nan):
            with self.assertRaises(ValueError):
                mixture(np.zeros(1), np.zeros(1), w)

    def test_non_integer_counts_rejected(self):
        with self.assertRaises(ValueError):
            endpoints(np.array([[1., 1.2]]), np.ones((1, 2)), .4)

    def test_apple_requires_no_external_input(self):
        k = np.zeros((4, 8, 8))
        k[0, 1, 5] = .0001
        model = Model("cross", np.ones(8), np.ones((13, 8)), k, [])
        with self.assertRaises(ValueError):
            apple_mean(model, np.ones((10, 2)))

    def test_apple_lag_and_compatibility(self):
        m = read(ROOT / "results/v05/development_models.json")["models"]["own"]
        model = Model("own", np.array(m["rates"]), np.array(m["base"]), np.array(m["kernels"]), [])
        counts = np.random.default_rng(44).poisson(1., size=(500, 8))
        v = apple_mean(model, counts[:, :2])
        np.testing.assert_allclose(v, model.predict(counts)[:, :2], rtol=1e-12)
        counts[217:] += 100
        np.testing.assert_array_equal(v[:218], apple_mean(model, counts[:, :2])[:218])


class ArchiveTests(unittest.TestCase):
    def test_aggregate_reconstruction(self):
        report = verify(ROOT)
        self.assertAlmostEqual(report["reduction_pct"], 52.220666775, places=8)
        self.assertEqual(report["mean_comparisons"]["pooled_external"]["wins"], 3)
        self.assertAlmostEqual(report["target_attribution"]["MSFT"]["share_of_net"], .925024, places=5)
        self.assertAlmostEqual(report["apple_mixture_gain"], .00207385, places=7)

    def test_missing_calibration_or_model_cannot_silently_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = read(ROOT / "results/v04/freeze_manifest.json")["files"]
            for name in (*files, "results/v04/freeze_manifest.json", "research/PROTOCOL_V06.md",
                         "results/v05/development_models.json", "results/v06/pre_replay_lock.json",
                         "results/v06/gamma_calibration.json"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / name, root / name)
            with (root / "results/v05/development_models.json").open("a") as f:
                f.write(" ")
            with self.assertRaisesRegex(ValueError, "model hashes"):
                verify(root)

    def test_missing_or_changed_records(self):
        with self.assertRaises(ValueError):
            same([1, 2], [1], "missing")
        with self.assertRaises(ValueError):
            same({"n": "4194305"}, {"n": "4194304"}, "unequal counts")
        with self.assertRaises(ValueError):
            same({"x": .01}, {"x": .0101}, "changed score")
        same({"x": .01}, {"x": .01000001}, "numeric tolerance")

    def test_matched_release_receipt(self):
        a = read(ROOT / "results/v07/replay_receipt.json")
        known = {}
        for stage in ("v04", "v05", "v06"):
            for r in read(ROOT / f"results/{stage}/replay_diagnostics.json"):
                known[r["date"], r["symbol"]] = r
        self.assertEqual(len({(r["date"], r["symbol"]) for r in a["sources"]}), 35)
        for r in a["sources"]:
            ref = known[r["date"], r["symbol"]]
            self.assertEqual(r["member_sha256"], ref["member_sha256"])
            self.assertEqual(r["records"], ref["raw_rows"])
        self.assertEqual(sum(r["records"] for r in a["sources"]), 431970547)
        self.assertEqual(sum(r["book_checks"] for r in a["sources"]), 55)

    def test_full_comparator_detects_modified_value(self):
        source = ROOT / "results/v06"
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "full"
            shutil.copytree(source, target)
            compare_full(target, source)
            f = target / "distribution_scores.csv"
            f.write_text(f.read_text().replace("771210", "771200", 1))
            with self.assertRaises(ValueError):
                compare_full(target, source)
