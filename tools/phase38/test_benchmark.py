import unittest
import numpy as np
from .benchmark import choose, folds, metrics, order


class BenchmarkTests(unittest.TestCase):
    def test_time_boundaries(self):
        times = np.arange(1096)
        times[495] = 496
        self.assertEqual(list(folds(times)), [(495,696),(696,896),(896,1096)])
        with self.assertRaises(ValueError):
            list(folds(times[::-1]))

    def test_rank_and_ties(self):
        self.assertEqual(order([.3,.4,.4], [0,5,2]).tolist(), [2,1,0])
        with self.assertRaises(ValueError):
            order([np.nan], [2])
        with self.assertRaises(ValueError):
            order([0.,1.], [2,2])

    def test_denominators(self):
        ids = np.arange(235)
        result = metrics((ids < 17).astype(int), -ids, ids)
        self.assertEqual(result["ap"], 1.)
        self.assertEqual(result["pr_auc"], 1.)
        self.assertEqual(result["budgets"]["10"]["missed"], 7)
        self.assertEqual(result["budgets"]["23"]["precision"], 17/23)
        self.assertEqual(result["budgets"]["23"]["random_expected"], 391/235)

    def test_selection_priority(self):
        def score(n, ap):
            return dict(ap=ap, budgets={"23":dict(found=n)})
        first = {"scores":{"a":score(2,.2),"b":score(1,.5)}}
        second = {"scores":{"a":score(0,.1),"b":score(1,.1)}}
        self.assertEqual(choose([first]), "a")
        self.assertEqual(choose([first,second]), "b")
