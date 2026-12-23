import unittest
import numpy as np
from .ranking import choose_policy, evaluate, interleave, stability, strategies, POLICIES


class RankingTests(unittest.TestCase):
    def test_skip_duplicate_records(self):
        a,b,c = [0,1,2,3], [0,3,2,1], [2,0,3,1]
        self.assertEqual(interleave([a,b]).tolist(), [0,1,3,2])
        self.assertEqual(interleave([a,b,c]).tolist(), [0,2,1,3])

    def test_ties_follow_source_id(self):
        result = strategies(np.zeros((4,2)), np.zeros(4), [8,3,2,5])
        for seq in result.values():
            self.assertEqual(seq.tolist(), [2,1,3,0])

    def test_fusion_uses_positions_and_unique_budgets(self):
        rng = np.random.default_rng(40)
        values = rng.normal(size=(70,3))
        ids = np.arange(70)[::-1]
        queues = strategies(values[:,:2], values[:,2], ids)
        for seq in queues.values():
            self.assertEqual(sorted(seq), list(range(70)))
        for k in (10,60):
            scores = [sum(1/(k+1+int((col > col[i]).sum())) for col in values.T)
                      for i in range(70)]
            expected = sorted(range(70), key=lambda i:(-scores[i],ids[i]))
            self.assertEqual(queues[f"RRF{k}"].tolist(), expected)
        y = (ids < 10).astype(int)
        for name,r in evaluate(queues,y,ids).items():
            for k,summary in r["budgets"].items():
                self.assertEqual(summary["found"], y[queues[name][:int(k)]].sum())

    def test_bad_scores_or_ids(self):
        with self.assertRaises(ValueError):
            strategies(np.zeros((2,2)), [0,np.nan], [1,2])
        with self.assertRaises(ValueError):
            strategies(np.zeros((2,2)), [0,1], [1,1])

    def test_policy_selection_and_tie_preference(self):
        def row(n):
            return dict(ap=.2, budgets={str(k):dict(found=n) for k in (10,23,40)})
        scores = {name:row(2) for name in POLICIES}
        self.assertEqual(choose_policy([dict(scores=scores)]), "Merged")
        scores["RRF60"]["budgets"]["23"]["found"] = 3
        self.assertEqual(choose_policy([dict(scores=scores)]), "RRF60")

    def test_membership_stability(self):
        a = np.arange(40)
        result = stability([dict(test=a),dict(test=a[::-1])], (a<3).astype(int))["test"]
        self.assertEqual(result["10"]["hits"], [3,0])
        self.assertEqual(result["10"]["mean_jaccard"], 0.)
        self.assertEqual(result["40"]["mean_jaccard"], 1.)

    def test_small_training_prefix(self):
        import pandas as pd
        from .ranking import fit_prefix, model
        x = pd.DataFrame(np.random.default_rng(40).normal(size=(80,590)), columns=model.COLUMNS)
        x.iloc[:,60:] = 0.
        bundle = fit_prefix(x.iloc[:70], (np.arange(70)%9 == 0).astype(int))
        self.assertEqual(len(bundle["eligible"]),60)
        self.assertEqual(model.scores(bundle,x.iloc[70:]).shape,(10,2))
