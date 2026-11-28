"""Integration checks for landing-to-auth routing and demo role access."""

import os
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

PROJECT_DIR = Path(__file__).resolve().parents[1]
APP_PATH = PROJECT_DIR / "app.py"
sys.path.insert(0, str(PROJECT_DIR))

from utils import auth_service


class PublicAuthFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "public_auth.sqlite3"
        self.environment = patch.dict(os.environ, {
            "SCAMLENS_AUTH_DB": str(self.db_path),
            "SCAMLENS_DEMO_MODE": "false",
            "SCAMLENS_ADMIN_EMAIL": "",
            "SCAMLENS_ADMIN_PASSWORD": "",
        })
        self.environment.start()
        # The service reads this once during import; point AppTest at this fixture DB.
        auth_service.DEFAULT_DB_PATH = self.db_path
        self.app = AppTest.from_file(str(APP_PATH), default_timeout=120).run()

    def tearDown(self):
        self.environment.stop()
        self.temp_dir.cleanup()

    def _open_demo_signin(self, role):
        self.assertFalse(self.app.exception)
        self.app.button(key="landing_signin").click().run()
        self.assertFalse(self.app.exception)
        self.assertFalse(any(button.key and button.key.startswith("auth_demo_") for button in self.app.button))

        os.environ["SCAMLENS_DEMO_MODE"] = "true"
        self.app.run()
        self.assertFalse(self.app.exception)
        demo_button = self.app.button(key=f"auth_demo_{role}")
        demo_button.click().run()

        account = auth_service.DEMO_ACCOUNTS[role]
        self.assertEqual(self.app.text_input(key="auth_login_email").value, account["email"])
        self.assertEqual(self.app.text_input(key="auth_login_password").value, account["password"])
        self.assertEqual(self.app.selectbox(key="auth_login_role").value, role.title())
        return account

    def _submit_login(self, expected_role):
        self.app.form_submit_button[0].click().run()
        self.assertFalse(self.app.exception)
        token = self.app.session_state["auth_token"]
        user = auth_service.get_authenticated_user(token, self.db_path)
        self.assertEqual(user["role"], expected_role)
        expected_page = "Admin Dashboard" if expected_role == "admin" else "Dashboard"
        self.assertEqual(self.app.session_state["active_page"], expected_page)

    def test_candidate_demo_signin_and_logout(self):
        self._open_demo_signin("candidate")
        self._submit_login("candidate")
        self.app.button(key="signout_button").click().run()
        self.assertFalse(self.app.exception)
        self.assertNotIn("auth_token", self.app.session_state)
        self.assertEqual(self.app.session_state["public_view"], "landing")

    def test_company_demo_signin_routes_to_company_dashboard(self):
        self._open_demo_signin("company")
        self._submit_login("company")

    def test_admin_demo_signin_routes_to_admin_dashboard(self):
        self._open_demo_signin("admin")
        self._submit_login("admin")


if __name__ == "__main__":
    unittest.main()
