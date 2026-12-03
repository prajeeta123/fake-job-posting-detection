"""Tests for the public landing-page actions and navigation safety."""

from pathlib import Path
from streamlit.testing.v1 import AppTest
import unittest


PROJECT_DIR = Path(__file__).resolve().parents[1]
LANDING_SCRIPT = (
    f"import sys; sys.path.insert(0, {str(PROJECT_DIR)!r}); "
    "from frontend.landing import render_landing_page; render_landing_page()"
)


class LandingPageTests(unittest.TestCase):
    def test_landing_page_renders_primary_actions_and_sections(self):
        app = AppTest.from_string(LANDING_SCRIPT).run()

        self.assertFalse(app.exception)
        self.assertEqual(app.button(key="landing_signin").label, "Sign in")
        self.assertEqual(app.button(key="landing_get_started").label, "Get started")
        self.assertEqual(app.button(key="landing_analyze").label, "Check a Job Now")
        self.assertEqual(app.button(key="landing_final_analyze").label, "Analyze a Job Now")
        self.assertEqual(app.button(key="landing_role_candidate").label, "Continue as candidate")
        self.assertEqual(app.button(key="landing_role_company").label, "Continue as company")
        self.assertEqual(app.button(key="landing_role_admin").label, "Admin portal")

    def test_landing_actions_open_existing_auth_roles_without_creating_a_session(self):
        app = AppTest.from_string(LANDING_SCRIPT).run()
        app.button(key="landing_role_company").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["public_view"], "auth")
        self.assertEqual(app.session_state["auth_view"], "Sign in")
        self.assertEqual(app.session_state["auth_login_role"], "Company")
        self.assertNotIn("auth_token", app.session_state)

        app = AppTest.from_string(LANDING_SCRIPT).run()
        app.button(key="landing_role_admin").click().run()
        self.assertEqual(app.session_state["public_view"], "auth")
        self.assertEqual(app.session_state["auth_login_role"], "Admin")
        self.assertNotIn("auth_token", app.session_state)

    def test_get_started_opens_candidate_registration(self):
        app = AppTest.from_string(LANDING_SCRIPT).run()
        app.button(key="landing_get_started").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["public_view"], "auth")
        self.assertEqual(app.session_state["auth_view"], "Create account")
        self.assertEqual(app.session_state["auth_register_role"], "Candidate")


if __name__ == "__main__":
    unittest.main()

