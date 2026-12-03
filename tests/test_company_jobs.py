import tempfile
import unittest
from pathlib import Path

from utils import auth_service


class CompanyJobTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "company_jobs.sqlite3"
        auth_service.initialize_database(self.db_path)
        self.company = auth_service.register_user(
            "Morgan Recruiter",
            "morgan.company@example.test",
            "a sufficiently strong password",
            "company",
            "Example Ltd",
            self.db_path,
        )
        self.other = auth_service.register_user(
            "Jordan Recruiter",
            "jordan.company@example.test",
            "another sufficiently strong password",
            "company",
            "Other Ltd",
            self.db_path,
        )
        self.candidate = auth_service.register_user(
            "Taylor Candidate",
            "taylor.candidate@example.test",
            "candidate password 123",
            "candidate",
            db_path=self.db_path,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_company_profile_and_job_ownership(self):
        profile = auth_service.update_company_profile(
            self.company["id"],
            company_name="Example Ltd",
            description="We build useful software.",
            website="https://example.test",
            industry="Technology",
            location="Remote",
            contact_email="jobs@example.test",
            phone="+1 555 0100",
            db_path=self.db_path,
        )
        self.assertEqual(profile["company_description"], "We build useful software.")
        with self.assertRaisesRegex(ValueError, "valid company website"):
            auth_service.update_company_profile(
                self.company["id"], website="javascript:alert(1)", db_path=self.db_path
            )
        with self.assertRaises(auth_service.AuthorizationError):
            auth_service.get_company_profile(self.candidate["id"], self.db_path)

    def test_create_filter_update_close_and_delete_job(self):
        job = auth_service.create_job_listing(
            self.company["id"],
            {
                "title": "Finance Analyst",
                "description": "Review financial reports.",
                "category": "Finance",
                "location": "London",
                "employment_type": "Full-time",
                "work_mode": "Hybrid",
                "minimum_salary": 50000,
                "maximum_salary": 70000,
                "currency": "GBP",
                "salary_period": "Annual",
                "application_deadline": "2026-12-31",
                "application_url": "https://example.test/careers",
                "status": "active",
                "idempotency_key": "same-request",
            },
            self.db_path,
        )
        duplicate = auth_service.create_job_listing(
            self.company["id"],
            idempotency_key="same-request",
            title="A different title",
            description="A different description",
            db_path=self.db_path,
        )
        self.assertEqual(duplicate["id"], job["id"])
        filtered = auth_service.list_company_jobs(
            self.company["id"],
            self.db_path,
            search="Finance",
            status="active",
            category="Finance",
            employment_type="Full-time",
        )
        self.assertEqual(filtered["total"], 1)
        updated = auth_service.update_job_listing(
            self.company["id"], job["id"], {"location": "Remote"}, db_path=self.db_path
        )
        self.assertEqual(updated["location"], "Remote")
        self.assertIsNone(auth_service.get_job_listing(self.other["id"], job["id"], self.db_path))
        closed = auth_service.set_job_listing_status(
            self.company["id"], job["id"], "closed", self.db_path
        )
        self.assertEqual(closed["status"], "closed")
        with self.assertRaisesRegex(ValueError, "cannot be reopened"):
            auth_service.set_job_listing_status(
                self.company["id"], job["id"], "active", self.db_path
            )
        self.assertTrue(auth_service.delete_job_listing(self.company["id"], job["id"], self.db_path))
        self.assertFalse(auth_service.delete_job_listing(self.other["id"], job["id"], self.db_path))

    def test_job_validation_and_duplicate_payload(self):
        with self.assertRaisesRegex(ValueError, "title is required"):
            auth_service.create_job_listing(
                self.company["id"],
                {"title": "", "description": "Description"},
                self.db_path,
            )
        with self.assertRaisesRegex(ValueError, "(?i)minimum salary"):
            auth_service.create_job_listing(
                self.company["id"],
                {"title": "Analyst", "description": "Description", "minimum_salary": 800,
                 "maximum_salary": 700},
                self.db_path,
            )
        first = auth_service.create_job_listing(
            self.company["id"],
            {"title": "Analyst", "description": "Description", "status": "draft"},
            self.db_path,
        )
        second = auth_service.create_job_listing(
            self.company["id"],
            {"title": "Analyst", "description": "Description", "status": "draft"},
            self.db_path,
        )
        self.assertEqual(first["id"], second["id"])
        dashboard = auth_service.get_company_job_dashboard(self.company["id"], self.db_path)
        self.assertEqual(dashboard["total_jobs"], 1)
        self.assertEqual(dashboard["draft_jobs"], 1)


if __name__ == "__main__":
    unittest.main()
