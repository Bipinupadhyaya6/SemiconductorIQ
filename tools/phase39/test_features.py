import unittest

import numpy as np
import pandas as pd

from .features import drift, fit_features, predict, stability, transform


class FeatureTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(39)
        self.x = pd.DataFrame(rng.normal(size=(120, 12)), columns=[f"s{i}" for i in range(12)])
        self.x["rare"] = np.nan
        self.x.loc[::5, "rare"] = 2.
        self.x["constant"] = 3.
        self.y = (np.arange(120) % 8 == 0).astype(int)

    def test_rare_mask_and_products(self):
        cfg = fit_features(self.x, self.y)
        data = transform(self.x, cfg)
        self.assertEqual(data["Raw"].shape[1], 12)
        self.assertEqual(data["Products"].shape[1], 12+28)
        self.assertEqual(data["Missing"]["absent_rare"].sum(), 96)
        self.assertNotIn("constant", data["Raw"])
        a,b = cfg["top"][:2]
        z = ((self.x[cfg["top"]]-cfg["center"])/cfg["scale"]).clip(-5,5)
        np.testing.assert_allclose(data["Products"][f"prod_{a}_{b}"], z[a]*z[b])

    def test_future_rows_cannot_change_earlier_features(self):
        cfg = fit_features(self.x.iloc[:80], self.y[:80])
        future = self.x.iloc[80:].copy()
        before = transform(future, cfg)
        future.iloc[1:] = 1e8
        after = transform(future, cfg)
        for k in before:
            pd.testing.assert_frame_equal(before[k].iloc[:1], after[k].iloc[:1])

    def test_drift_and_flat_sensor(self):
        a = pd.DataFrame({"flat":[1.]*100, "jump":np.arange(100.), "mask":np.arange(100.)})
        b = a.copy()
        b["jump"] += 100
        b.loc[:9, "mask"] = np.nan
        d = drift(a,b)
        self.assertEqual(d["flagged"], ["jump","mask"])
        self.assertEqual(d["unmeasurable"],1)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            predict(self.x,self.y,self.x.iloc[:10])
        with self.assertRaises(ValueError):
            fit_features(self.x,self.y*0)

    def test_stability(self):
        windows = [dict(features=dict(top=list(s))) for s in ("ab","ac","ab")]
        self.assertEqual(stability(windows), dict(always_selected=["a"], pairwise_jaccard=[1/3,1,1/3]))
