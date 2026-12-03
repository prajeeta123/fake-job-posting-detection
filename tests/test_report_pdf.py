import re
import unittest

from utils.report_pdf import build_analysis_pdf


class AnalysisPdfTests(unittest.TestCase):
    def test_pdf_wraps_long_and_hindi_report_text_across_pages(self):
        report = {
            "id": 41,
            "title": "Data analyst",
            "company": "Example Ltd",
            "prediction": "Potentially fraudulent",
            "probability": 0.83,
            "mode": "Balanced",
            "threshold": 0.5,
            "timestamp": "2026-06-02T10:00:00+00:00",
            "indicators": ["An advance payment was mentioned."],
            "inputs": {
                "job_description": ("Review the employer before responding. नौकरी का विवरण. " * 1200),
                "job_location": "Remote",
                "minimum_salary": 1000,
                "salary_currency": "USD",
                "salary_period": "Annual",
                "flag_payment": True,
            },
            "model_identifier": "frozen-model-test",
        }

        pdf = build_analysis_pdf(report)

        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        self.assertIn(b"ScamLens_AI", pdf)
        self.assertGreaterEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 2)

    def test_pdf_rejects_invalid_probability(self):
        with self.assertRaisesRegex(ValueError, "fraud probability"):
            build_analysis_pdf({"probability": 1.2})


if __name__ == "__main__":
    unittest.main()
