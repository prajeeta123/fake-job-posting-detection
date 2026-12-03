"""Streamlit smoke tests for the frozen text-only detector."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from frontend.ui import ROLE_PAGES
from utils import auth_service


PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_DIR / "app.py"
THRESHOLD_PATH = (
    PROJECT_DIR
    / "models"
    / "final_candidate"
    / "threshold_config.json"
)
_FIXTURES = []


def _signed_in_app():
    """The app intentionally starts public; these checks need a candidate workspace."""
    fixture = tempfile.TemporaryDirectory()
    db_path = Path(fixture.name) / "test-auth.sqlite3"
    env = patch.dict(os.environ, {
        "SCAMLENS_AUTH_DB": str(db_path), "SCAMLENS_DEMO_MODE": "false",
        "SCAMLENS_ADMIN_EMAIL": "", "SCAMLENS_ADMIN_PASSWORD": "",
    })
    env.start()
    old_db = auth_service.DEFAULT_DB_PATH
    auth_service.DEFAULT_DB_PATH = db_path
    auth_service.initialize_database(db_path)
    auth_service.register_user("Test Candidate", "candidate@example.test", "long test password", "candidate", db_path=db_path)
    token = auth_service.authenticate_user("candidate@example.test", "long test password", "candidate", db_path)
    app = AppTest.from_file(str(APP_PATH), default_timeout=120)
    app.session_state["auth_token"] = token
    app.run()
    _FIXTURES.append((fixture, env, old_db))
    assert not app.exception
    return app


def test_app_loads_and_defaults_to_high_recall():
    app = _signed_in_app()
    assert not app.exception
    app.radio(key="active_page").set_value("Analyze Job")
    app.run()
    mode = next(control for control in app.segmented_control if control.label == "Detection mode")
    assert mode.value == "High recall"
    threshold_config = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))
    assert threshold_config["modes"]["high_recall"]["threshold"] == 0.157


def test_empty_input_shows_controlled_warning():
    app = _signed_in_app()
    assert not app.exception
    app.radio(key="active_page").set_value("Analyze Job")
    app.run()
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    assert not app.exception
    errors = [element.value for element in app.error]
    assert any("enter a job title before analyzing" in error.lower() for error in errors)


def test_valid_input_and_mode_switch():
    app = _signed_in_app()
    assert not app.exception
    app.radio(key="active_page").set_value("Analyze Job")
    app.run()

    mode = next(control for control in app.segmented_control if control.label == "Detection mode")
    mode.set_value("Balanced")
    app.run()

    title = app.text_input(key="job_title")
    title.set_value("Software Engineer")
    description = next(widget for widget in app.text_area if widget.label == "Job description")
    description.set_value(
        "Develop maintainable software, review code, and support production releases."
    )
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()

    assert not app.exception
    probability = app.session_state["latest_analysis"]["probability"]
    assert 0.0 <= probability <= 1.0
    user = auth_service.get_authenticated_user(app.session_state["auth_token"], auth_service.DEFAULT_DB_PATH)
    history = auth_service.get_user_analyses(user["id"], auth_service.DEFAULT_DB_PATH)
    assert len(history) == 1
    details = auth_service.get_analysis_details(user["id"], history[0]["id"], auth_service.DEFAULT_DB_PATH)
    assert details["inputs"]["job_description"] == description.value
    assert details["model_identifier"]
    result = app.session_state["latest_analysis"]
    assert details["title"] == result["title"]
    assert details["company"] == result["company"]
    assert details["prediction"] == result["prediction"]
    assert details["probability"] == result["probability"]
    assert details["mode"] == result["mode"]
    assert details["threshold"] == result["threshold"]

    app.run()
    assert not app.exception
    assert len(auth_service.get_user_analyses(user["id"], auth_service.DEFAULT_DB_PATH)) == 1


def test_identical_prediction_submit_is_not_stored_twice():
    app = _signed_in_app()
    app.radio(key="active_page").set_value("Analyze Job")
    app.run()
    app.text_input(key="job_title").set_value("Software Engineer")
    app.text_area(key="job_description").set_value(
        "Develop maintainable software, review code, and support production releases."
    )
    app.run()
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    assert not app.exception
    user = auth_service.get_authenticated_user(app.session_state["auth_token"], auth_service.DEFAULT_DB_PATH)
    history = auth_service.get_user_analyses(user["id"], auth_service.DEFAULT_DB_PATH)
    assert len(history) == 1


def test_navigation_reaches_all_pages():
    app = _signed_in_app()
    assert not app.exception
    navigation = app.radio(key="active_page")
    for page, _icon in ROLE_PAGES["candidate"]:
        navigation.set_value(page)
        app.run()
        assert not app.exception


def test_load_example_clear_and_suspicious_result():
    app = _signed_in_app()
    assert not app.exception
    app.radio(key="active_page").set_value("Analyze Job")
    app.run()

    load_example = next(button for button in app.button if button.label == "Load example")
    load_example.click().run()

    title = app.text_input(key="job_title")
    assert title.value == "Remote Data Entry Assistant"
    assert "Urgent" in app.text_area(key="job_description").value

    submit = next(button for button in app.button if button.label == "Analyze posting")
    submit.click().run()
    assert not app.exception

    probability = app.session_state["latest_analysis"]["probability"]
    assert 0.0 <= probability <= 1.0

    clear = next(button for button in app.button if button.label == "Clear form")
    clear.click().run()
    title = app.text_input(key="job_title")
    assert title.value == ""


if __name__ == "__main__":
    test_app_loads_and_defaults_to_high_recall()
    test_empty_input_shows_controlled_warning()
    test_valid_input_and_mode_switch()
    test_navigation_reaches_all_pages()
    test_load_example_clear_and_suspicious_result()
    for fixture, env, old_db in reversed(_FIXTURES):
        auth_service.DEFAULT_DB_PATH = old_db
        env.stop()
        fixture.cleanup()
    print("Streamlit smoke tests passed.")
