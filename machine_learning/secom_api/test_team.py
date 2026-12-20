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


if __name__ == "__main__":
    unittest.main()
