"""Check the integration adapter without importing the team's real startup code."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from fastapi import FastAPI
import numpy as np
import pandas as pd
from backend.secom_team import attach
from data_engineering.secom_handoff import checked_csv

from .model import COLUMNS


class TeamIntegrationTests(unittest.TestCase):
    def test_shared_routes_survive(self):
        app = FastAPI()

        @app.get("/health")
        def original_health():
            return {"status": "ok"}

        @app.get("/quality")
        def original_quality():
            return {"ready": True}

        attach(app, "sample:app")
        routes = app.openapi()["paths"]
        for name in ["/quality", "/api/v1/team/validation", "/api/v1/team/status",
                     "/api/v1/monitoring/validation", "/api/v1/review/batch", "/api/v1/predict"]:
            self.assertIn(name, routes)
        self.assertEqual([r.endpoint for r in app.routes if getattr(r, "path", None) == "/health"],
                         [original_health])
        with self.assertRaisesRegex(RuntimeError, "Already registered"):
            attach(app, "sample:app")

    def test_csv_order_missing_values_and_unexpected_rows(self):
        df = pd.DataFrame(np.arange(1180, dtype=float).reshape(2,590), columns=COLUMNS, index=[2,5])
        df.iloc[0,0] = np.nan
        candidate = df.copy()
        candidate["record_id"] = ["secom-000003","secom-000006"]
        candidate["quality_label"] = [1,0]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "input.csv"
            candidate.iloc[::-1, ::-1].to_csv(path,index=False)
            np.testing.assert_allclose(checked_csv(path,df),df,equal_nan=True)
            candidate.loc[2,"sensor_000"] = 100.0
            candidate.to_csv(path,index=False)
            with self.assertRaisesRegex(RuntimeError, "readings"):
                checked_csv(path, df)
            candidate.loc[2,"record_id"] = "secom-000999"
            candidate.to_csv(path,index=False)
            with self.assertRaisesRegex(RuntimeError,"validation IDs"):
                checked_csv(path, df)



class ProcessAnalyticsTests(unittest.TestCase):
    def test_pairwise_observed_and_days(self):
        from backend.secom_team import summarize_validation
        frame=pd.DataFrame(np.ones((24,590)),columns=COLUMNS)
        frame['sensor_000']=np.arange(24,dtype=float)
        frame['sensor_021']=-frame['sensor_000']
        frame.loc[0,'sensor_021']=np.nan
        frame['sensor_059']=frame['sensor_000']
        frame.loc[:4,'sensor_059']=np.nan
        data=summarize_validation(frame,[0,1]*12,['2008-09-26']*24)
        self.assertEqual(data['days'][0]['failures'],12)
        self.assertEqual(data['days'][1]['records'],0)
        self.assertEqual(len(data['pairs']),28)
        self.assertEqual(data['pairs'][0]['n'],23)
        self.assertEqual(data['pairs'][0]['r'],-1)
        self.assertIsNone(data['pairs'][1]['r'])
        self.assertIsNone(data['pairs'][-1]['r'])
        with self.assertRaises(ValueError):
            summarize_validation(frame,[0]*24,['2008-10-06']*24)

    def test_vm_directory_and_totals(self):
        from unittest.mock import patch
        from backend import secom_team as team
        from . import export
        with TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            local=root/'machine_learning/secom_api/local'
            local.mkdir(parents=True)
            frame=pd.DataFrame(np.ones((235,590)),columns=COLUMNS,index=range(1096,1331))
            labels=['-1 "26/09/2008 03:12:00"']*1331
            team._process_insights.cache_clear()
            self.addCleanup(team._process_insights.cache_clear)
            with patch.object(team,'LOCAL',local):
                self.assertIsNone(team._process_insights())
                team._process_insights.cache_clear()
                with patch.object(export,'read_source',side_effect=[labels,[]]) as load, patch.object(
                    export,'development_split',return_value=(None,(frame,[1]*17+[0]*218))):
                    result=team._process_insights()
                    load.assert_called_with('secom.data',root)
                    self.assertEqual(result['days'][0]['records'],235)
                    self.assertEqual(result['days'][0]['failures'],17)
                    self.assertEqual(set(result),{'days','sensors','pairs'})

    def test_reserved_rows_excluded(self):
        from .export import development_split
        labels=(['-1 "25/09/2008 00:00:00"']*1096+['1 "26/09/2008 03:12:00"']*235+
                ['invalid "05/10/2008 19:45:00"']*236)
        rows=['0 '*590]*1331+['unreadable']*236
        _,(frame,labels)=development_split(labels,rows)
        self.assertEqual(list(frame.index),list(range(1096,1331)))
        self.assertEqual(len(labels),235)


class BudgetTests(unittest.TestCase):
    def setUp(self):
        ids = np.arange(235)[::-1]
        self.frame = pd.DataFrame(index=ids)
        self.y = np.isin(ids, [0, 17, 23, 24, *range(100, 113)]).astype(int)
        # Full ties in the classifier, six shared IDs in the top 23.
        self.values = np.column_stack((np.zeros(235), -((ids - 17) % 235)))
        self.expected = tuple(tuple(f"secom-{i+1:06d}" for i in range(start, start+23))
                              for start in (0, 17))

    def test_ties_overlap_and_full_coverage(self):
        from backend.secom_team import _budget_curve
        curve = _budget_curve(self.frame, self.y, self.values, self.expected)
        self.assertEqual(len(curve), 15)
        self.assertEqual(curve[3]["classifier"], 2)
        self.assertEqual(curve[3]["isolation"], 3)
        self.assertEqual(curve[5]["merged"], 4)
        self.assertEqual(curve[-1], dict(reviews=235, classifier=17, isolation=17, merged=17))
        for point in curve:
            self.assertEqual(set(point), {"reviews", "classifier", "isolation", "merged"})

    def test_cache_and_fallback(self):
        from unittest.mock import patch
        from backend import secom_team as team
        from . import export
        frame = pd.DataFrame(np.ones((235,590)), columns=COLUMNS, index=self.frame.index)
        labels = ['-1 "26/09/2008 03:12:00"'] * 235
        team._process_insights.cache_clear()
        self.addCleanup(team._process_insights.cache_clear)
        with patch.object(export, 'read_source', return_value=labels), patch.object(
                export, 'development_split', return_value=(None, (frame, self.y))), patch.object(
                team.api, 'models', return_value=(None, {})), patch.object(
                team.batch, 'scores', return_value=self.values) as scorer:
            for _ in range(2):
                result = team._process_insights(self.expected)
                self.assertEqual(result['budgets'][5]['merged'], 4)
            scorer.assert_called_once()
            stale = team._process_insights(self.expected[::-1])
            self.assertIsNone(stale['budgets'])
            self.assertEqual(stale['days'][0]['failures'], 17)

    def test_stale_queues_and_nonfinite_scores(self):
        from backend.secom_team import _budget_curve
        with self.assertRaises(ValueError):
            _budget_curve(self.frame, self.y, self.values, self.expected[::-1])
        self.values[0, 0] = np.nan
        with self.assertRaises(ValueError):
            _budget_curve(self.frame, self.y, self.values, self.expected)


if __name__ == "__main__":
    unittest.main()
