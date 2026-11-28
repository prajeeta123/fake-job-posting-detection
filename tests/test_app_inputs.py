"""Streamlit smoke tests for the frozen text-only detector."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest


PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_DIR / "app.py"
THRESHOLD_PATH = (
    PROJECT_DIR
    / "models"
    / "final_candidate"
    / "threshold_config.json"
)


def test_app_loads_and_defaults_to_high_recall():
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    assert not app.exception
    navigation = next(control for control in app.radio if control.label == "Navigation")
    navigation.set_value("Analyze Job")
    app.run()
    mode = next(control for control in app.segmented_control if control.label == "Detection mode")
    assert mode.value == "High recall"
    threshold_config = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))
    assert threshold_config["modes"]["high_recall"]["threshold"] == 0.157


def test_empty_input_shows_controlled_warning():
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    assert not app.exception
    navigation = next(control for control in app.radio if control.label == "Navigation")
    navigation.set_value("Analyze Job")
    app.run()
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    assert not app.exception
    warnings = [element.value for element in app.warning]
    assert any("at least one job-posting detail" in warning.lower() for warning in warnings)


def test_valid_input_and_mode_switch():
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    assert not app.exception
    navigation = next(control for control in app.radio if control.label == "Navigation")
    navigation.set_value("Analyze Job")
    app.run()

    mode = next(control for control in app.segmented_control if control.label == "Detection mode")
    mode.set_value("Balanced")
    app.run()

    title = next(widget for widget in app.text_input if widget.label == "Job title")
    title.set_value("Software Engineer")
    description = next(widget for widget in app.text_area if widget.label == "Job description")
    description.set_value(
        "Develop maintainable software, review code, and support production releases."
    )
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()

    assert not app.exception
    metrics = [metric for metric in app.metric if metric.label == "Fraud probability"]
    assert len(metrics) == 1
    probability = float(metrics[0].value.rstrip("%")) / 100
    assert 0.0 <= probability <= 1.0


def test_navigation_reaches_all_pages():
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    assert not app.exception
    navigation = next(control for control in app.radio if control.label == "Navigation")
    for page in ("Analyze Job", "Analysis History", "Model Insights", "About", "Dashboard"):
        navigation.set_value(page)
        app.run()
        assert not app.exception


def test_load_example_clear_and_suspicious_result():
    app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()
    assert not app.exception
    navigation = next(control for control in app.radio if control.label == "Navigation")
    navigation.set_value("Analyze Job")
    app.run()

    load_example = next(button for button in app.button if button.label == "Load example")
    load_example.click().run()

    title = next(widget for widget in app.text_input if widget.label == "Job title")
    assert "Urgent" in title.value

    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    assert not app.exception

    probability_metrics = [
        metric for metric in app.metric if metric.label == "Fraud probability"
    ]
    assert len(probability_metrics) == 1
    probability = float(probability_metrics[0].value.rstrip("%")) / 100
    assert 0.0 <= probability <= 1.0

    clear = next(button for button in app.button if button.label == "Clear form")
    clear.click().run()
    title = next(widget for widget in app.text_input if widget.label == "Job title")
    assert title.value == ""


if __name__ == "__main__":
    test_app_loads_and_defaults_to_high_recall()
    test_empty_input_shows_controlled_warning()
    test_valid_input_and_mode_switch()
    test_navigation_reaches_all_pages()
    test_load_example_clear_and_suspicious_result()
    print("Streamlit smoke tests passed.")
