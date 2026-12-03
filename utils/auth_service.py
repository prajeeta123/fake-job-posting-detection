"""Local SQLite authentication and account-scoped analysis storage.

Passwords use salted scrypt hashes. Streamlit receives only an opaque session
token; every rerun resolves that token against an active SQLite account.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
import secrets
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = Path(os.getenv("SCAMLENS_AUTH_DB", PROJECT_ROOT / "data" / "scamlens_auth.sqlite3")).expanduser().resolve()
ROLES = {"candidate", "company", "admin"}
REGISTERABLE_ROLES = {"candidate", "company"}
PASSWORD_MIN_LENGTH = 12
SESSION_HOURS = 12
SCHEMA_VERSION = 5
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
logger = logging.getLogger(__name__)
DEMO_ACCOUNTS = {
    "candidate": {
        "name": "ScamLens Demo Candidate",
        "email": "candidate.demo@scamlens.local",
        "password": "CandidateDemo@123",
    },
    "company": {
        "name": "ScamLens Demo Company",
        "email": "company.demo@scamlens.local",
        "password": "CompanyDemo@123",
        "company_name": "ScamLens Demo Company",
    },
}


def demo_mode_enabled():
    """Demo access is opt-in and remains off unless explicitly enabled."""
    return os.getenv("SCAMLENS_DEMO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}


def initialize_demo_accounts(db_path=DEFAULT_DB_PATH):
    """Create missing local demo accounts with normal password hashes.

    Call only after explicitly enabling demo mode. Existing email records are
    left untouched, including their role, status, and password.
    """
    initialize_database(db_path)
    created = []
    with _connect(db_path) as connection:
        for role, account in DEMO_ACCOUNTS.items():
            exists = connection.execute(
                "SELECT 1 FROM users WHERE email=? COLLATE NOCASE", (account["email"],)
            ).fetchone()
            if exists:
                continue
            try:
                _insert_user(
                    connection,
                    account["name"],
                    account["email"],
                    account["password"],
                    role,
                    company_name=account.get("company_name", ""),
                )
            except sqlite3.IntegrityError:
                # Another app process may have initialized the same account.
                if connection.execute(
                    "SELECT 1 FROM users WHERE email=? COLLATE NOCASE", (account["email"],)
                ).fetchone():
                    continue
                raise
            created.append(role)
    return tuple(created)


def _now():
    return datetime.now(timezone.utc)


def _timestamp(value=None):
    return (value or _now()).isoformat(timespec="seconds")


@contextmanager
def _connect(db_path=DEFAULT_DB_PATH):
    connection = None
    try:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        yield connection
        connection.commit()
    except (sqlite3.Error, OSError) as error:
        if connection is not None:
            connection.rollback()
        logger.exception("Local database operation failed")
        raise DatabaseError("The local SQLite database operation failed.") from error
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if connection is not None:
            connection.close()


class DatabaseError(RuntimeError):
    """A local database operation failed; the underlying cause is retained."""


class AuthorizationError(RuntimeError):
    """A user is not authorized to access a candidate-only operation."""


def _positive_id(value, field_name):
    if isinstance(value, bool):
        raise ValueError(f"A valid {field_name} is required.")
    if isinstance(value, int):
        identifier = value
    elif isinstance(value, str) and value.isdecimal():
        identifier = int(value)
    else:
        raise ValueError(f"A valid {field_name} is required.")
    if not 1 <= identifier <= 9223372036854775807:
        raise ValueError(f"A valid {field_name} is required.")
    return identifier


def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    salt = secrets.token_bytes(16)
    n, r, p = 1 << 15, 8, 1
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=64, maxmem=64 * 1024 * 1024)
    return f"scrypt${n}${r}${p}${salt.hex()}${derived.hex()}"


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt_hex, expected_hex = encoded_hash.split("$")
        if algorithm != "scrypt":
            return False
        if len(salt_hex) != 32 or len(expected_hex) != 128:
            return False
        n, r, p = int(n), int(r), int(p)
        if n < (1 << 14) or n > (1 << 16) or r != 8 or p != 1:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=n, r=r, p=p,
            dklen=64, maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual.hex(), expected_hex)
    except (ValueError, TypeError, AttributeError, MemoryError):
        return False


_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def initialize_database(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('candidate','company','admin')),
                status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','inactive')),
                company_name TEXT NOT NULL DEFAULT '',
                company_website TEXT NOT NULL DEFAULT '',
                company_industry TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT
            );
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_auth_sessions_user ON auth_sessions(user_id);
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                prediction TEXT NOT NULL CHECK(prediction IN ('Potentially fraudulent','Likely legitimate')),
                probability REAL NOT NULL CHECK(probability >= 0 AND probability <= 1),
                mode TEXT NOT NULL,
                threshold REAL NOT NULL CHECK(threshold >= 0 AND threshold <= 1),
                indicators_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                inputs_json TEXT NOT NULL DEFAULT '{}',
                model_identifier TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS ix_analyses_user_created ON analyses(user_id, created_at);
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                message TEXT NOT NULL,
                response TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_chat_messages_user_created ON chat_messages(user_id, created_at, id);
            CREATE TABLE IF NOT EXISTS login_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                selected_role TEXT NOT NULL,
                succeeded INTEGER NOT NULL CHECK(succeeded IN (0,1)),
                attempted_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_login_attempts_email_time
                ON login_attempts(email,attempted_at DESC);
            """
        )
        _ensure_column(connection, "users", "updated_at", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "users", "last_login_at", "TEXT")
        _ensure_column(connection, "users", "company_description", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "users", "company_location", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "users", "company_contact_email", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "users", "company_phone", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "users", "company_logo", "TEXT NOT NULL DEFAULT ''")
        _ensure_column(connection, "analyses", "inputs_json", "TEXT NOT NULL DEFAULT '{}'")
        _ensure_column(connection, "analyses", "model_identifier", "TEXT NOT NULL DEFAULT ''")
        connection.execute("UPDATE users SET updated_at=created_at WHERE updated_at='' OR updated_at IS NULL")
        latest_version = connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0
        if latest_version > SCHEMA_VERSION:
            raise DatabaseError(
                f"Database schema version {latest_version} is newer than supported version {SCHEMA_VERSION}."
            )
        if latest_version < 4:
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_analyses_id_user ON analyses(id,user_id)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS analysis_bookmarks ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,"
                "analysis_id INTEGER NOT NULL,"
                "created_at TEXT NOT NULL,"
                "UNIQUE(user_id,analysis_id),"
                "FOREIGN KEY(analysis_id,user_id) REFERENCES analyses(id,user_id) ON DELETE CASCADE"
                ")"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_analysis_bookmarks_user_created "
                "ON analysis_bookmarks(user_id,created_at DESC,id DESC)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS job_listings ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "company_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,"
                "title TEXT NOT NULL,"
                "description TEXT NOT NULL,"
                "category TEXT NOT NULL DEFAULT '',"
                "location TEXT NOT NULL DEFAULT '',"
                "employment_type TEXT NOT NULL DEFAULT '',"
                "work_mode TEXT NOT NULL DEFAULT '',"
                "minimum_salary REAL,"
                "maximum_salary REAL,"
                "currency TEXT NOT NULL DEFAULT 'USD',"
                "salary_period TEXT NOT NULL DEFAULT 'Annual',"
                "required_skills TEXT NOT NULL DEFAULT '',"
                "experience_level TEXT NOT NULL DEFAULT '',"
                "education_requirements TEXT NOT NULL DEFAULT '',"
                "application_deadline TEXT,"
                "application_url TEXT NOT NULL DEFAULT '',"
                "application_instructions TEXT NOT NULL DEFAULT '',"
                "status TEXT NOT NULL DEFAULT 'draft' "
                "CHECK(status IN ('draft','active','inactive','closed')),"
                "idempotency_key TEXT NOT NULL DEFAULT '',"
                "created_at TEXT NOT NULL,"
                "updated_at TEXT NOT NULL,"
                "closed_at TEXT"
                ")"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_job_listings_company_status "
                "ON job_listings(company_id,status,created_at DESC,id DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_job_listings_company_created "
                "ON job_listings(company_id,created_at DESC,id DESC)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_job_listings_idempotency "
                "ON job_listings(company_id,idempotency_key) "
                "WHERE idempotency_key<>''"
            )
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (4, _timestamp()),
            )
        if latest_version < 5:
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_users_role_status "
                "ON users(role,status,id)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_analyses_prediction_created "
                "ON analyses(prediction,created_at DESC,id DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_auth_sessions_expiry "
                "ON auth_sessions(expires_at,user_id)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_login_attempts_email_role_time "
                "ON login_attempts(email,selected_role,attempted_at DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_job_listings_status_created "
                "ON job_listings(status,created_at DESC,id DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS ix_job_listings_category "
                "ON job_listings(company_id,category,created_at DESC)"
            )
            connection.execute("ANALYZE")
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (5, _timestamp()),
            )
        connection.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (_timestamp(),))


def _ensure_column(connection, table, column, definition):
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _validate_account(name, email, password, role, company_name=""):
    name = (name or "").strip()
    email = (email or "").strip().lower()
    company_name = (company_name or "").strip()
    if not name or len(name) > 120:
        raise ValueError("Enter a name of 1–120 characters.")
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise ValueError("Enter a valid email address.")
    if role not in REGISTERABLE_ROLES:
        raise ValueError("Only Candidate and Company accounts can register here.")
    if role == "company" and not company_name:
        raise ValueError("Enter the company name for a Company account.")
    if len(company_name) > 180:
        raise ValueError("Company name must be 180 characters or fewer.")
    return name, email, company_name


def _insert_user(connection, name, email, password, role, company_name="", company_website="", company_industry=""):
    timestamp = _timestamp()
    connection.execute(
        "INSERT INTO users (name,email,password_hash,role,status,company_name,company_website,company_industry,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (name, email, hash_password(password), role, "active", company_name, company_website,
         company_industry, timestamp, timestamp),
    )


def register_user(name, email, password, role, company_name="", db_path=DEFAULT_DB_PATH):
    name, email, company_name = _validate_account(name, email, password, role, company_name)
    password_hash = hash_password(password)
    with _connect(db_path) as connection:
        try:
            connection.execute(
                "INSERT INTO users (name,email,password_hash,role,status,company_name,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (name, email, password_hash, role, "active", company_name, _timestamp(), _timestamp()),
            )
        except sqlite3.IntegrityError as error:
            if "users.email" in str(error).lower() or "unique" in str(error).lower():
                raise ValueError("An account with that email already exists.") from error
            raise
        row = connection.execute(
            "SELECT id,name,email,role,status,company_name,company_website,company_industry,created_at,updated_at,last_login_at "
            "FROM users WHERE email=?",
            (email,),
        ).fetchone()
        return dict(row)


def provision_admin_from_env(db_path=DEFAULT_DB_PATH):
    """Provision once, only when both environment variables are configured."""
    initialize_database(db_path)
    email = os.getenv("SCAMLENS_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("SCAMLENS_ADMIN_PASSWORD", "")
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        exists = connection.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone()
        if exists:
            os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
            return "admin exists"
        if not email and not password:
            return "not configured"
        if not email or not password:
            os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
            return "Set both SCAMLENS_ADMIN_EMAIL and SCAMLENS_ADMIN_PASSWORD to initialize an admin."
        if not EMAIL_RE.fullmatch(email) or len(email) > 254:
            os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
            return "SCAMLENS_ADMIN_EMAIL is invalid; admin provisioning was skipped."
        if len(password) < PASSWORD_MIN_LENGTH:
            os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
            return f"SCAMLENS_ADMIN_PASSWORD must be at least {PASSWORD_MIN_LENGTH} characters; admin provisioning was skipped."
        try:
            _insert_user(connection, "ScamLens administrator", email, password, "admin")
        except sqlite3.IntegrityError:
            os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
            return "Admin provisioning was skipped because that email already belongs to another role."
        os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
        return "Admin account initialized"


def authenticate_user(email, password, selected_role, db_path=DEFAULT_DB_PATH):
    email = (email or "").strip().lower()
    if selected_role not in ROLES or not isinstance(password, str) or len(password) > 256:
        return None
    if not demo_mode_enabled() and email in {account["email"] for account in DEMO_ACCOUNTS.values()}:
        return None
    with _connect(db_path) as connection:
        cutoff = _timestamp(_now() - timedelta(minutes=15))
        failed_attempts = connection.execute(
            "SELECT COUNT(*) FROM login_attempts "
            "WHERE email=? COLLATE NOCASE AND selected_role=? "
            "AND succeeded=0 AND attempted_at>?",
            (email, selected_role, cutoff),
        ).fetchone()[0]
        if failed_attempts >= 10:
            return None
        row = connection.execute("SELECT * FROM users WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        password_valid = verify_password(password, row["password_hash"] if row else _DUMMY_PASSWORD_HASH)
        valid = bool(row and row["status"] == "active" and row["role"] == selected_role and password_valid)
        if not valid:
            connection.execute(
                "INSERT INTO login_attempts(email,selected_role,succeeded,attempted_at) "
                "VALUES (?,?,0,?)",
                (email, selected_role, _timestamp()),
            )
            return None
        connection.execute(
            "DELETE FROM login_attempts WHERE email=? COLLATE NOCASE AND selected_role=?",
            (email, selected_role),
        )
        connection.execute(
            "INSERT INTO login_attempts(email,selected_role,succeeded,attempted_at) "
            "VALUES (?,?,1,?)",
            (email, selected_role, _timestamp()),
        )
        token = secrets.token_urlsafe(32)
        created = _now()
        expires = created + timedelta(hours=SESSION_HOURS)
        connection.execute(
            "INSERT INTO auth_sessions(token_hash,user_id,created_at,expires_at) VALUES (?,?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), row["id"], _timestamp(created), _timestamp(expires)),
        )
        connection.execute("UPDATE users SET last_login_at=? WHERE id=?", (_timestamp(created), row["id"]))
        return token


def get_authenticated_user(token, db_path=DEFAULT_DB_PATH):
    if not isinstance(token, str) or len(token) < 32:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT u.id,u.name,u.email,u.role,u.status,u.company_name,u.company_website,u.company_industry,"
            "u.created_at,u.updated_at,u.last_login_at "
            "FROM auth_sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=? AND s.expires_at>? AND u.status='active'",
            (token_hash, _timestamp()),
        ).fetchone()
        return dict(row) if row else None


def logout(token, db_path=DEFAULT_DB_PATH):
    if not isinstance(token, str):
        return
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _connect(db_path) as connection:
        connection.execute("DELETE FROM auth_sessions WHERE token_hash=?", (digest,))


def update_profile(user_id, name, company_name="", company_website="", company_industry="", db_path=DEFAULT_DB_PATH):
    name = (name or "").strip()
    company_name, company_website, company_industry = (
        (company_name or "").strip(), (company_website or "").strip(), (company_industry or "").strip()
    )
    if not name or len(name) > 120:
        raise ValueError("Name must be between 1 and 120 characters.")
    if max(map(len, (company_name, company_website, company_industry))) > 300:
        raise ValueError("Company profile fields must be 300 characters or fewer.")
    with _connect(db_path) as connection:
        account = connection.execute(
            "SELECT role,status FROM users WHERE id=?", (int(user_id),)
        ).fetchone()
        if not account or account["status"] != "active":
            raise AuthorizationError("An active account is required.")
        if account["role"] == "candidate":
            company_name = company_website = company_industry = ""
        elif account["role"] == "company" and company_website and not _valid_web_url(company_website):
            raise ValueError("Enter a valid company website URL.")
        connection.execute(
            "UPDATE users SET name=?,company_name=?,company_website=?,company_industry=?,updated_at=? WHERE id=?",
            (name, company_name, company_website, company_industry, _timestamp(), int(user_id)),
        )


def _require_active_company(connection, user_id):
    company_id = _positive_id(user_id, "company account")
    row = connection.execute(
        "SELECT role,status FROM users WHERE id=?", (company_id,)
    ).fetchone()
    if not row or row["role"] != "company" or row["status"] != "active":
        raise AuthorizationError("An active Company account is required.")
    return company_id


def _valid_web_url(value):
    value = (value or "").strip()
    if not value:
        return True
    try:
        parsed = urlparse(value)
    except (TypeError, ValueError):
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def get_company_profile(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        row = connection.execute(
            "SELECT id,name,email,company_name,company_website,company_industry,"
            "company_description,company_location,company_contact_email,company_phone,"
            "company_logo,created_at,updated_at "
            "FROM users WHERE id=?",
            (company_id,),
        ).fetchone()
    return dict(row) if row else None


def update_company_profile(
    user_id,
    company_name=None,
    description=None,
    website=None,
    industry=None,
    location=None,
    contact_email=None,
    phone=None,
    logo=None,
    db_path=DEFAULT_DB_PATH,
):
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        current = connection.execute(
            "SELECT company_name,company_website,company_industry,company_description,"
            "company_location,company_contact_email,company_phone,company_logo "
            "FROM users WHERE id=?",
            (company_id,),
        ).fetchone()
        values = {
            "company_name": current["company_name"],
            "company_website": current["company_website"],
            "company_industry": current["company_industry"],
            "company_description": current["company_description"],
            "company_location": current["company_location"],
            "company_contact_email": current["company_contact_email"],
            "company_phone": current["company_phone"],
            "company_logo": current["company_logo"],
        }
        supplied = {
            "company_name": company_name,
            "company_website": website,
            "company_industry": industry,
            "company_description": description,
            "company_location": location,
            "company_contact_email": contact_email,
            "company_phone": phone,
            "company_logo": logo,
        }
        for field, value in supplied.items():
            if value is not None:
                values[field] = str(value).strip()

        if not values["company_name"] or len(values["company_name"]) > 180:
            raise ValueError("Company name is required and must be 180 characters or fewer.")
        if len(values["company_description"]) > 5000:
            raise ValueError("Company description must be 5000 characters or fewer.")
        if len(values["company_location"]) > 180:
            raise ValueError("Company location must be 180 characters or fewer.")
        if not _valid_web_url(values["company_website"]):
            raise ValueError("Enter a valid company website URL.")
        contact_email = values["company_contact_email"]
        if contact_email and (len(contact_email) > 254 or not EMAIL_RE.fullmatch(contact_email)):
            raise ValueError("Enter a valid contact email address.")
        if len(values["company_phone"]) > 40:
            raise ValueError("Company phone must be 40 characters or fewer.")
        if values["company_logo"] and not _valid_web_url(values["company_logo"]):
            raise ValueError("Company logo must be an HTTP or HTTPS URL.")

        connection.execute(
            "UPDATE users SET company_name=?,company_website=?,company_industry=?,"
            "company_description=?,company_location=?,company_contact_email=?,"
            "company_phone=?,company_logo=?,updated_at=? WHERE id=?",
            (
                values["company_name"], values["company_website"], values["company_industry"],
                values["company_description"], values["company_location"],
                values["company_contact_email"], values["company_phone"], values["company_logo"],
                _timestamp(), company_id,
            ),
        )
    return get_company_profile(user_id, db_path)


def _job_payload(values):
    if not isinstance(values, dict):
        raise ValueError("Job details must be provided as a dictionary.")
    field_map = {
        "title": ("title", "job_title"),
        "description": ("description", "job_description"),
        "category": ("category", "job_category"),
        "location": ("location", "job_location"),
        "employment_type": ("employment_type",),
        "work_mode": ("work_mode", "work_arrangement"),
        "minimum_salary": ("minimum_salary",),
        "maximum_salary": ("maximum_salary",),
        "currency": ("currency", "salary_currency"),
        "salary_period": ("salary_period",),
        "required_skills": ("required_skills",),
        "experience_level": ("experience_level",),
        "education_requirements": ("education_requirements",),
        "application_deadline": ("application_deadline",),
        "application_url": ("application_url",),
        "application_instructions": ("application_instructions",),
        "status": ("status",),
        "idempotency_key": ("idempotency_key",),
    }
    payload = {}
    for target, sources in field_map.items():
        payload[target] = next((values[source] for source in sources if source in values), "")
    return payload


def _validate_job_payload(payload, status_allowed=True):
    title = str(payload.get("title") or "").strip()
    description = str(payload.get("description") or "").strip()
    if not title or len(title) > 300:
        raise ValueError("Job title is required and must be 300 characters or fewer.")
    if not description or len(description) > 50000:
        raise ValueError("Job description is required and must be 50000 characters or fewer.")

    for field, maximum in (
        ("category", 120), ("location", 180), ("employment_type", 80),
        ("work_mode", 80), ("required_skills", 5000), ("experience_level", 120),
        ("education_requirements", 1000), ("application_instructions", 5000),
    ):
        if len(str(payload.get(field) or "")) > maximum:
            raise ValueError(f"{field.replace('_', ' ').title()} must be {maximum} characters or fewer.")

    minimum = payload.get("minimum_salary")
    maximum = payload.get("maximum_salary")
    try:
        minimum = None if minimum in (None, "", 0) else float(minimum)
        maximum = None if maximum in (None, "", 0) else float(maximum)
    except (TypeError, ValueError):
        raise ValueError("Salary values must be numbers.")
    if minimum is not None and minimum < 0:
        raise ValueError("Minimum salary must not be negative.")
    if maximum is not None and maximum < 0:
        raise ValueError("Maximum salary must not be negative.")
    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError("Minimum salary must not exceed maximum salary.")

    deadline = str(payload.get("application_deadline") or "").strip()
    if deadline:
        try:
            date.fromisoformat(deadline)
        except ValueError:
            raise ValueError("Application deadline must be a valid date.")

    application_url = str(payload.get("application_url") or "").strip()
    if application_url and not _valid_web_url(application_url):
        raise ValueError("Application URL must be a valid HTTP or HTTPS URL.")

    status = str(payload.get("status") or "draft").strip().lower()
    if status_allowed and status not in {"draft", "active", "inactive", "closed"}:
        raise ValueError("Invalid job status.")
    payload["status"] = status
    payload["minimum_salary"] = minimum
    payload["maximum_salary"] = maximum
    payload["application_deadline"] = deadline or None
    payload["application_url"] = application_url
    for key in ("title", "description", "category", "location", "employment_type", "work_mode",
                "currency", "salary_period", "required_skills", "experience_level",
                "education_requirements", "application_instructions", "idempotency_key"):
        payload[key] = str(payload.get(key) or "").strip()
    return payload


def create_job_listing(user_id, job=None, db_path=DEFAULT_DB_PATH, **fields):
    values = dict(job or {})
    values.update(fields)
    payload = _validate_job_payload(_job_payload(values))
    if payload["status"] not in {"draft", "active"}:
        raise ValueError("New jobs can only be created as draft or active.")
    idempotency_key = payload["idempotency_key"]
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        if idempotency_key:
            existing = connection.execute(
                "SELECT id FROM job_listings WHERE company_id=? AND idempotency_key=?",
                (company_id, idempotency_key),
            ).fetchone()
            if existing:
                return dict(connection.execute(
                    "SELECT * FROM job_listings WHERE id=?", (existing["id"],)
                ).fetchone())
        else:
            existing = connection.execute(
                "SELECT id FROM job_listings WHERE company_id=? "
                "AND title=? AND description=? AND category=? AND location=? "
                "AND application_deadline IS ? AND application_url=? "
                "ORDER BY id DESC LIMIT 1",
                (
                    company_id, payload["title"], payload["description"], payload["category"],
                    payload["location"], payload["application_deadline"], payload["application_url"],
                ),
            ).fetchone()
            if existing:
                return dict(connection.execute(
                    "SELECT * FROM job_listings WHERE id=?", (existing["id"],)
                ).fetchone())
        timestamp = _timestamp()
        cursor = connection.execute(
            "INSERT INTO job_listings("
            "company_id,title,description,category,location,employment_type,work_mode,"
            "minimum_salary,maximum_salary,currency,salary_period,required_skills,"
            "experience_level,education_requirements,application_deadline,application_url,"
            "application_instructions,status,idempotency_key,created_at,updated_at"
            ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                company_id, payload["title"], payload["description"], payload["category"],
                payload["location"], payload["employment_type"], payload["work_mode"],
                payload["minimum_salary"], payload["maximum_salary"], payload["currency"] or "USD",
                payload["salary_period"] or "Annual", payload["required_skills"],
                payload["experience_level"], payload["education_requirements"],
                payload["application_deadline"], payload["application_url"],
                payload["application_instructions"], payload["status"], idempotency_key,
                timestamp, timestamp,
            ),
        )
        job_id = cursor.lastrowid
        row = connection.execute("SELECT * FROM job_listings WHERE id=?", (job_id,)).fetchone()
    return dict(row)


def get_job_listing(user_id, job_id, db_path=DEFAULT_DB_PATH):
    requested_id = _positive_id(job_id, "job listing")
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        row = connection.execute(
            "SELECT * FROM job_listings WHERE id=? AND company_id=?",
            (requested_id, company_id),
        ).fetchone()
    return dict(row) if row else None


def list_company_jobs(
    user_id,
    db_path=DEFAULT_DB_PATH,
    *,
    search="",
    status=None,
    category=None,
    employment_type=None,
    sort="newest",
    limit=100,
    offset=0,
):
    if status not in (None, "draft", "active", "inactive", "closed"):
        raise ValueError("Invalid job status filter.")
    if sort not in {"newest", "oldest"}:
        raise ValueError("Sort order must be 'newest' or 'oldest'.")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("Limit must be from 1 to 100.")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("Offset must be a non-negative integer.")
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        clauses = ["company_id=?"]
        parameters = [company_id]
        if isinstance(search, str) and search.strip():
            term = search.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
            clauses.append("title LIKE ? ESCAPE '!' COLLATE NOCASE")
            parameters.append(f"%{term}%")
        if status:
            clauses.append("status=?")
            parameters.append(status)
        if category:
            clauses.append("category=?")
            parameters.append(category)
        if employment_type:
            clauses.append("employment_type=?")
            parameters.append(employment_type)
        where_sql = " AND ".join(clauses)
        total = connection.execute(
            f"SELECT COUNT(*) FROM job_listings WHERE {where_sql}", parameters
        ).fetchone()[0]
        order_sql = "created_at DESC,id DESC" if sort == "newest" else "created_at ASC,id ASC"
        rows = connection.execute(
            f"SELECT * FROM job_listings WHERE {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?",
            [*parameters, limit, offset],
        ).fetchall()
    return {"total": total, "jobs": [dict(row) for row in rows]}


def update_job_listing(user_id, job_id, changes=None, db_path=DEFAULT_DB_PATH, **fields):
    requested_id = _positive_id(job_id, "job listing")
    values = dict(changes or {})
    values.update(fields)
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        current = connection.execute(
            "SELECT * FROM job_listings WHERE id=? AND company_id=?",
            (requested_id, company_id),
        ).fetchone()
        if not current:
            return None
        merged = dict(current)
        merged.update(values)
        payload = _validate_job_payload(_job_payload(merged))
        if current["status"] == "closed" and payload["status"] != "closed":
            raise ValueError("Closed jobs cannot be reopened.")
        if payload["status"] == "closed":
            closed_at = current["closed_at"] or _timestamp()
        else:
            closed_at = current["closed_at"]
        connection.execute(
            "UPDATE job_listings SET title=?,description=?,category=?,location=?,"
            "employment_type=?,work_mode=?,minimum_salary=?,maximum_salary=?,currency=?,"
            "salary_period=?,required_skills=?,experience_level=?,education_requirements=?,"
            "application_deadline=?,application_url=?,application_instructions=?,status=?,"
            "updated_at=?,closed_at=? WHERE id=? AND company_id=?",
            (
                payload["title"], payload["description"], payload["category"], payload["location"],
                payload["employment_type"], payload["work_mode"], payload["minimum_salary"],
                payload["maximum_salary"], payload["currency"] or "USD",
                payload["salary_period"] or "Annual", payload["required_skills"],
                payload["experience_level"], payload["education_requirements"],
                payload["application_deadline"], payload["application_url"],
                payload["application_instructions"], payload["status"], _timestamp(),
                closed_at, requested_id, company_id,
            ),
        )
        row = connection.execute("SELECT * FROM job_listings WHERE id=?", (requested_id,)).fetchone()
    return dict(row)


def set_job_listing_status(user_id, job_id, status, db_path=DEFAULT_DB_PATH):
    status = str(status or "").strip().lower()
    if status not in {"draft", "active", "inactive", "closed"}:
        raise ValueError("Invalid job status.")
    return update_job_listing(user_id, job_id, {"status": status}, db_path=db_path)


def delete_job_listing(user_id, job_id, db_path=DEFAULT_DB_PATH):
    requested_id = _positive_id(job_id, "job listing")
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        cursor = connection.execute(
            "DELETE FROM job_listings WHERE id=? AND company_id=?",
            (requested_id, company_id),
        )
    return cursor.rowcount == 1


def get_company_job_dashboard(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        company_id = _require_active_company(connection, user_id)
        jobs = connection.execute(
            "SELECT * FROM job_listings WHERE company_id=? ORDER BY created_at DESC,id DESC",
            (company_id,),
        ).fetchall()
    records = [dict(row) for row in jobs]
    counts = Counter(record["status"] for record in records)
    categories = Counter(record["category"] for record in records if record["category"])
    return {
        "total_jobs": len(records),
        "active_jobs": counts["active"],
        "inactive_jobs": counts["inactive"],
        "closed_jobs": counts["closed"],
        "draft_jobs": counts["draft"],
        "category_distribution": dict(sorted(categories.items(), key=lambda item: (-item[1], item[0]))),
        "recent_jobs": records[:10],
    }


create_company_job = create_job_listing
get_company_jobs = list_company_jobs
get_company_job = get_job_listing
update_company_job = update_job_listing
delete_company_job = delete_job_listing
set_company_job_status = set_job_listing_status
get_company_dashboard = get_company_job_dashboard


def record_analysis(user_id, record, indicators=(), db_path=DEFAULT_DB_PATH, inputs=None, model_identifier=""):
    if inputs is not None and not isinstance(inputs, dict):
        raise ValueError("Analysis inputs must be a mapping.")
    if not isinstance(record, dict):
        raise ValueError("Analysis record must be a mapping.")
    for field in ("title", "company", "prediction", "probability", "mode", "threshold", "timestamp"):
        if field not in record:
            raise ValueError(f"Analysis record requires {field}.")
    if record["prediction"] not in {"Potentially fraudulent", "Likely legitimate"}:
        raise ValueError("Analysis prediction is invalid.")
    try:
        probability = float(record["probability"])
        threshold = float(record["threshold"])
    except (TypeError, ValueError):
        raise ValueError("Analysis probability and threshold must be numbers.")
    if not 0 <= probability <= 1 or not 0 <= threshold <= 1:
        raise ValueError("Analysis probability and threshold must be between 0 and 1.")
    if not isinstance(record["timestamp"], str) or not record["timestamp"].strip():
        raise ValueError("Analysis timestamp is required.")
    inputs_json = json.dumps(inputs or {}, ensure_ascii=False)
    if len(inputs_json.encode("utf-8")) > 64 * 1024:
        raise ValueError("Submitted analysis details exceed the supported storage size.")
    with _connect(db_path) as connection:
        owner_id = _require_active_analysis_owner(connection, user_id)
        cursor = connection.execute(
            "INSERT INTO analyses(user_id,title,company,prediction,probability,mode,threshold,indicators_json,"
            "created_at,inputs_json,model_identifier) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (owner_id, str(record["title"])[:300], str(record["company"])[:300], record["prediction"],
             probability, record["mode"], threshold,
             json.dumps(list(indicators), ensure_ascii=False), record["timestamp"],
             inputs_json, str(model_identifier)[:200]),
        )
        return cursor.lastrowid


def get_user_analyses(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        owner_id = _positive_id(user_id, "account")
        account = connection.execute(
            "SELECT role FROM users WHERE id=?", (owner_id,)
        ).fetchone()
        if not account or account["role"] not in {"candidate", "company"}:
            return []
        rows = connection.execute(
            "SELECT id,user_id,title,company,prediction,probability,mode,threshold,indicators_json,created_at AS timestamp "
            "FROM analyses WHERE user_id=? ORDER BY created_at DESC,id DESC",
            (owner_id,),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["indicators"] = json.loads(item.pop("indicators_json") or "[]")
        results.append(item)
    return results


def get_analysis_details(user_id, analysis_id, db_path=DEFAULT_DB_PATH):
    requested_id = _positive_id(analysis_id, "analysis ID")
    with _connect(db_path) as connection:
        owner_id = _positive_id(user_id, "account")
        account = connection.execute(
            "SELECT role FROM users WHERE id=?", (owner_id,)
        ).fetchone()
        if not account or account["role"] not in {"candidate", "company"}:
            return None
        row = connection.execute(
            "SELECT id,user_id,title,company,prediction,probability,mode,threshold,indicators_json,"
            "created_at AS timestamp,inputs_json,model_identifier FROM analyses WHERE user_id=? AND id=?",
            (owner_id, requested_id),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["indicators"] = json.loads(result.pop("indicators_json") or "[]")
    result["inputs"] = json.loads(result.pop("inputs_json") or "{}")
    return result


def _require_active_candidate(connection, user_id):
    candidate_id = _positive_id(user_id, "candidate account")
    row = connection.execute(
        "SELECT role,status FROM users WHERE id=?", (candidate_id,)
    ).fetchone()
    if not row or row["role"] != "candidate" or row["status"] != "active":
        raise AuthorizationError("An active Candidate account is required.")
    return candidate_id


def _require_active_analysis_owner(connection, user_id):
    owner_id = _positive_id(user_id, "account")
    row = connection.execute(
        "SELECT role,status FROM users WHERE id=?", (owner_id,)
    ).fetchone()
    if not row or row["status"] != "active" or row["role"] not in {"candidate", "company"}:
        raise AuthorizationError("An active Candidate or Company account is required.")
    return owner_id


def _decode_analysis_json(value, field_name, expected_type):
    try:
        parsed = json.loads(value or ("{}" if expected_type is dict else "[]"))
    except (json.JSONDecodeError, TypeError) as error:
        logger.exception("Stored analysis %s is invalid", field_name)
        raise DatabaseError("A stored analysis record contains invalid data.") from error
    if not isinstance(parsed, expected_type):
        logger.error("Stored analysis %s has an unexpected type", field_name)
        raise DatabaseError("A stored analysis record contains invalid data.")
    return parsed


def _candidate_report_from_row(row):
    report = dict(row)
    report["indicators"] = _decode_analysis_json(
        report.pop("indicators_json", "[]"), "indicators", list
    )
    report["inputs"] = _decode_analysis_json(
        report.pop("inputs_json", "{}"), "inputs", dict
    )
    return report


def _candidate_analysis_history_filters(search, prediction, start_date, end_date, sort, saved_only):
    if not isinstance(search, str) or len(search) > 300:
        raise ValueError("Search text must be 300 characters or fewer.")
    if prediction not in (None, "Potentially fraudulent", "Likely legitimate"):
        raise ValueError("Prediction filter is invalid.")
    if sort not in {"newest", "oldest"}:
        raise ValueError("Sort order must be 'newest' or 'oldest'.")
    start_day = _admin_date(start_date, "Start date")
    end_day = _admin_date(end_date, "End date")
    if start_day and end_day and start_day > end_day:
        raise ValueError("Start date must not be after end date.")

    clauses = ["a.user_id=?"]
    parameters = []
    if prediction:
        clauses.append("a.prediction=?")
        parameters.append(prediction)
    if start_day:
        clauses.append("date(a.created_at,'localtime')>=?")
        parameters.append(start_day)
    if end_day:
        clauses.append("date(a.created_at,'localtime')<=?")
        parameters.append(end_day)
    if search.strip():
        term = search.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
        pattern = f"%{term}%"
        clauses.append(
            "(a.title LIKE ? ESCAPE '!' COLLATE NOCASE "
            "OR a.company LIKE ? ESCAPE '!' COLLATE NOCASE)"
        )
        parameters.extend((pattern, pattern))
    if saved_only:
        clauses.append(
            "EXISTS (SELECT 1 FROM analysis_bookmarks b "
            "WHERE b.user_id=a.user_id AND b.analysis_id=a.id)"
        )
    order_sql = "a.created_at DESC,a.id DESC" if sort == "newest" else "a.created_at ASC,a.id ASC"
    return " AND ".join(clauses), parameters, order_sql


def list_candidate_analysis_history(
    user_id,
    db_path=DEFAULT_DB_PATH,
    *,
    search="",
    prediction=None,
    start_date=None,
    end_date=None,
    sort="newest",
    limit=25,
    offset=0,
    saved_only=False,
):
    if (
        not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100
        or not isinstance(offset, int) or isinstance(offset, bool)
        or not 0 <= offset <= 9223372036854775807
    ):
        raise ValueError("Pagination must use a limit from 1 to 100 and a non-negative offset.")
    where_sql, parameters, order_sql = _candidate_analysis_history_filters(
        search, prediction, start_date, end_date, sort, saved_only
    )

    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        query_parameters = [candidate_id, *parameters]
        total = connection.execute(
            "SELECT COUNT(*) FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE u.role='candidate' AND u.status='active' AND {where_sql}",
            query_parameters,
        ).fetchone()[0]
        rows = connection.execute(
            "SELECT a.id,a.title,a.company,a.prediction,a.probability,a.mode,a.threshold,"
            "a.indicators_json,a.created_at AS timestamp,a.inputs_json,a.model_identifier,"
            "EXISTS (SELECT 1 FROM analysis_bookmarks b "
            "WHERE b.user_id=a.user_id AND b.analysis_id=a.id) AS is_saved "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE u.role='candidate' AND u.status='active' AND {where_sql} "
            f"ORDER BY {order_sql} LIMIT ? OFFSET ?",
            [*query_parameters, limit, offset],
        ).fetchall()
    records = []
    for row in rows:
        record = _candidate_report_from_row(row)
        record["is_saved"] = bool(record["is_saved"])
        description = record["inputs"].get("job_description", "")
        preview = description.strip() if isinstance(description, str) else ""
        record["description_preview"] = (
            preview if len(preview) <= 180 else preview[:177].rstrip() + "..."
        )
        records.append(record)
    return {"records": records, "total": total}


def export_candidate_analysis_history_csv(
    user_id,
    db_path=DEFAULT_DB_PATH,
    *,
    search="",
    prediction=None,
    start_date=None,
    end_date=None,
    sort="newest",
    saved_only=False,
):
    where_sql, parameters, order_sql = _candidate_analysis_history_filters(
        search, prediction, start_date, end_date, sort, saved_only
    )
    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        cursor = connection.execute(
            "SELECT a.created_at AS timestamp,a.title,a.company,a.prediction,a.probability,a.mode "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE u.role='candidate' AND u.status='active' AND {where_sql} "
            f"ORDER BY {order_sql}",
            [candidate_id, *parameters],
        )
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("timestamp", "title", "company", "prediction", "probability", "mode"))
        while True:
            rows = cursor.fetchmany(500)
            if not rows:
                break
            writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def get_candidate_analysis_report(user_id, analysis_id, db_path=DEFAULT_DB_PATH):
    requested_analysis_id = _positive_id(analysis_id, "analysis ID")
    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        row = connection.execute(
            "SELECT a.id,a.title,a.company,a.prediction,a.probability,a.mode,a.threshold,"
            "a.indicators_json,a.created_at AS timestamp,a.inputs_json,a.model_identifier,"
            "EXISTS (SELECT 1 FROM analysis_bookmarks b "
            "WHERE b.user_id=a.user_id AND b.analysis_id=a.id) AS is_saved "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            "WHERE a.user_id=? AND a.id=? AND u.role='candidate' AND u.status='active'",
            (candidate_id, requested_analysis_id),
        ).fetchone()
    if row is None:
        return None
    report = _candidate_report_from_row(row)
    report["is_saved"] = bool(report["is_saved"])
    return report


def add_candidate_analysis_bookmark(user_id, analysis_id, db_path=DEFAULT_DB_PATH):
    requested_analysis_id = _positive_id(analysis_id, "analysis ID")
    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        if not connection.execute(
            "SELECT 1 FROM analyses WHERE id=? AND user_id=?",
            (requested_analysis_id, candidate_id),
        ).fetchone():
            return False
        cursor = connection.execute(
            "INSERT OR IGNORE INTO analysis_bookmarks(user_id,analysis_id,created_at) VALUES (?,?,?)",
            (candidate_id, requested_analysis_id, _timestamp()),
        )
        return cursor.rowcount == 1


def remove_candidate_analysis_bookmark(user_id, analysis_id, db_path=DEFAULT_DB_PATH):
    requested_analysis_id = _positive_id(analysis_id, "analysis ID")
    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        cursor = connection.execute(
            "DELETE FROM analysis_bookmarks WHERE user_id=? AND analysis_id=? "
            "AND EXISTS (SELECT 1 FROM analyses a WHERE a.id=? AND a.user_id=?)",
            (candidate_id, requested_analysis_id, requested_analysis_id, candidate_id),
        )
        return cursor.rowcount == 1


def clear_candidate_analysis_history(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        candidate_id = _require_active_candidate(connection, user_id)
        cursor = connection.execute("DELETE FROM analyses WHERE user_id=?", (candidate_id,))
        return cursor.rowcount


def clear_user_analyses(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        owner_id = _require_active_analysis_owner(connection, user_id)
        connection.execute("DELETE FROM analyses WHERE user_id=?", (owner_id,))


def get_admin_stats(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        role_rows = connection.execute(
            "SELECT role,COUNT(*) AS count FROM users WHERE status='active' GROUP BY role"
        ).fetchall()
        totals = connection.execute(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN prediction='Potentially fraudulent' THEN 1 ELSE 0 END) AS fraudulent, "
            "SUM(CASE WHEN prediction='Likely legitimate' THEN 1 ELSE 0 END) AS legitimate FROM analyses"
        ).fetchone()
        inactive = connection.execute("SELECT COUNT(*) FROM users WHERE status='inactive'").fetchone()[0]
    return {
        "users_by_role": {row["role"]: row["count"] for row in role_rows},
        "inactive_users": inactive,
        "analyses": totals["total"] or 0,
        "fraudulent": totals["fraudulent"] or 0,
        "legitimate": totals["legitimate"] or 0,
    }


def get_admin_analytics(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        modes = connection.execute(
            "SELECT mode,COUNT(*) AS count FROM analyses GROUP BY mode ORDER BY count DESC"
        ).fetchall()
        predictions = connection.execute(
            "SELECT prediction,COUNT(*) AS count FROM analyses GROUP BY prediction"
        ).fetchall()
        activity = connection.execute(
            "SELECT substr(created_at,1,10) AS day,COUNT(*) AS count FROM analyses "
            "GROUP BY substr(created_at,1,10) ORDER BY day"
        ).fetchall()
        indicator_rows = connection.execute(
            "SELECT indicators_json FROM analyses WHERE indicators_json <> '[]'"
        ).fetchall()
    indicators = {}
    for row in indicator_rows:
        for label in json.loads(row["indicators_json"] or "[]"):
            indicators[label] = indicators.get(label, 0) + 1
    return {
        "modes": {row["mode"]: row["count"] for row in modes},
        "predictions": {row["prediction"]: row["count"] for row in predictions},
        "activity": {row["day"]: row["count"] for row in activity},
        "indicators": indicators,
    }


def _admin_date(value, field_name):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError as error:
            raise ValueError(f"{field_name} must be a valid ISO date.") from error
    raise ValueError(f"{field_name} must be a date or ISO date string.")


def _admin_date_bounds(connection):
    row = connection.execute(
        "SELECT MIN(activity_day) AS first_day,MAX(activity_day) AS last_day FROM ("
        "SELECT date(created_at,'localtime') AS activity_day FROM users "
        "UNION ALL SELECT date(created_at,'localtime') AS activity_day FROM analyses)"
    ).fetchone()
    return {
        "first_date": date.fromisoformat(row["first_day"]) if row["first_day"] else None,
        "last_date": date.fromisoformat(row["last_day"]) if row["last_day"] else None,
    }


def get_admin_date_bounds(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        return _admin_date_bounds(connection)


def _admin_search_pattern(search):
    search = (search or "").strip()
    if not search:
        return None
    escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def _admin_date_filter(alias, start_date, end_date):
    clauses = []
    parameters = []
    if start_date:
        clauses.append(f"date({alias}.created_at,'localtime')>=?")
        parameters.append(start_date)
    if end_date:
        clauses.append(f"date({alias}.created_at,'localtime')<=?")
        parameters.append(end_date)
    return clauses, parameters


def _admin_user_filters(start_date, end_date, role=None, search=None, status=None):
    clauses, parameters = _admin_date_filter("u", start_date, end_date)
    if role:
        if role not in {"candidate", "company", "admin"}:
            raise ValueError("User role filter is not supported.")
        clauses.append("u.role=?")
        parameters.append(role)
    if status:
        if status not in {"active", "inactive"}:
            raise ValueError("User status filter is not supported.")
        clauses.append("u.status=?")
        parameters.append(status)
    pattern = _admin_search_pattern(search)
    if pattern:
        clauses.append("(u.name LIKE ? ESCAPE '!' COLLATE NOCASE OR u.email LIKE ? ESCAPE '!' COLLATE NOCASE)")
        parameters.extend((pattern, pattern))
    return clauses, parameters


def _admin_analysis_filters(start_date, end_date, role=None, prediction=None, search=None):
    clauses, parameters = _admin_date_filter("a", start_date, end_date)
    if prediction:
        if prediction not in {"Potentially fraudulent", "Likely legitimate"}:
            raise ValueError("Prediction filter is not supported.")
        clauses.append("a.prediction=?")
        parameters.append(prediction)
    if role:
        if role not in {"candidate", "company", "admin"}:
            raise ValueError("User role filter is not supported.")
        clauses.append("u.role=?")
        parameters.append(role)
    pattern = _admin_search_pattern(search)
    if pattern:
        clauses.append("(u.name LIKE ? ESCAPE '!' COLLATE NOCASE OR u.email LIKE ? ESCAPE '!' COLLATE NOCASE)")
        parameters.extend((pattern, pattern))
    return clauses, parameters


def get_admin_dashboard_data(
    db_path=DEFAULT_DB_PATH,
    start_date=None,
    end_date=None,
    prediction=None,
    role=None,
    search=None,
    interval="day",
):
    start_date = _admin_date(start_date, "Start date")
    end_date = _admin_date(end_date, "End date")
    if start_date and end_date and start_date > end_date:
        raise ValueError("Start date must be on or before end date.")
    if interval not in {"day", "week", "month"}:
        raise ValueError("Trend interval is not supported.")

    user_clauses, user_parameters = _admin_user_filters(start_date, end_date, role, search)
    analysis_clauses, analysis_parameters = _admin_analysis_filters(
        start_date, end_date, role, prediction, search
    )
    user_where = " AND ".join(user_clauses) if user_clauses else "1=1"
    analysis_where = " AND ".join(analysis_clauses) if analysis_clauses else "1=1"
    interval_expression = {
        "day": "strftime('%Y-%m-%d',a.created_at,'localtime')",
        "week": "strftime('%Y-W%W',a.created_at,'localtime')",
        "month": "strftime('%Y-%m',a.created_at,'localtime')",
    }[interval]
    industry_expression = (
        "CASE WHEN json_valid(a.inputs_json) "
        "THEN NULLIF(trim(CAST(json_extract(a.inputs_json,'$.industry') AS TEXT)),'') END"
    )

    with _connect(db_path) as connection:
        user_summary = connection.execute(
            "SELECT COUNT(*) AS total_users,"
            "SUM(CASE WHEN u.role='candidate' THEN 1 ELSE 0 END) AS candidates,"
            "SUM(CASE WHEN u.role='company' THEN 1 ELSE 0 END) AS companies "
            f"FROM users u WHERE {user_where}",
            user_parameters,
        ).fetchone()
        role_rows = connection.execute(
            f"SELECT u.role,COUNT(*) AS count FROM users u WHERE {user_where} GROUP BY u.role",
            user_parameters,
        ).fetchall()
        analysis_summary = connection.execute(
            "SELECT COUNT(*) AS total_analyses,"
            "SUM(CASE WHEN a.prediction='Potentially fraudulent' THEN 1 ELSE 0 END) AS suspicious,"
            "SUM(CASE WHEN a.prediction='Likely legitimate' THEN 1 ELSE 0 END) AS legitimate,"
            "SUM(CASE WHEN date(a.created_at,'localtime')=? THEN 1 ELSE 0 END) AS today "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where}",
            [date.today().isoformat(), *analysis_parameters],
        ).fetchone()
        prediction_rows = connection.execute(
            "SELECT a.prediction,COUNT(*) AS count FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} GROUP BY a.prediction",
            analysis_parameters,
        ).fetchall()
        trend_rows = connection.execute(
            f"SELECT {interval_expression} AS period,COUNT(*) AS analyses "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} GROUP BY period ORDER BY period",
            analysis_parameters,
        ).fetchall()
        growth_rows = connection.execute(
            f"SELECT {interval_expression.replace('a.created_at', 'u.created_at')} AS period,"
            "u.role,COUNT(*) AS registrations FROM users u "
            f"WHERE {user_where} GROUP BY period,u.role ORDER BY period,u.role",
            user_parameters,
        ).fetchall()
        category_rows = connection.execute(
            "SELECT "
            f"{industry_expression} AS industry,COUNT(*) AS detections "
            "FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} AND a.prediction='Potentially fraudulent' "
            f"AND {industry_expression} IS NOT NULL "
            "GROUP BY industry ORDER BY detections DESC,industry COLLATE NOCASE LIMIT 10",
            analysis_parameters,
        ).fetchall()
        confidence_rows = connection.execute(
            "SELECT MIN(9,CAST((CASE WHEN a.prediction='Potentially fraudulent' "
            "THEN a.probability ELSE 1.0-a.probability END)*10 AS INTEGER)) AS band,"
            "COUNT(*) AS count FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} GROUP BY band ORDER BY band",
            analysis_parameters,
        ).fetchall()
        recent_analyses = connection.execute(
            "SELECT a.created_at AS timestamp,a.title,a.company,a.prediction,a.probability,"
            "u.name AS user,u.role FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} ORDER BY julianday(a.created_at) DESC,a.id DESC LIMIT 10",
            analysis_parameters,
        ).fetchall()
        recent_suspicious = connection.execute(
            "SELECT a.created_at AS timestamp,a.title,a.company,a.prediction,a.probability,"
            "u.name AS user,u.role FROM analyses a JOIN users u ON u.id=a.user_id "
            f"WHERE {analysis_where} AND a.prediction='Potentially fraudulent' "
            "ORDER BY julianday(a.created_at) DESC,a.id DESC LIMIT 10",
            analysis_parameters,
        ).fetchall()
        recent_users = connection.execute(
            "SELECT u.name,u.role,u.status,u.created_at AS registered_at "
            f"FROM users u WHERE {user_where} ORDER BY julianday(u.created_at) DESC,u.id DESC LIMIT 10",
            user_parameters,
        ).fetchall()

    summary = {
        "total_users": user_summary["total_users"] or 0,
        "candidates": user_summary["candidates"] or 0,
        "companies": user_summary["companies"] or 0,
        "total_analyses": analysis_summary["total_analyses"] or 0,
        "suspicious": analysis_summary["suspicious"] or 0,
        "legitimate": analysis_summary["legitimate"] or 0,
        "today": analysis_summary["today"] or 0,
    }
    summary["suspicious_rate"] = (
        summary["suspicious"] / summary["total_analyses"] if summary["total_analyses"] else 0
    )
    confidence_distribution = [
        {"range": f"{row['band'] * 10}-{row['band'] * 10 + 10}%", "count": row["count"]}
        for row in confidence_rows
    ]
    return {
        "summary": summary,
        "role_distribution": {row["role"]: row["count"] for row in role_rows},
        "prediction_distribution": {
            row["prediction"]: row["count"] for row in prediction_rows
        },
        "analysis_trend": [dict(row) for row in trend_rows],
        "user_growth": [dict(row) for row in growth_rows],
        "fraud_categories": [dict(row) for row in category_rows],
        "confidence_distribution": confidence_distribution,
        "recent_analyses": [dict(row) for row in recent_analyses],
        "recent_suspicious": [dict(row) for row in recent_suspicious],
        "recent_users": [dict(row) for row in recent_users],
    }


def list_users(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id,name,email,role,status,company_name,created_at,last_login_at "
            "FROM users ORDER BY created_at DESC,id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def search_admin_users(search=None, role=None, status=None, limit=50, offset=0, db_path=DEFAULT_DB_PATH):
    try:
        limit = int(limit)
        offset = int(offset)
    except (TypeError, ValueError) as error:
        raise ValueError("User list pagination values must be integers.") from error
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("User list pagination is outside the supported range.")

    clauses, parameters = _admin_user_filters(None, None, role, search, status)
    where = " AND ".join(clauses) if clauses else "1=1"
    with _connect(db_path) as connection:
        total = connection.execute(
            f"SELECT COUNT(*) FROM users u WHERE {where}", parameters
        ).fetchone()[0]
        rows = connection.execute(
            "SELECT u.id,u.name,u.email,u.role,u.status,u.company_name,u.created_at,u.last_login_at "
            f"FROM users u WHERE {where} ORDER BY julianday(u.created_at) DESC,u.id DESC LIMIT ? OFFSET ?",
            [*parameters, limit, offset],
        ).fetchall()
    return {"total": total, "users": [dict(row) for row in rows]}


def record_chat_exchange(user_id, message, response, db_path=DEFAULT_DB_PATH):
    message = (message or "").strip()
    response = (response or "").strip()
    if not message or len(message) > 500:
        raise ValueError("Chat questions must contain 1–500 characters.")
    if not response or len(response) > 4000:
        raise ValueError("Chat responses must contain 1–4000 characters.")
    with _connect(db_path) as connection:
        account = connection.execute(
            "SELECT role,status FROM users WHERE id=?",
            (int(user_id),),
        ).fetchone()
        if not account or account["role"] != "candidate" or account["status"] != "active":
            raise ValueError("An active Candidate account is required for chat history.")
        connection.execute(
            "INSERT INTO chat_messages(user_id,message,response,created_at) VALUES (?,?,?,?)",
            (int(user_id), message, response, _timestamp()),
        )
        connection.execute(
            "DELETE FROM chat_messages WHERE user_id=? AND id NOT IN "
            "(SELECT id FROM chat_messages WHERE user_id=? ORDER BY created_at DESC,id DESC LIMIT 20)",
            (int(user_id), int(user_id)),
        )


def get_user_chat_history(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        candidate_id = _positive_id(user_id, "candidate account")
        account = connection.execute(
            "SELECT role FROM users WHERE id=?", (candidate_id,)
        ).fetchone()
        if not account or account["role"] != "candidate":
            return []
        rows = connection.execute(
            "SELECT c.id,c.message,c.response,c.created_at AS timestamp FROM chat_messages c "
            "JOIN users u ON u.id=c.user_id WHERE c.user_id=? AND u.role='candidate' AND u.status='active' "
            "ORDER BY c.created_at ASC,c.id ASC",
            (candidate_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def clear_user_chat_history(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        candidate_id = _positive_id(user_id, "candidate account")
        account = connection.execute(
            "SELECT role FROM users WHERE id=?", (candidate_id,)
        ).fetchone()
        if not account or account["role"] != "candidate":
            return
        connection.execute("DELETE FROM chat_messages WHERE user_id=?", (candidate_id,))


def create_database_backup(db_path=DEFAULT_DB_PATH, destination=None):
    source_path = Path(db_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Database file does not exist: {source_path}")
    source_health = validate_database(source_path)
    if not source_health["valid"]:
        raise DatabaseError("The source SQLite database failed integrity validation.")
    if destination is None:
        backup_dir = PROJECT_ROOT / "backups"
        timestamp = _now().strftime("%Y%m%dT%H%M%S%fZ")
        destination = backup_dir / f"scamlens_auth_{timestamp}.sqlite3"
    destination_path = Path(destination).expanduser().resolve()
    if destination_path == source_path:
        raise ValueError("Backup destination must differ from the database file.")
    if destination_path.exists():
        raise FileExistsError(f"Backup destination already exists: {destination_path}")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = destination_path.with_name(f".{destination_path.name}.{secrets.token_hex(6)}.tmp")
    try:
        with closing(sqlite3.connect(source_path, timeout=10)) as source, closing(
            sqlite3.connect(temporary_path, timeout=10)
        ) as target:
            source.backup(target)
        temporary_path.replace(destination_path)
    except sqlite3.Error as error:
        logger.exception("SQLite backup failed")
        raise DatabaseError("The SQLite database backup failed.") from error
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    backup_health = validate_database(destination_path)
    if not backup_health["valid"]:
        destination_path.unlink(missing_ok=True)
        raise DatabaseError("The created SQLite backup failed integrity validation.")
    return destination_path


def validate_database(db_path=DEFAULT_DB_PATH):
    database_path = Path(db_path).expanduser().resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"Database file does not exist: {database_path}")
    required_tables = {
        "schema_migrations",
        "users",
        "auth_sessions",
        "analyses",
        "chat_messages",
        "login_attempts",
        "analysis_bookmarks",
        "job_listings",
    }
    try:
        with closing(sqlite3.connect(database_path, timeout=10)) as connection:
            connection.execute("PRAGMA foreign_keys=ON")
            integrity_rows = [row[0] for row in connection.execute("PRAGMA integrity_check").fetchall()]
            foreign_key_rows = connection.execute("PRAGMA foreign_key_check").fetchall()
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            missing_tables = sorted(required_tables - tables)
            version_row = connection.execute(
                "SELECT MAX(version) FROM schema_migrations"
            ).fetchone()
            version = int(version_row[0]) if version_row and version_row[0] is not None else 0
    except sqlite3.Error as error:
        logger.exception("SQLite validation failed")
        raise DatabaseError("The SQLite database could not be validated.") from error
    integrity_valid = integrity_rows == ["ok"]
    valid = integrity_valid and not foreign_key_rows and not missing_tables and version <= SCHEMA_VERSION
    return {
        "path": str(database_path),
        "valid": valid,
        "integrity": integrity_rows,
        "foreign_key_violations": len(foreign_key_rows),
        "missing_tables": missing_tables,
        "schema_version": version,
        "supported_schema_version": SCHEMA_VERSION,
    }


get_database_health = validate_database


def restore_database_backup(backup_path, destination=None):
    backup_file = Path(backup_path).expanduser().resolve()
    backup_health = validate_database(backup_file)
    if not backup_health["valid"]:
        raise DatabaseError("The backup SQLite database failed integrity validation.")
    destination_path = (
        Path(destination).expanduser().resolve()
        if destination is not None
        else Path(DEFAULT_DB_PATH).expanduser().resolve()
    )
    if destination_path == backup_file:
        raise ValueError("Restore destination must differ from the backup file.")
    destination_path.parent.mkdir(parents=True, exist_ok=True)

    safety_backup = None
    if destination_path.is_file():
        safety_name = (
            f".{destination_path.stem}.pre_restore."
            f"{_now().strftime('%Y%m%dT%H%M%S%fZ')}.sqlite3"
        )
        safety_backup = create_database_backup(
            destination_path,
            destination_path.parent / safety_name,
        )

    temporary_path = destination_path.with_name(
        f".{destination_path.name}.{secrets.token_hex(6)}.tmp"
    )
    try:
        with closing(sqlite3.connect(backup_file, timeout=10)) as source, closing(
            sqlite3.connect(temporary_path, timeout=10)
        ) as target:
            source.backup(target)
        restored_health = validate_database(temporary_path)
        if not restored_health["valid"]:
            raise DatabaseError("The restored SQLite database failed integrity validation.")
        temporary_path.replace(destination_path)
    except (sqlite3.Error, OSError) as error:
        logger.exception("SQLite restore failed")
        raise DatabaseError("The SQLite database backup could not be restored.") from error
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return {
        "restored": str(destination_path),
        "safety_backup": str(safety_backup) if safety_backup else None,
        "schema_version": validate_database(destination_path)["schema_version"],
    }


def set_user_status(user_id, status, acting_user_id, db_path=DEFAULT_DB_PATH):
    if status not in {"active", "inactive"}:
        raise ValueError("Account status must be active or inactive.")
    with _connect(db_path) as connection:
        actor = connection.execute("SELECT role,status FROM users WHERE id=?", (int(acting_user_id),)).fetchone()
        if not actor or actor["role"] != "admin" or actor["status"] != "active":
            raise ValueError("An active administrator account is required for account management.")
        if int(user_id) == int(acting_user_id) and status == "inactive":
            raise ValueError("You cannot deactivate your own administrator account.")
        row = connection.execute("SELECT role,status FROM users WHERE id=?", (int(user_id),)).fetchone()
        if not row:
            raise ValueError("User account was not found.")
        if status == "inactive" and row["role"] == "admin" and row["status"] == "active":
            active_admins = connection.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND status='active'").fetchone()[0]
            if active_admins <= 1:
                raise ValueError("The last active administrator cannot be deactivated.")
        connection.execute(
            "UPDATE users SET status=?,updated_at=? WHERE id=?",
            (status, _timestamp(), int(user_id)),
        )
        if status == "inactive":
            connection.execute("DELETE FROM auth_sessions WHERE user_id=?", (int(user_id),))

