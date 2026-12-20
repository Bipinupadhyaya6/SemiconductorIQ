"""Unit checks without a trained model, raw files or a running server."""
import unittest

import numpy as np
from pydantic import ValidationError
from .batch import BatchRequest, rank_rows


def records(count):
    return [{"record_id": f"secom-{i+1:06d}", "features": [1.0]*589 + [None]} for i in range(count)]


class ReviewTests(unittest.TestCase):
    def test_top_tenth_and_overlap(self):
        rows = BatchRequest(records=records(29)).records
        values = np.zeros((29, 2))
        values[0] = [0.9, 0.4]
        values[1] = [0.6, 0.2]
        values[2] = [0.2, 0.7]
        r = rank_rows(rows, values)
        self.assertEqual((r.reviews_per_model, r.shared_reviews, r.unique_reviews), (2, 1, 3))
        self.assertEqual([e.record_id for e in r.classifier], ["secom-000001", "secom-000002"])
        self.assertEqual([e.record_id for e in r.isolation_forest], ["secom-000003", "secom-000001"])
        self.assertEqual([e.in_both for e in r.isolation_forest], [False, True])
        self.assertEqual(r.classifier[0].missing_sensors, 1)
        self.assertTrue(r.review_only)

    def test_ties_use_source_id(self):
        rows = BatchRequest(records=records(235)[::-1]).records
        result = rank_rows(rows, np.ones((235, 2)))
        self.assertEqual(result.unique_reviews, 23)
        self.assertEqual(result.classifier[-1].record_id, "secom-000023")
        self.assertEqual(result.classifier, result.isolation_forest)

    def test_schema(self):
        original = records(10)
        for change in (dict(record_id="secom-000001"), dict(record_id="secom-000000"),
                       dict(features=[None]*590), dict(features=[1]*591),
                       dict(features=[True]*590), dict(quality_label=1)):
            with self.assertRaises(ValidationError):
                BatchRequest(records=original[:-1]+[dict(original[-1], **change)])
        for n in (9, 501):
            with self.assertRaises(ValidationError):
                BatchRequest(records=records(n))


if __name__ == "__main__":
    unittest.main()
