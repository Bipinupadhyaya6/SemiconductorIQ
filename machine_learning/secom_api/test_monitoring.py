"""No model artifacts or dataset required."""
import unittest
import pandas as pd
import numpy as np

from .drift import changes, reference, score_profile


class DriftTests(unittest.TestCase):
    def setUp(self):
        self.train = pd.DataFrame({"a": [0, 1, 2, 3, 4]*4, "b": [2]*20, "c": [None]*20},
                                  dtype=float)
        self.ref = reference(self.train)

    def test_self_comparison_and_zero_iqr(self):
        d = changes(self.ref, self.train)
        self.assertEqual((d["measurable"], d["distinct_flagged"]), (1, 0))

    def test_exact_thresholds_excluded(self):
        batch = self.train.copy()
        batch["a"] += 2
        batch.loc[:1, "b"] = np.nan
        self.assertEqual(changes(self.ref, batch)["distinct_flagged"], 0)

    def test_two_directions_and_overlap(self):
        batch = self.train.copy()
        batch["a"] -= 5
        batch.loc[:3, "a"] = np.nan
        batch["c"] = 5
        d = changes(self.ref, batch)
        self.assertEqual((d["shift_count"], d["missing_count"], d["distinct_flagged"]), (1, 2, 2))
        self.assertEqual((d["missing_increased"], d["missing_decreased"]), (1, 1))
        self.assertIsNone(d["flagged"][1]["shift_iqr"])
        self.assertLess(d["flagged"][0]["shift_iqr"], -1)

    def test_bad_schema(self):
        for batch in (self.train.iloc[:0], self.train[["c", "a", "b"]]):
            with self.assertRaises(ValueError):
                changes(self.ref, batch)

    def test_profiles(self):
        s = score_profile(np.array([[.1, .2], [.3, .8]]))
        self.assertAlmostEqual(s["classifier"]["median"], .2)
        self.assertAlmostEqual(s["isolation_forest"]["p90"], .74)


if __name__ == "__main__":
    unittest.main()
