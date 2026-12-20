"""Unit tests need neither the source data nor a model server."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch
from fastapi import HTTPException
from agents import secom_investigation as logic
from backend import investigate as web


class InvestigationTests(TestCase):
    def setUp(self):
        signal = NS(score=.04, background_score=.02, top_inputs=[
            NS(input="sensor_059", contribution=-.03, mc_se=.002, was_imputed=True)])
        self.case = NS(record_id="secom-001145", reviewed_by="Isolation only", classifier_rank=219,
                       isolation_rank=9, classifier=signal, isolation_forest=signal)
        self.index = NS(records=235, reviews_per_model=23, unique_reviews=40, failures=17, missed_by_both=13)
        self.drift = {"flagged": [{"sensor":"sensor_059", "missing_change_pp":12}], "rows":235}

    def test_rules_preserve_sign_and_evidence(self):
        with patch.object(logic, "propose_order") as propose:
            r = logic.investigate(self.index, self.case, self.drift)
            propose.assert_not_called()
        self.assertIsNone(r["root_cause"])
        self.assertEqual(r["imputed_inputs"], ["sensor_059"])
        self.assertEqual(r["drift_overlap"], ["sensor_059"])
        self.assertEqual([m["selected"] for m in r["models"]], [False, True])
        self.assertIn("lowered", r["checks"][-1]["evidence"])

    def test_ranker_can_only_reorder(self):
        checks = [{"id":"a"}, {"id":"b"}]
        with patch.object(logic, "local_model", return_value="example"):
            with patch.object(logic, "propose_order", return_value=["b","a"]):
                ordered, mode, _ = logic.order_checks([], checks, True)
                self.assertEqual(ordered, checks[::-1])
                self.assertEqual(mode, "ollama")
            for invalid in (["a","a"], ["c","a"], ["a"], None):
                with patch.object(logic, "propose_order", return_value=invalid):
                    ordered, mode, _ = logic.order_checks([], checks, True)
                    self.assertEqual((ordered, mode), (checks, "rules_fallback"))

    def test_timeout_falls_back(self):
        with patch.object(logic, "local_model", return_value="example"), \
             patch.object(logic, "propose_order", side_effect=TimeoutError):
            self.assertEqual(logic.order_checks([], [{"id":"x"}], True)[1], "rules_fallback")

    def test_missing_case_is_not_invented(self):
        with patch.object(web.explanations, "read_cases", return_value=(self.index, {})):
            with self.assertRaises(HTTPException) as error:
                web.report(web.InvestigationRequest(record_id="secom-001099"))
            self.assertEqual(error.exception.status_code, 404)

    def test_inconsistent_period_is_rejected(self):
        with patch.object(web.explanations, "read_cases", return_value=(self.index, {self.case.record_id:self.case})), \
             patch.object(web.monitoring, "validation", return_value={"drift":self.drift,
                 "validation_metrics":dict(reviewed_each=23, unique_reviews=41, failures=17, missed_by_both=13)}):
            with self.assertRaises(HTTPException) as error:
                web.report(web.InvestigationRequest(record_id=self.case.record_id))
            self.assertEqual(error.exception.status_code, 503)
