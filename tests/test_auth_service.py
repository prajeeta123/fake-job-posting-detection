"""Security and ownership checks for local account storage."""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from utils import auth_service


class AuthServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_auth.sqlite3"
        auth_service.initialize_database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_candidate_login_role_check_logout_and_private_history(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "Taylor@Example.test", "a long candidate password", "candidate", db_path=self.db_path
        )
        company = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        with patch.dict(os.environ, {
            "SCAMLENS_ADMIN_EMAIL": "root@example.test",
            "SCAMLENS_ADMIN_PASSWORD": "a unique initial admin password",
        }):
            auth_service.provision_admin_from_env(self.db_path)
        admin = next(account for account in auth_service.list_users(self.db_path) if account["role"] == "admin")
        connection = sqlite3.connect(self.db_path)
        try:
            stored_hash = connection.execute("SELECT password_hash FROM users WHERE id=?", (candidate["id"],)).fetchone()[0]
        finally:
            connection.close()
        self.assertNotIn("a long candidate password", stored_hash)
        self.assertTrue(stored_hash.startswith("scrypt$"))

        self.assertIsNone(auth_service.authenticate_user("taylor@example.test", "wrong long password", "candidate", self.db_path))
        self.assertIsNone(auth_service.authenticate_user("taylor@example.test", "a long candidate password", "admin", self.db_path))
        token = auth_service.authenticate_user("taylor@example.test", "a long candidate password", "candidate", self.db_path)
        self.assertIsNotNone(token)
        self.assertEqual(auth_service.get_authenticated_user(token, self.db_path)["role"], "candidate")

        record = {"title": "Analyst", "company": "Example", "prediction": "Likely legitimate",
                  "probability": 0.1, "mode": "Balanced", "threshold": 0.5,
                  "timestamp": "2026-11-28T10:00:00+00:00"}
        auth_service.record_analysis(candidate["id"], record, ["A contact email was included."], self.db_path)
        self.assertEqual(len(auth_service.get_user_analyses(candidate["id"], self.db_path)), 1)
        self.assertEqual(auth_service.get_user_analyses(company["id"], self.db_path), [])
        self.assertEqual(auth_service.get_admin_stats(self.db_path)["analyses"], 1)
        self.assertEqual(auth_service.get_admin_analytics(self.db_path)["indicators"]["A contact email was included."], 1)

        with self.assertRaisesRegex(ValueError, "active administrator"):
            auth_service.set_user_status(candidate["id"], "inactive", company["id"], self.db_path)
        auth_service.set_user_status(candidate["id"], "inactive", admin["id"], self.db_path)
        self.assertIsNone(auth_service.get_authenticated_user(token, self.db_path))
        auth_service.logout(token, self.db_path)
        self.assertEqual(auth_service.get_user_analyses(candidate["id"], self.db_path)[0]["indicators"], ["A contact email was included."])

    def test_duplicate_email_company_validation_and_admin_provision_once(self):
        auth_service.register_user("Casey", "same@example.test", "some secure candidate pass", "candidate", db_path=self.db_path)
        with self.assertRaisesRegex(ValueError, "already exists"):
            auth_service.register_user("Another", "SAME@example.test", "some secure candidate pass", "candidate", db_path=self.db_path)
        with self.assertRaisesRegex(ValueError, "company name"):
            auth_service.register_user("Company", "company@example.test", "some secure company pass", "company", db_path=self.db_path)
        with self.assertRaisesRegex(ValueError, "at least 12"):
            auth_service.register_user("Short", "short@example.test", "short", "candidate", db_path=self.db_path)
        with self.assertRaisesRegex(ValueError, "Only Candidate and Company"):
            auth_service.register_user("Admin", "admin@example.test", "some secure admin password", "admin", db_path=self.db_path)

        with patch.dict(os.environ, {
            "SCAMLENS_ADMIN_EMAIL": "root@example.test",
            "SCAMLENS_ADMIN_PASSWORD": "a unique initial admin password",
        }):
            self.assertEqual(auth_service.provision_admin_from_env(self.db_path), "Admin account initialized")
            self.assertEqual(auth_service.provision_admin_from_env(self.db_path), "admin exists")
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(auth_service.provision_admin_from_env(self.db_path), "admin exists")
        admins = [account for account in auth_service.list_users(self.db_path) if account["role"] == "admin"]
        self.assertEqual(len(admins), 1)
        self.assertIsNone(auth_service.authenticate_user("root@example.test", "a unique initial admin password", "candidate", self.db_path))
        token = auth_service.authenticate_user("root@example.test", "a unique initial admin password", "admin", self.db_path)
        self.assertEqual(auth_service.get_authenticated_user(token, self.db_path)["role"], "admin")
        with self.assertRaisesRegex(ValueError, "own administrator"):
            auth_service.set_user_status(admins[0]["id"], "inactive", admins[0]["id"], self.db_path)

if __name__ == "__main__":
    unittest.main()
