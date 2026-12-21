"""
Simple unit tests for the Customer Support System.
Run from the project folder:   python -m unittest discover tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import ai_analysis  # noqa: E402
import comparison  # noqa: E402
import data_processing as dp  # noqa: E402


class TestCleaning(unittest.TestCase):
    def test_clean_name(self):
        self.assertEqual(dp.clean_name("  usman tariq "), "Usman Tariq")

    def test_clean_text(self):
        self.assertEqual(dp.clean_text("too   many  spaces!!"), "too many spaces!")

    def test_priority_aliases(self):
        self.assertEqual(dp.normalise_priority(" Moderate "), "Moderate")
        self.assertEqual(dp.normalise_priority("URGENT"), "High")
        with self.assertRaises(ValueError):
            dp.normalise_priority("whenever")

    def test_rating_conversion(self):
        self.assertEqual(dp.convert_rating("3"), 3)
        self.assertEqual(dp.convert_rating("3.0"), 3)
        self.assertIsNone(dp.convert_rating(""))
        with self.assertRaises(ValueError):
            dp.convert_rating("five")
        with self.assertRaises(ValueError):
            dp.convert_rating("9")

    def test_masking(self):
        masked = dp.mask_sensitive_text("Call 0300-1234567. Card ending 4417 or a@b.com")
        self.assertNotIn("1234567", masked)
        self.assertNotIn("4417", masked)
        self.assertNotIn("a@b.com", masked)
        self.assertIn("[PHONE].", masked)


class TestClassification(unittest.TestCase):
    def test_category(self):
        category, _, _ = dp.categorise_complaint("i was charged twice and need a refund")
        self.assertEqual(category, "Payment")
        category, _, _ = dp.categorise_complaint("the courier tracking has not updated")
        self.assertEqual(category, "Delivery")

    def test_priority_thresholds(self):
        self.assertEqual(dp.classify_priority(9), "High")
        self.assertEqual(dp.classify_priority(2), "Moderate")
        self.assertEqual(dp.classify_priority(0), "Low")

    def test_safety_is_high(self):
        record = {"stated_priority": "Low", "complaint_lower": "it gave off smoke, dangerous", "rating": None}
        score, _ = dp.calculate_priority_score(record)
        self.assertEqual(dp.classify_priority(score), "High")


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.warnings = dp.load_and_clean()
        dp.process_records(cls.records)
        cls.stats = dp.calculate_statistics(cls.records)

    def test_record_count(self):
        self.assertGreaterEqual(len(self.records), 20)
        self.assertEqual(self.stats["total"], len(self.records))

    def test_counts_add_up(self):
        self.assertEqual(sum(self.stats["category_counts"].values()), self.stats["total"])
        self.assertEqual(sum(self.stats["priority_counts"].values()), self.stats["total"])

    def test_bad_row_skipped(self):
        self.assertTrue(any("skipped" in w for w in self.warnings))

    def test_ai_input_has_no_personal_data(self):
        _, id_to_ref = ai_analysis.make_reference_map(self.records)
        rows = ai_analysis.build_ai_input(self.records, id_to_ref)
        self.assertEqual(ai_analysis.privacy_check(rows, self.records), [])

    def test_saved_ai_output_verifies(self):
        _, id_to_ref = ai_analysis.make_reference_map(self.records)
        rows = ai_analysis.build_ai_input(self.records, id_to_ref)
        data = ai_analysis.load_json(ai_analysis.config.AI_ANALYSIS_FILE)
        issues, _ = ai_analysis.verify_analysis(data, rows)
        self.assertEqual(issues, [])

    def test_verifier_catches_invented_evidence(self):
        _, id_to_ref = ai_analysis.make_reference_map(self.records)
        rows = ai_analysis.build_ai_input(self.records, id_to_ref)
        fake = {"records": [{"ref": "R01", "category": "Payment", "priority": "High",
                             "evidence": "customer was abusive"}]}
        issues, _ = ai_analysis.verify_analysis(fake, rows)
        self.assertTrue(any("NOT in the complaint" in i for i in issues))
        self.assertTrue(any("missing from AI analysis" in i for i in issues))

    def test_verifier_catches_risky_reply(self):
        rows = [{"ref": "R01", "complaint": "x"}]
        reply = {"responses": [{"ref": "R01", "response": "Dear [CUSTOMER_NAME], we guarantee a refund today."}]}
        issues = ai_analysis.verify_responses(reply, rows)
        self.assertTrue(any("guarantee" in i for i in issues))

    def test_repeatable(self):
        repeat_ok, _ = comparison.consistency_test()
        self.assertTrue(repeat_ok)


if __name__ == "__main__":
    unittest.main()
