"""Regression tests for bilingual UI, the scripted assistant and offline guidance."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx

PROJECT_DIR = Path(__file__).resolve().parents[1]

import sys
sys.path.insert(0, str(PROJECT_DIR / "src"))
sys.path.insert(0, str(PROJECT_DIR))

import assistant
from company_guidance import compare_domains
from frontend import i18n
from frontend.translations_hi import HINDI
from frontend.ui import ROLE_PAGES
from utils import auth_service


class AssistantAndGuidanceTests(unittest.TestCase):
    def test_privacy_answer_matches_database_chat_behavior(self):
        english = assistant.ANSWERS["en"]["privacy"].lower()
        hindi = assistant.ANSWERS["hi"]["privacy"]
        self.assertIn("database", english)
        self.assertIn("clear chat", english)
        self.assertNotIn("not saved", english)
        self.assertIn("सेव", hindi)

    def test_suggested_questions_have_bilingual_intents_and_answers(self):
        for language, questions in assistant.QUESTIONS.items():
            for intent, question in questions.items():
                self.assertEqual(assistant.detect_intent(question), intent)
                if intent == "explain_result":
                    self.assertIn("explain_result", {name for name, _ in assistant.INTENT_PATTERNS})
                else:
                    self.assertIn(intent, assistant.ANSWERS[language])

    def test_latest_result_uses_supplied_threshold_without_reference_cutoffs(self):
        result = {
            "prediction": "Potentially fraudulent", "probability": 0.42,
            "threshold": 0.37, "mode": "Balanced", "indicators": ["Requires payment or application fee"],
        }
        answer = assistant.reply("explain my latest result", "en", result)
        self.assertIn("0.370", answer)
        self.assertIn("42.0%", answer)
        self.assertIn("Requires payment", answer)
        mode_answer = assistant.reply("What do the detection modes mean?", "en", result)
        self.assertIn("0.370", mode_answer)
        self.assertNotIn("0.157", mode_answer)
        self.assertNotIn("0.500", mode_answer)
        self.assertNotIn("0.558", mode_answer)
        hindi_modes = assistant.reply("डिटेक्शन मोड का क्या मतलब है?", "hi", result)
        self.assertIn("0.370", hindi_modes)
        self.assertNotIn("0.157", hindi_modes)
        self.assertNotIn("0.500", hindi_modes)
        self.assertNotIn("0.558", hindi_modes)

    def test_offline_domain_check_handles_matches_mismatches_and_free_email(self):
        self.assertEqual(compare_domains("https://www.example.com/jobs", "hr@jobs.example.com"), "match")
        self.assertEqual(compare_domains("example.com", "hr@example.com.evil.test"), "mismatch")
        self.assertEqual(compare_domains("example.com", "recruiter@gmail.com"), "free_email")
        self.assertEqual(compare_domains("example.com", "not-an-email"), "invalid_email")

    def test_translation_format_placeholders_are_consistent(self):
        import re
        for english, hindi in HINDI.items():
            self.assertEqual(sorted(re.findall(r"\{\w+\}", english)), sorted(re.findall(r"\{\w+\}", hindi)), english)


class BilingualAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "scamlens-test.sqlite3"
        self.env = patch.dict(os.environ, {
            "SCAMLENS_AUTH_DB": str(self.db_path),
            "SCAMLENS_DEMO_MODE": "false",
            "SCAMLENS_ADMIN_EMAIL": "",
            "SCAMLENS_ADMIN_PASSWORD": "",
        })
        self.env.start()
        self.previous_db = auth_service.DEFAULT_DB_PATH
        auth_service.DEFAULT_DB_PATH = self.db_path
        auth_service.initialize_database(self.db_path)
        self.shown_language = "en"
        real_language = i18n.current_language
        self.language_patch = patch.object(
            i18n, "current_language",
            lambda: real_language() if get_script_run_ctx(suppress_warning=True) else self.shown_language,
        )
        self.language_patch.start()

    def tearDown(self):
        self.language_patch.stop()
        auth_service.DEFAULT_DB_PATH = self.previous_db
        self.env.stop()
        self.temp_dir.cleanup()

    def signed_in(self, role="candidate"):
        email = f"{role}@example.test"
        password = "a sufficiently long test password"
        if role == "admin":
            with patch.dict(os.environ, {"SCAMLENS_ADMIN_EMAIL": email, "SCAMLENS_ADMIN_PASSWORD": password}):
                auth_service.provision_admin_from_env(self.db_path)
        else:
            auth_service.register_user("Test User", email, password, role, "Example Ltd", self.db_path)
        app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=120)
        app.session_state["auth_token"] = auth_service.authenticate_user(email, password, role, self.db_path)
        app.run()
        self.assertFalse(app.exception)
        return app

    def test_public_language_selector_switches_without_leaving_landing(self):
        app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=120).run()
        self.assertFalse(app.exception)
        app.selectbox(key="language_landing").set_value("hi").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["ui_language"], "hi")
        self.assertEqual(app.button(key="landing_signin").label, HINDI["Sign in"])
        app.button(key="landing_signin").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="language_auth").value, "hi")

    def test_every_role_page_renders_in_english_and_hindi(self):
        for role, pages in ROLE_PAGES.items():
            self.shown_language = "en"
            app = self.signed_in(role)
            for language in ("en", "hi"):
                app.selectbox(key="language_sidebar").set_value(language).run()
                self.shown_language = language
                self.assertFalse(app.exception, f"{role} language {language}")
                for page, _icon in pages:
                    app.radio(key="active_page").set_value(page).run()
                    self.assertFalse(app.exception, f"{role} page {page} ({language})")

    def test_language_switch_preserves_candidate_form_and_model_result(self):
        app = self.signed_in()
        self.assertIn("Assistant", [page for page, _ in ROLE_PAGES["candidate"]])
        app.radio(key="active_page").set_value("Analyze Job").run()
        app.button(key="load_example").click().run()
        app.button(key="analyze_posting").click().run()
        self.assertFalse(app.exception)
        result_en = dict(app.session_state["latest_analysis"])
        description = app.text_area(key="job_description").value

        app.selectbox(key="language_sidebar").set_value("hi").run()
        self.shown_language = "hi"
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["active_page"], "Analyze Job")
        self.assertEqual(app.text_area(key="job_description").value, description)
        self.assertEqual(app.session_state["analyze_detection_mode"], "High recall")
        app.button(key="analyze_posting").click().run()
        self.assertFalse(app.exception)
        result_hi = app.session_state["latest_analysis"]
        for field in ("probability", "prediction", "mode", "threshold", "indicators"):
            self.assertEqual(result_en[field], result_hi[field], field)

    def test_candidate_assistant_history_persists_across_signout_and_can_be_cleared(self):
        app = self.signed_in()
        user = auth_service.get_authenticated_user(app.session_state["auth_token"], self.db_path)
        app.radio(key="active_page").set_value("Assistant").run()
        self.assertFalse(app.exception)
        app.chat_input(key="chat_input").set_value("A recruiter asks for fees").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["chat_history"])
        self.assertEqual(app.session_state["chat_history"][0]["message"], "A recruiter asks for fees")
        app.button(key="signout_button").click().run()
        self.assertFalse(app.exception)
        self.assertNotIn("chat_history", app.session_state)
        self.assertEqual(len(auth_service.get_user_chat_history(user["id"], self.db_path)), 1)

        token = auth_service.authenticate_user(
            "candidate@example.test", "a sufficiently long test password", "candidate", self.db_path
        )
        resumed = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=120)
        resumed.session_state["auth_token"] = token
        resumed.run()
        resumed.radio(key="active_page").set_value("Assistant").run()
        self.assertFalse(resumed.exception)
        self.assertEqual(resumed.session_state["chat_history"][0]["message"], "A recruiter asks for fees")
        resumed.button(key="chat_clear").click().run()
        self.assertFalse(resumed.exception)
        self.assertEqual(auth_service.get_user_chat_history(user["id"], self.db_path), [])

    def test_company_role_gets_guidance_but_not_candidate_assistant(self):
        app = self.signed_in("company")
        pages = [page for page, _ in ROLE_PAGES["company"]]
        self.assertIn("Company Guidance", pages)
        self.assertNotIn("Assistant", pages)
        app.radio(key="active_page").set_value("Company Guidance").run()
        self.assertFalse(app.exception)
        app.text_input(key="company_check_website").set_value("example.com")
        app.text_input(key="company_check_email").set_value("recruiter@example.com")
        app.button(key="company_check_button").click().run()
        self.assertFalse(app.exception)

    def test_candidate_history_bookmarks_and_report_navigation(self):
        app = self.signed_in()
        user = auth_service.get_authenticated_user(app.session_state["auth_token"], self.db_path)
        analysis_id = auth_service.record_analysis(
            user["id"],
            {
                "title": "Finance analyst",
                "company": "Example Finance",
                "prediction": "Potentially fraudulent",
                "probability": 0.82,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": auth_service._timestamp(),
            },
            ["A deposit request was mentioned."],
            self.db_path,
            inputs={"job_description": "A stored description for this historical report."},
            model_identifier="frozen-model-test",
        )

        app.radio(key="active_page").set_value("My Analysis History").run()
        self.assertFalse(app.exception)
        downloads = app.get("download_button")
        self.assertEqual(len(downloads), 1)
        downloads[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key=f"candidate_reports_open_{analysis_id}"))
        app.button(key=f"candidate_reports_open_{analysis_id}").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key=f"candidate_reports_detail_save_{analysis_id}"))
        downloads = app.get("download_button")
        self.assertEqual(len(downloads), 2)
        downloads[1].click().run()
        self.assertFalse(app.exception)
        app.button(key=f"candidate_reports_detail_save_{analysis_id}").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(
            auth_service.get_candidate_analysis_report(user["id"], analysis_id, self.db_path)["is_saved"]
        )

        app.selectbox(key="language_sidebar").set_value("hi").run()
        self.shown_language = "hi"
        self.assertFalse(app.exception)
        app.radio(key="active_page").set_value("Saved Reports").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key=f"candidate_reports_remove_{analysis_id}"))
        app.button(key=f"candidate_reports_remove_{analysis_id}").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(
            auth_service.list_candidate_analysis_history(
                user["id"], self.db_path, saved_only=True
            )["total"],
            0,
        )

    def test_admin_dashboard_uses_database_and_requires_confirmed_account_changes(self):
        app = self.signed_in("admin")
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        company = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Finance analyst",
                "company": "Finance Ltd",
                "prediction": "Potentially fraudulent",
                "probability": 0.8,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": auth_service._timestamp(),
            },
            db_path=self.db_path,
            inputs={"industry": "Finance"},
        )
        app.run()
        self.assertFalse(app.exception)
        metrics = {metric.label: metric.value for metric in app.metric}
        self.assertEqual(int(metrics["Total registered users"]), 3)
        self.assertEqual(int(metrics["Total candidates"]), 1)
        self.assertEqual(int(metrics["Total companies"]), 1)
        self.assertEqual(int(metrics["Total job analyses"]), 1)
        self.assertEqual(int(metrics["Suspicious jobs detected"]), 1)

        app.radio(key="active_page").set_value("User Management").run()
        self.assertFalse(app.exception)
        app.selectbox(key="admin_selected_user").select(candidate["id"]).run()
        app.button(key="admin_request_status_change").click().run()
        self.assertEqual(
            app.session_state["admin_pending_status_change"]["status"],
            "inactive",
        )
        app.button(key="admin_confirm_status_change").click().run()
        self.assertFalse(app.exception)
        updated_candidate = next(
            account for account in auth_service.list_users(self.db_path)
            if account["id"] == candidate["id"]
        )
        self.assertEqual(updated_candidate["status"], "inactive")

        candidate_token = auth_service.authenticate_user(
            candidate["email"], "a long candidate password", "candidate", self.db_path
        )
        self.assertIsNone(candidate_token)
        active_candidate = auth_service.register_user(
            "Another Candidate", "another@example.test", "another long candidate password",
            "candidate", db_path=self.db_path,
        )
        candidate_token = auth_service.authenticate_user(
            active_candidate["email"], "another long candidate password", "candidate", self.db_path
        )
        unauthorized = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=120)
        unauthorized.session_state["auth_token"] = candidate_token
        unauthorized.session_state["active_page"] = "Admin Dashboard"
        unauthorized.run()
        self.assertFalse(unauthorized.exception)
        self.assertEqual(unauthorized.session_state["active_page"], "Dashboard")
        self.assertNotIn("Total registered users", [metric.label for metric in unauthorized.metric])
        self.assertNotEqual(company["id"], candidate["id"])


if __name__ == "__main__":
    unittest.main()
