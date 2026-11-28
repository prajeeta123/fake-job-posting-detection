"""Local SQLite authentication and account-scoped analysis storage.

Passwords use salted scrypt hashes. Streamlit receives only an opaque session
token; every rerun resolves that token against an active SQLite account.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = Path(os.getenv("SCAMLENS_AUTH_DB", PROJECT_ROOT / "data" / "scamlens_auth.sqlite3")).expanduser().resolve()
ROLES = {"candidate", "company", "admin"}
REGISTERABLE_ROLES = {"candidate", "company"}
PASSWORD_MIN_LENGTH = 12
SESSION_HOURS = 12
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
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
    "admin": {
        "name": "ScamLens Demo Administrator",
        "email": "admin.demo@scamlens.local",
        "password": "AdminDemo@123",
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
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    salt = secrets.token_bytes(16)
    n, r, p = 1 << 14, 8, 1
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
        connection.executescript(
            """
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
                created_at TEXT NOT NULL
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
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_analyses_user_created ON analyses(user_id, created_at);
            """
        )
        connection.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (_timestamp(),))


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
    connection.execute(
        "INSERT INTO users (name,email,password_hash,role,status,company_name,company_website,company_industry,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (name, email, hash_password(password), role, "active", company_name, company_website,
         company_industry, _timestamp()),
    )


def register_user(name, email, password, role, company_name="", db_path=DEFAULT_DB_PATH):
    name, email, company_name = _validate_account(name, email, password, role, company_name)
    password_hash = hash_password(password)
    with _connect(db_path) as connection:
        try:
            connection.execute(
                "INSERT INTO users (name,email,password_hash,role,status,company_name,created_at) VALUES (?,?,?,?,?,?,?)",
                (name, email, password_hash, role, "active", company_name, _timestamp()),
            )
        except sqlite3.IntegrityError as error:
            if "users.email" in str(error).lower() or "unique" in str(error).lower():
                raise ValueError("An account with that email already exists.") from error
            raise
        row = connection.execute("SELECT id,name,email,role,status,company_name,company_website,company_industry,created_at FROM users WHERE email=?", (email,)).fetchone()
        return dict(row)


def provision_admin_from_env(db_path=DEFAULT_DB_PATH):
    """Provision once, only when both environment variables are configured."""
    initialize_database(db_path)
    with _connect(db_path) as connection:
        exists = connection.execute("SELECT 1 FROM users WHERE role='admin' LIMIT 1").fetchone()
    if exists:
        os.environ.pop("SCAMLENS_ADMIN_PASSWORD", None)
        return "admin exists"

    email = os.getenv("SCAMLENS_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("SCAMLENS_ADMIN_PASSWORD", "")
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

    with _connect(db_path) as connection:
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
        row = connection.execute("SELECT * FROM users WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        password_valid = verify_password(password, row["password_hash"] if row else _DUMMY_PASSWORD_HASH)
        valid = bool(row and row["status"] == "active" and row["role"] == selected_role and password_valid)
        if not valid:
            return None
        token = secrets.token_urlsafe(32)
        created = _now()
        expires = created + timedelta(hours=SESSION_HOURS)
        connection.execute(
            "INSERT INTO auth_sessions(token_hash,user_id,created_at,expires_at) VALUES (?,?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), row["id"], _timestamp(created), _timestamp(expires)),
        )
        return token


def get_authenticated_user(token, db_path=DEFAULT_DB_PATH):
    if not isinstance(token, str) or len(token) < 32:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT u.id,u.name,u.email,u.role,u.status,u.company_name,u.company_website,u.company_industry,u.created_at "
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
        connection.execute(
            "UPDATE users SET name=?,company_name=?,company_website=?,company_industry=? WHERE id=?",
            (name, company_name, company_website, company_industry, int(user_id)),
        )


def record_analysis(user_id, record, indicators=(), db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO analyses(user_id,title,company,prediction,probability,mode,threshold,indicators_json,created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (int(user_id), str(record["title"])[:300], str(record["company"])[:300], record["prediction"],
             float(record["probability"]), record["mode"], float(record["threshold"]),
             json.dumps(list(indicators), ensure_ascii=False), record["timestamp"]),
        )
        return cursor.lastrowid


def get_user_analyses(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id,user_id,title,company,prediction,probability,mode,threshold,indicators_json,created_at AS timestamp "
            "FROM analyses WHERE user_id=? ORDER BY created_at DESC,id DESC",
            (int(user_id),),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["indicators"] = json.loads(item.pop("indicators_json") or "[]")
        results.append(item)
    return results


def clear_user_analyses(user_id, db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        connection.execute("DELETE FROM analyses WHERE user_id=?", (int(user_id),))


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


def list_users(db_path=DEFAULT_DB_PATH):
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id,name,email,role,status,company_name,created_at FROM users ORDER BY created_at DESC,id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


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
        connection.execute("UPDATE users SET status=? WHERE id=?", (status, int(user_id)))
        if status == "inactive":
            connection.execute("DELETE FROM auth_sessions WHERE user_id=?", (int(user_id),))

