"""Security and ownership checks for local account storage."""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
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

    def test_failed_login_attempts_are_throttled_and_success_resets_them(self):
        candidate = auth_service.register_user(
            "Locked Candidate",
            "locked@example.test",
            "a sufficiently strong password",
            "candidate",
            db_path=self.db_path,
        )
        for _ in range(10):
            self.assertIsNone(
                auth_service.authenticate_user(
                    "locked@example.test",
                    "wrong password 123",
                    "candidate",
                    self.db_path,
                )
            )
        self.assertIsNone(
            auth_service.authenticate_user(
                "locked@example.test",
                "a sufficiently strong password",
                "candidate",
                self.db_path,
            )
        )
        with auth_service._connect(self.db_path) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM login_attempts WHERE email=? AND succeeded=0",
                ("locked@example.test",),
            ).fetchone()[0]
        self.assertEqual(count, 10)
        self.assertIsNotNone(candidate)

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
        authenticated = auth_service.get_authenticated_user(token, self.db_path)
        self.assertEqual(authenticated["role"], "candidate")
        self.assertIsNotNone(authenticated["last_login_at"])

        record = {"title": "Analyst", "company": "Example", "prediction": "Likely legitimate",
                  "probability": 0.1, "mode": "Balanced", "threshold": 0.5,
                  "timestamp": "2026-11-28T10:00:00+00:00"}
        auth_service.record_analysis(candidate["id"], record, ["A contact email was included."], self.db_path)
        self.assertEqual(len(auth_service.get_user_analyses(candidate["id"], self.db_path)), 1)
        self.assertEqual(auth_service.get_user_analyses(company["id"], self.db_path), [])
        self.assertEqual(auth_service.get_admin_stats(self.db_path)["analyses"], 1)
        self.assertEqual(
            auth_service.get_admin_stats(self.db_path)["users_by_role"],
            {"candidate": 1, "company": 1, "admin": 1},
        )
        self.assertEqual(auth_service.get_admin_analytics(self.db_path)["indicators"]["A contact email was included."], 1)

        with self.assertRaisesRegex(ValueError, "active administrator"):
            auth_service.set_user_status(candidate["id"], "inactive", company["id"], self.db_path)
        status_changed_at = "2026-11-29T11:00:00+00:00"
        with patch.object(auth_service, "_timestamp", return_value=status_changed_at):
            auth_service.set_user_status(candidate["id"], "inactive", admin["id"], self.db_path)
        with closing(sqlite3.connect(self.db_path)) as connection:
            updated_at = connection.execute(
                "SELECT updated_at FROM users WHERE id=?", (candidate["id"],)
            ).fetchone()[0]
        self.assertEqual(updated_at, status_changed_at)
        self.assertIsNone(auth_service.get_authenticated_user(token, self.db_path))
        auth_service.logout(token, self.db_path)
        self.assertIn(candidate["email"], [account["email"] for account in auth_service.list_users(self.db_path)])
        self.assertEqual(auth_service.get_user_analyses(candidate["id"], self.db_path)[0]["indicators"], ["A contact email was included."])

    def test_analysis_inputs_are_persistent_and_private_to_the_owner(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate", db_path=self.db_path
        )
        company = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        record = {"title": "Analyst", "company": "Example", "prediction": "Likely legitimate",
                  "probability": 0.1, "mode": "Balanced", "threshold": 0.5,
                  "timestamp": "2026-11-28T10:00:00+00:00"}
        analysis_id = auth_service.record_analysis(
            candidate["id"],
            record,
            ["A contact email was included."],
            self.db_path,
            inputs={"job_description": "Review postings", "minimum_salary": 1000},
            model_identifier="frozen-model-test",
        )

        auth_service.initialize_database(self.db_path)
        details = auth_service.get_analysis_details(candidate["id"], analysis_id, self.db_path)
        self.assertEqual(details["inputs"]["job_description"], "Review postings")
        self.assertEqual(details["model_identifier"], "frozen-model-test")
        self.assertEqual(details["probability"], 0.1)
        self.assertIsNone(auth_service.get_analysis_details(company["id"], analysis_id, self.db_path))

        auth_service.clear_user_analyses(candidate["id"], self.db_path)
        self.assertIsNone(auth_service.get_analysis_details(candidate["id"], analysis_id, self.db_path))

    def test_candidate_history_filters_search_sort_and_paginates_owned_rows(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        other_candidate = auth_service.register_user(
            "Jordan Candidate", "jordan@example.test", "another long candidate password", "candidate",
            db_path=self.db_path,
        )
        company_user = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )

        def save_analysis(user_id, title, company, prediction, timestamp, description=""):
            return auth_service.record_analysis(
                user_id,
                {
                    "title": title,
                    "company": company,
                    "prediction": prediction,
                    "probability": 0.8 if prediction == "Potentially fraudulent" else 0.1,
                    "mode": "Balanced",
                    "threshold": 0.5,
                    "timestamp": timestamp,
                },
                db_path=self.db_path,
                inputs={"job_description": description},
            )

        first_id = save_analysis(
            candidate["id"], "Finance analyst", "Example% Labs", "Potentially fraudulent",
            "2026-06-02T12:00:00+00:00", "Review fees before applying.",
        )
        second_id = save_analysis(
            candidate["id"], "Data analyst", "Data Works", "Likely legitimate",
            "2026-06-03T12:00:00+00:00",
        )
        third_id = save_analysis(
            candidate["id"], "Operations analyst", "Ops Ltd", "Likely legitimate",
            "2026-06-04T12:00:00+00:00",
        )
        save_analysis(
            other_candidate["id"], "Finance analyst", "Example% Labs", "Potentially fraudulent",
            "2026-06-05T12:00:00+00:00",
        )
        save_analysis(
            company_user["id"], "Finance analyst", "Example% Labs", "Potentially fraudulent",
            "2026-06-06T12:00:00+00:00",
        )

        all_rows = auth_service.list_candidate_analysis_history(candidate["id"], self.db_path)
        self.assertEqual(all_rows["total"], 3)
        self.assertEqual([row["title"] for row in all_rows["records"]], [
            "Operations analyst", "Data analyst", "Finance analyst"
        ])
        self.assertEqual([row["id"] for row in all_rows["records"]], [third_id, second_id, first_id])
        self.assertEqual(all_rows["records"][0]["timestamp"], "2026-06-04T12:00:00+00:00")
        self.assertEqual(all_rows["records"][0]["description_preview"], "")

        literal_percent = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path, search="%", limit=5
        )
        self.assertEqual(literal_percent["total"], 1)
        self.assertEqual(literal_percent["records"][0]["id"], first_id)
        self.assertEqual(
            auth_service.list_candidate_analysis_history(
                candidate["id"], self.db_path, search="' OR 1=1 --"
            )["total"],
            0,
        )
        fraudulent = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path, prediction="Potentially fraudulent"
        )
        self.assertEqual([row["id"] for row in fraudulent["records"]], [first_id])
        date_filtered = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path,
            start_date=date(2026, 6, 3), end_date=date(2026, 6, 3),
        )
        self.assertEqual([row["id"] for row in date_filtered["records"]], [second_id])
        oldest = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path, sort="oldest", limit=1, offset=0
        )
        second_page = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path, sort="oldest", limit=1, offset=1
        )
        self.assertEqual(oldest["records"][0]["id"], first_id)
        self.assertEqual(second_page["records"][0]["id"], second_id)
        self.assertEqual(oldest["total"], 3)
        with self.assertRaisesRegex(ValueError, "Prediction filter"):
            auth_service.list_candidate_analysis_history(candidate["id"], self.db_path, prediction="unknown")
        with self.assertRaisesRegex(ValueError, "Pagination"):
            auth_service.list_candidate_analysis_history(candidate["id"], self.db_path, limit=101)

    def test_candidate_bookmarks_and_report_reads_enforce_ownership_and_cascade(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        other_candidate = auth_service.register_user(
            "Jordan Candidate", "jordan@example.test", "another long candidate password", "candidate",
            db_path=self.db_path,
        )
        company_user = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        record_id = auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Product analyst",
                "company": "Example Ltd",
                "prediction": "Potentially fraudulent",
                "probability": 0.91,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-06-02T12:00:00+00:00",
            },
            ["A deposit request was mentioned."],
            self.db_path,
            inputs={"job_description": "Long historical description", "job_location": "Remote"},
            model_identifier="frozen-model-test",
        )

        self.assertTrue(auth_service.add_candidate_analysis_bookmark(candidate["id"], record_id, self.db_path))
        self.assertFalse(auth_service.add_candidate_analysis_bookmark(candidate["id"], record_id, self.db_path))
        self.assertFalse(auth_service.add_candidate_analysis_bookmark(other_candidate["id"], record_id, self.db_path))
        with auth_service._connect(self.db_path) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO analysis_bookmarks(user_id,analysis_id,created_at) VALUES (?,?,?)",
                    (other_candidate["id"], record_id, "2026-06-02T12:00:00+00:00"),
                )
        self.assertIsNone(auth_service.get_candidate_analysis_report(other_candidate["id"], record_id, self.db_path))
        report = auth_service.get_candidate_analysis_report(candidate["id"], record_id, self.db_path)
        self.assertEqual(report["inputs"]["job_description"], "Long historical description")
        self.assertEqual(report["model_identifier"], "frozen-model-test")
        self.assertEqual(report["indicators"], ["A deposit request was mentioned."])
        self.assertTrue(report["is_saved"])
        saved = auth_service.list_candidate_analysis_history(
            candidate["id"], self.db_path, saved_only=True
        )
        self.assertEqual(saved["total"], 1)
        self.assertFalse(auth_service.remove_candidate_analysis_bookmark(other_candidate["id"], record_id, self.db_path))
        self.assertTrue(auth_service.remove_candidate_analysis_bookmark(candidate["id"], record_id, self.db_path))
        self.assertFalse(auth_service.remove_candidate_analysis_bookmark(candidate["id"], record_id, self.db_path))
        with self.assertRaisesRegex(ValueError, "analysis ID"):
            auth_service.get_candidate_analysis_report(candidate["id"], 2**80, self.db_path)
        with self.assertRaisesRegex(ValueError, "analysis ID"):
            auth_service.add_candidate_analysis_bookmark(candidate["id"], True, self.db_path)

        self.assertTrue(auth_service.add_candidate_analysis_bookmark(candidate["id"], record_id, self.db_path))
        self.assertEqual(auth_service.clear_candidate_analysis_history(candidate["id"], self.db_path), 1)
        self.assertIsNone(auth_service.get_candidate_analysis_report(candidate["id"], record_id, self.db_path))
        with auth_service._connect(self.db_path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM analysis_bookmarks").fetchone()[0], 0)
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

        with self.assertRaisesRegex(auth_service.AuthorizationError, "Candidate account"):
            auth_service.list_candidate_analysis_history(company_user["id"], self.db_path)
        with self.assertRaisesRegex(auth_service.AuthorizationError, "Candidate account"):
            auth_service.clear_candidate_analysis_history(company_user["id"], self.db_path)

    def test_candidate_history_handles_empty_results_and_database_errors(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        empty = auth_service.list_candidate_analysis_history(candidate["id"], self.db_path)
        self.assertEqual(empty, {"records": [], "total": 0})
        with self.assertRaises(auth_service.DatabaseError):
            auth_service.list_candidate_analysis_history(candidate["id"], self.temp_dir.name)

    def test_candidate_history_csv_export_is_owned_filtered_and_unpaginated(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        other_candidate = auth_service.register_user(
            "Jordan Candidate", "jordan@example.test", "another long candidate password", "candidate",
            db_path=self.db_path,
        )
        for index in range(25):
            auth_service.record_analysis(
                candidate["id"],
                {
                    "title": f"Analyst {index}",
                    "company": "Example Finance",
                    "prediction": "Potentially fraudulent",
                    "probability": 0.8,
                    "mode": "Balanced",
                    "threshold": 0.5,
                    "timestamp": f"2026-06-02T12:{index:02}:00+00:00",
                },
                db_path=self.db_path,
                inputs={"job_description": "Private description"},
            )
        auth_service.record_analysis(
            other_candidate["id"],
            {
                "title": "Analyst from another account",
                "company": "Private company",
                "prediction": "Potentially fraudulent",
                "probability": 0.9,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-06-02T13:00:00+00:00",
            },
            db_path=self.db_path,
        )

        exported = auth_service.export_candidate_analysis_history_csv(
            candidate["id"],
            self.db_path,
            search="Analyst",
            prediction="Potentially fraudulent",
            start_date=date(2026, 6, 2),
            end_date=date(2026, 6, 2),
        )
        rows = list(csv.DictReader(io.StringIO(exported.decode("utf-8"))))
        self.assertEqual(len(rows), 25)
        self.assertEqual(rows[0]["title"], "Analyst 24")
        self.assertTrue(all(row["company"] == "Example Finance" for row in rows))
        self.assertNotIn("Private description", exported.decode("utf-8"))
        with self.assertRaises(auth_service.DatabaseError):
            auth_service.export_candidate_analysis_history_csv(candidate["id"], self.temp_dir.name)

    def test_admin_dashboard_aggregates_apply_filters_and_exclude_posting_inputs(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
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

        auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Finance analyst",
                "company": "Finance Ltd",
                "prediction": "Potentially fraudulent",
                "probability": 0.8,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-06-02T10:00:00+00:00",
            },
            db_path=self.db_path,
            inputs={"industry": "Finance", "job_description": "private posting text"},
        )
        auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Data analyst",
                "company": "Example Ltd",
                "prediction": "Likely legitimate",
                "probability": 0.1,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-06-03T10:00:00+00:00",
            },
            db_path=self.db_path,
            inputs={"industry": "Technology"},
        )
        auth_service.record_analysis(
            company["id"],
            {
                "title": "Finance consultant",
                "company": "Example Company",
                "prediction": "Potentially fraudulent",
                "probability": 0.9,
                "mode": "High recall",
                "threshold": 0.4,
                "timestamp": "2026-06-04T10:00:00+00:00",
            },
            db_path=self.db_path,
            inputs={"industry": "Finance"},
        )
        with closing(sqlite3.connect(self.db_path)) as connection:
            connection.execute(
                "UPDATE users SET created_at=CASE role "
                "WHEN 'candidate' THEN '2026-06-02T09:00:00+00:00' "
                "WHEN 'company' THEN '2026-06-03T09:00:00+00:00' "
                "ELSE '2026-06-04T09:00:00+00:00' END"
            )
            connection.commit()

        all_data = auth_service.get_admin_dashboard_data(
            self.db_path, date(2026, 6, 2), date(2026, 6, 4), interval="week"
        )
        self.assertEqual(all_data["summary"]["total_users"], 3)
        self.assertEqual(all_data["summary"]["candidates"], 1)
        self.assertEqual(all_data["summary"]["companies"], 1)
        self.assertEqual(all_data["summary"]["total_analyses"], 3)
        self.assertEqual(all_data["summary"]["suspicious"], 2)
        self.assertEqual(all_data["summary"]["legitimate"], 1)
        self.assertAlmostEqual(all_data["summary"]["suspicious_rate"], 2 / 3)
        self.assertEqual(all_data["prediction_distribution"], {
            "Potentially fraudulent": 2,
            "Likely legitimate": 1,
        })
        self.assertEqual(all_data["fraud_categories"], [{"industry": "Finance", "detections": 2}])
        self.assertEqual(all_data["analysis_trend"][0]["period"], "2026-W22")
        self.assertEqual(sum(row["count"] for row in all_data["confidence_distribution"]), 3)
        self.assertNotIn("inputs_json", all_data["recent_analyses"][0])
        self.assertNotIn("password_hash", all_data["recent_users"][0])

        filtered = auth_service.get_admin_dashboard_data(
            self.db_path,
            date(2026, 6, 2),
            date(2026, 6, 4),
            prediction="Potentially fraudulent",
            role="candidate",
            search="Taylor",
            interval="day",
        )
        self.assertEqual(filtered["summary"]["total_users"], 1)
        self.assertEqual(filtered["summary"]["total_analyses"], 1)
        self.assertEqual(filtered["summary"]["suspicious"], 1)
        self.assertEqual(filtered["summary"]["suspicious_rate"], 1)
        self.assertEqual(filtered["fraud_categories"], [{"industry": "Finance", "detections": 1}])
        self.assertEqual(filtered["recent_analyses"][0]["user"], "Taylor Candidate")

    def test_admin_user_search_is_filtered_paginated_and_treats_wildcards_literally(self):
        auth_service.register_user(
            "Percent% Candidate", "percent@example.test", "a long candidate password", "candidate",
            db_path=self.db_path,
        )
        auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )

        literal_percent = auth_service.search_admin_users(search="%", db_path=self.db_path)
        self.assertEqual(literal_percent["total"], 1)
        self.assertEqual(literal_percent["users"][0]["name"], "Percent% Candidate")
        self.assertNotIn("password_hash", literal_percent["users"][0])

        companies = auth_service.search_admin_users(
            role="company", status="active", limit=1, offset=0, db_path=self.db_path
        )
        self.assertEqual(companies["total"], 1)
        self.assertEqual(companies["users"][0]["role"], "company")
        self.assertEqual(
            auth_service.search_admin_users(search="' OR 1=1 --", db_path=self.db_path)["total"],
            0,
        )
        with self.assertRaisesRegex(ValueError, "role filter"):
            auth_service.search_admin_users(role="owner", db_path=self.db_path)
        with self.assertRaisesRegex(ValueError, "pagination"):
            auth_service.search_admin_users(limit=101, db_path=self.db_path)

    def test_admin_dashboard_handles_empty_database_and_reports_database_errors(self):
        data = auth_service.get_admin_dashboard_data(self.db_path)
        self.assertEqual(data["summary"]["total_users"], 0)
        self.assertEqual(data["summary"]["total_analyses"], 0)
        self.assertEqual(data["summary"]["suspicious_rate"], 0)
        self.assertEqual(data["analysis_trend"], [])
        self.assertEqual(data["recent_users"], [])
        with self.assertRaises(auth_service.DatabaseError):
            auth_service.get_admin_dashboard_data(self.temp_dir.name)

    def test_assistant_history_persists_per_user_and_can_be_cleared(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate", db_path=self.db_path
        )
        company = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        auth_service.record_chat_exchange(
            candidate["id"], "A recruiter asks for fees", "Never pay to apply.", self.db_path
        )
        with self.assertRaisesRegex(ValueError, "Candidate account"):
            auth_service.record_chat_exchange(
                company["id"], "Review a job", "Company accounts cannot use Candidate chat.", self.db_path
            )

        auth_service.initialize_database(self.db_path)
        history = auth_service.get_user_chat_history(candidate["id"], self.db_path)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["message"], "A recruiter asks for fees")
        self.assertEqual(history[0]["response"], "Never pay to apply.")
        self.assertEqual(auth_service.get_user_chat_history(company["id"], self.db_path), [])

        auth_service.clear_user_chat_history(candidate["id"], self.db_path)
        self.assertEqual(auth_service.get_user_chat_history(candidate["id"], self.db_path), [])

    def test_sql_like_chat_text_is_stored_as_data_and_foreign_keys_are_enforced(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate", db_path=self.db_path
        )
        message = "Fee request'); DROP TABLE users; --"
        auth_service.record_chat_exchange(candidate["id"], message, "Review the employer independently.", self.db_path)

        history = auth_service.get_user_chat_history(candidate["id"], self.db_path)
        self.assertEqual(history[0]["message"], message)
        self.assertEqual([account["email"] for account in auth_service.list_users(self.db_path)], [candidate["email"]])
        with auth_service._connect(self.db_path) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO auth_sessions(token_hash,user_id,created_at,expires_at) VALUES (?,?,?,?)",
                    ("orphan-session", 999, "2026-01-01T00:00:00+00:00", "2026-01-02T00:00:00+00:00"),
                )
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_legacy_database_migration_preserves_existing_records(self):
        legacy_path = Path(self.temp_dir.name) / "legacy.sqlite3"
        connection = sqlite3.connect(legacy_path)
        connection.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('candidate','company','admin')),
                status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','inactive')),
                company_name TEXT NOT NULL DEFAULT '', company_website TEXT NOT NULL DEFAULT '',
                company_industry TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
            );
            CREATE TABLE auth_sessions (
                token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL, expires_at TEXT NOT NULL
            );
            CREATE TABLE analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL, company TEXT NOT NULL,
                prediction TEXT NOT NULL CHECK(prediction IN ('Potentially fraudulent','Likely legitimate')),
                probability REAL NOT NULL CHECK(probability >= 0 AND probability <= 1),
                mode TEXT NOT NULL, threshold REAL NOT NULL CHECK(threshold >= 0 AND threshold <= 1),
                indicators_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL
            );
            """
        )
        connection.execute(
            "INSERT INTO users(name,email,password_hash,role,status,created_at) VALUES (?,?,?,?,?,?)",
            ("Legacy Candidate", "legacy@example.test", auth_service.hash_password("a legacy secure password"), "candidate", "active", "2026-01-01T00:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO analyses(user_id,title,company,prediction,probability,mode,threshold,created_at) "
            "VALUES (1,?,?,?,?,?,?,?)",
            ("Legacy role", "Legacy employer", "Likely legitimate", 0.2, "Balanced", 0.5, "2026-01-02T00:00:00+00:00"),
        )
        connection.commit()
        connection.close()

        auth_service.initialize_database(legacy_path)
        with auth_service._connect(legacy_path) as migrated:
            self.assertEqual(migrated.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0], 5)
            self.assertIsNotNone(migrated.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='analysis_bookmarks'"
            ).fetchone())
            self.assertIsNotNone(migrated.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='job_listings'"
            ).fetchone())
            self.assertIsNotNone(migrated.execute(
                "SELECT 1 FROM sqlite_master WHERE type='index' AND name='ix_users_role_status'"
            ).fetchone())
        account = auth_service.authenticate_user(
            "legacy@example.test", "a legacy secure password", "candidate", legacy_path
        )
        self.assertIsNotNone(account)
        legacy_history = auth_service.get_user_analyses(1, legacy_path)
        self.assertEqual(len(legacy_history), 1)
        self.assertEqual(legacy_history[0]["title"], "Legacy role")
        self.assertEqual(
            auth_service.get_analysis_details(1, legacy_history[0]["id"], legacy_path)["inputs"],
            {},
        )
        self.assertEqual(auth_service.get_user_chat_history(1, legacy_path), [])

    def test_online_backup_contains_persisted_records(self):
        candidate = auth_service.register_user(
            "Taylor Candidate", "taylor@example.test", "a long candidate password", "candidate", db_path=self.db_path
        )
        backup_path = Path(self.temp_dir.name) / "backups" / "snapshot.sqlite3"
        result = auth_service.create_database_backup(self.db_path, backup_path)

        self.assertEqual(result, backup_path)
        self.assertTrue(result.is_file())
        self.assertEqual(auth_service.list_users(result)[0]["id"], candidate["id"])
        with self.assertRaises(FileExistsError):
            auth_service.create_database_backup(self.db_path, backup_path)

    def test_database_health_and_validated_restore_preserve_records(self):
        candidate = auth_service.register_user(
            "Database Candidate",
            "database.candidate@example.test",
            "a sufficiently strong password",
            "candidate",
            db_path=self.db_path,
        )
        analysis_id = auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Persistent Analyst",
                "company": "Example Ltd",
                "prediction": "Likely legitimate",
                "probability": 0.2,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-12-03T09:00:00+00:00",
            },
            db_path=self.db_path,
        )
        health = auth_service.validate_database(self.db_path)
        self.assertTrue(health["valid"])
        self.assertEqual(health["schema_version"], 5)
        self.assertEqual(health["foreign_key_violations"], 0)
        self.assertEqual(health["missing_tables"], [])

        backup_path = Path(self.temp_dir.name) / "restore-source.sqlite3"
        auth_service.create_database_backup(self.db_path, backup_path)
        destination_path = Path(self.temp_dir.name) / "restored.sqlite3"
        result = auth_service.restore_database_backup(backup_path, destination_path)
        self.assertTrue(Path(result["restored"]).is_file())
        self.assertIsNone(result["safety_backup"])
        restored = auth_service.get_analysis_details(candidate["id"], analysis_id, destination_path)
        self.assertEqual(restored["title"], "Persistent Analyst")

    def test_invalid_analysis_records_and_cross_owner_reads_are_rejected(self):
        candidate = auth_service.register_user(
            "Taylor Candidate",
            "taylor.invalid@example.test",
            "a sufficiently strong password",
            "candidate",
            db_path=self.db_path,
        )
        other = auth_service.register_user(
            "Jordan Candidate",
            "jordan.invalid@example.test",
            "another sufficiently strong password",
            "candidate",
            db_path=self.db_path,
        )
        record_id = auth_service.record_analysis(
            candidate["id"],
            {
                "title": "Private Analyst",
                "company": "Private Ltd",
                "prediction": "Likely legitimate",
                "probability": 0.25,
                "mode": "Balanced",
                "threshold": 0.5,
                "timestamp": "2026-12-03T10:00:00+00:00",
            },
            db_path=self.db_path,
        )
        self.assertIsNone(auth_service.get_analysis_details(other["id"], record_id, self.db_path))
        with self.assertRaisesRegex(ValueError, "requires probability"):
            auth_service.record_analysis(
                candidate["id"],
                {
                    "title": "Incomplete",
                    "company": "Example",
                    "prediction": "Likely legitimate",
                    "mode": "Balanced",
                    "threshold": 0.5,
                    "timestamp": "2026-12-03T10:00:00+00:00",
                },
                db_path=self.db_path,
            )
        with self.assertRaisesRegex(ValueError, "probability and threshold"):
            auth_service.record_analysis(
                candidate["id"],
                {
                    "title": "Invalid range",
                    "company": "Example",
                    "prediction": "Likely legitimate",
                    "probability": 1.5,
                    "mode": "Balanced",
                    "threshold": 0.5,
                    "timestamp": "2026-12-03T10:00:00+00:00",
                },
                db_path=self.db_path,
            )

    def test_database_context_rolls_back_failed_transactions(self):
        with self.assertRaisesRegex(RuntimeError, "force rollback"):
            with auth_service._connect(self.db_path) as connection:
                connection.execute(
                    "INSERT INTO users(name,email,password_hash,role,created_at,updated_at) VALUES (?,?,?,?,?,?)",
                    ("Rollback User", "rollback@example.test", "not-a-login-hash", "candidate", "2026-01-01", "2026-01-01"),
                )
                raise RuntimeError("force rollback")
        self.assertEqual(auth_service.list_users(self.db_path), [])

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

    def test_company_profile_and_login_timestamp_persist(self):
        company = auth_service.register_user(
            "Morgan Recruiter", "morgan@example.test", "a different company password", "company",
            "Example Company", self.db_path,
        )
        auth_service.update_profile(
            company["id"], "Morgan Recruiter", "Example Company", "https://example.test", "Technology", self.db_path
        )
        token = auth_service.authenticate_user(
            "morgan@example.test", "a different company password", "company", self.db_path
        )

        auth_service.initialize_database(self.db_path)
        persisted = auth_service.get_authenticated_user(token, self.db_path)
        self.assertEqual(persisted["company_website"], "https://example.test")
        self.assertEqual(persisted["company_industry"], "Technology")
        self.assertEqual(persisted["name"], "Morgan Recruiter")
        self.assertIsNotNone(persisted["updated_at"])
        self.assertIsNotNone(persisted["last_login_at"])

    def test_concurrent_admin_provisioning_creates_only_one_administrator(self):
        with patch.dict(os.environ, {
            "SCAMLENS_ADMIN_EMAIL": "root@example.test",
            "SCAMLENS_ADMIN_PASSWORD": "a unique initial admin password",
        }):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(
                    lambda _index: auth_service.provision_admin_from_env(self.db_path),
                    range(2),
                ))

        admins = [account for account in auth_service.list_users(self.db_path) if account["role"] == "admin"]
        self.assertEqual(len(admins), 1)
        self.assertCountEqual(results, ["Admin account initialized", "admin exists"])


if __name__ == "__main__":
    unittest.main()
