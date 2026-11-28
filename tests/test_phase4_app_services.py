"""Unit and mock-model tests for the frozen application integration."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app_services import (
    ApplicationArtifactError,
    build_model_input,
    load_threshold_config,
    load_frozen_model,
    predict_probability,
    validate_job_posting,
    warning_indicators,
)


class MockCalibratedModel:
    classes_ = np.asarray([0, 1])

    def __init__(self, probability=0.75):
        self.probability = probability

    def predict_proba(self, frame):
        if list(frame.columns) != ["combined_text"]:
            raise AssertionError("Text-only model input was not used.")
        return np.asarray([[1 - self.probability, self.probability]])


class PhaseFourServiceTests(unittest.TestCase):
    def test_text_only_model_input(self):
        frame = build_model_input(
            "Data Entry",
            "Example Ltd",
            "Established employer",
            "Enter data accurately.",
            "Basic computer skills.",
            "Health insurance.",
        )
        self.assertEqual(list(frame.columns), ["combined_text"])
        combined = frame.at[0, "combined_text"]
        self.assertIn("data entry", combined)
        self.assertIn("example ltd", combined)
        self.assertNotIn("location", combined)

    def test_empty_and_partial_input(self):
        with self.assertRaises(ValueError):
            validate_job_posting("", "", "", "", "", "")
        text = validate_job_posting(
            "Office Assistant", "", "", "", "", ""
        )
        self.assertIn("office assistant", text)

    def test_html_url_email_phone_preprocessing(self):
        frame = build_model_input(
            "Office <b>Assistant</b>",
            "",
            "",
            "Apply at https://example.com/jobs to person@example.com",
            "Call +1 (555) 123-4567.",
            "",
        )
        combined = frame.at[0, "combined_text"]
        self.assertIn("office assistant", combined)
        self.assertIn("URL", combined)
        self.assertIn("EMAIL", combined)
        self.assertNotIn("<b>", combined)

    def test_mock_probability_and_thresholds(self):
        probability = predict_probability(MockCalibratedModel(0.75), pd.DataFrame([
            {"combined_text": "urgent fee request"}
        ]))
        self.assertEqual(probability, 0.75)
        thresholds = {
            "precision": 0.558,
            "balanced": 0.500,
            "high_recall": 0.157,
        }
        self.assertGreaterEqual(thresholds["high_recall"], 0.0)
        self.assertEqual(probability >= thresholds["balanced"], True)

    def test_invalid_model_probability_shape(self):
        class InvalidModel:
            classes_ = np.asarray([0, 1])

            def predict_proba(self, frame):
                return np.asarray([[0.4]])

        with self.assertRaises(ApplicationArtifactError):
            predict_probability(InvalidModel(), pd.DataFrame([{"combined_text": "job"}]))

    def test_warning_indicators_are_separate(self):
        indicators = warning_indicators(
            "Remote Assistant",
            "",
            "",
            "Pay a registration fee and use Telegram.",
            "No experience required.",
            "Earn guaranteed income.",
        )
        joined = " ".join(indicators).lower()
        self.assertIn("fee", joined)
        self.assertIn("telegram", joined)
        self.assertIn("no prior", joined)
        self.assertIn("remote", joined)

    def test_threshold_config_modes_and_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "threshold.json"
            path.write_text(json.dumps({
                "model_identifier": "text_only_linear_svm_sigmoid_calibrated",
                "test_used_for_threshold_selection": False,
                "modes": {
                    "precision_focused": {"threshold": 0.558},
                    "balanced": {"threshold": 0.5},
                    "high_recall": {"threshold": 0.157},
                },
            }), encoding="utf-8")
            config = load_threshold_config(path)
            self.assertEqual(config["modes"]["high_recall"]["threshold"], 0.157)

    def test_invalid_threshold_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "threshold.json"
            path.write_text(json.dumps({
                "model_identifier": "text_only_linear_svm_sigmoid_calibrated",
                "test_used_for_threshold_selection": False,
                "modes": {
                    "precision_focused": {"threshold": 1.2},
                    "balanced": {"threshold": 0.5},
                    "high_recall": {"threshold": 0.157},
                },
            }), encoding="utf-8")
            with self.assertRaises(ApplicationArtifactError):
                load_threshold_config(path)

    def test_missing_threshold_file(self):
        with self.assertRaises(ApplicationArtifactError):
            load_threshold_config(Path("missing") / "threshold.json")

    def test_checksum_mismatch_stops_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model.joblib"
            threshold_path = Path(directory) / "threshold.json"
            metadata_path = Path(directory) / "metadata.json"
            model_path.write_bytes(b"not a model")
            threshold_path.write_text("{}", encoding="utf-8")
            metadata_path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ApplicationArtifactError):
                load_frozen_model(
                    model_path,
                    threshold_path,
                    metadata_path,
                    expected_checksum="0" * 64,
                )

    def test_unexpected_input_types(self):
        with self.assertRaises(ValueError):
            build_model_input("Title", 123, "", "", "", "")
        with self.assertRaises(ValueError):
            validate_job_posting([], "", "", "", "", "")
        with self.assertRaises(ValueError):
            warning_indicators("Title", "", "", None, "", "")

    def test_long_unicode_special_and_html_text(self):
        frame = build_model_input(
            "Développeur—日本語",
            "Café & Sons",
            "<p>Innovation &amp; research</p>",
            ("Responsible for café operations. " * 500) + "🧑‍💻",
            "要求 " + "X" * 1000,
            "Benefits: 医療 & flexibility.",
        )
        combined = frame.at[0, "combined_text"]
        self.assertIn("développeur", combined)
        self.assertIn("innovation", combined)
        self.assertNotIn("<p>", combined)
        self.assertGreater(len(combined), 1000)

    def test_prediction_exception_is_controlled(self):
        class BrokenModel:
            classes_ = np.asarray([0, 1])

            def predict_proba(self, frame):
                raise RuntimeError("internal details")

        with self.assertRaises(ApplicationArtifactError):
            predict_probability(BrokenModel(), pd.DataFrame([{"combined_text": "job"}]))


if __name__ == "__main__":
    unittest.main()
