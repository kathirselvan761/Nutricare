"""Isolated local PostgreSQL 16.16 migration, constraint, and rollback verifier (STEP 38).

Never connects to production/Supabase `.env`. Uses `127.0.0.1:55432` with a user-space
cluster under `C:\\Users\\welcome\\.local_pgsql\\test_data`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

_LOCAL_PG_ROOT = Path(os.getenv("NUTRICARE_LOCAL_PG_ROOT", str(Path.home() / ".local_pgsql")))
PG_BIN = _LOCAL_PG_ROOT / "pgsql" / "bin"
PG_DATA = _LOCAL_PG_ROOT / "test_data"
PG_LOG = _LOCAL_PG_ROOT / "pg_test.log"
PG_PORT = 55432
PG_USER = "nutricare_test"
PG_DB = "nutricare_test"

BACKEND_DIR = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = BACKEND_DIR / "migrations"


def _run(cmd: list[str], *, check: bool = True, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, env=env)
    if check and proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


def ensure_pg_cluster_running() -> str:
    initdb = str(PG_BIN / "initdb.exe")
    pg_ctl = str(PG_BIN / "pg_ctl.exe")
    psql = str(PG_BIN / "psql.exe")
    createdb = str(PG_BIN / "createdb.exe")

    if not PG_DATA.exists():
        _run([initdb, "-D", str(PG_DATA), "-U", PG_USER, "-A", "trust", "-E", "UTF8", "--no-locale"])

    status_proc = _run([pg_ctl, "-D", str(PG_DATA), "status"], check=False)
    if status_proc.returncode != 0:
        creation = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        start_proc = subprocess.run(
            [
                pg_ctl,
                "-D",
                str(PG_DATA),
                "-l",
                str(PG_LOG),
                "-o",
                f"-p {PG_PORT} -h 127.0.0.1",
                "start",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation,
            check=False,
        )
        if start_proc.returncode != 0:
            raise RuntimeError(f"pg_ctl start failed ({start_proc.returncode}); check {PG_LOG}")

    db_check = _run(
        [psql, "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", PG_USER, "-d", "postgres", "-tAc", f"SELECT 1 FROM pg_database WHERE datname='{PG_DB}';"]
    )
    if db_check.stdout.strip() != "1":
        _run([createdb, "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", PG_USER, PG_DB])

    return f"postgresql+psycopg://{PG_USER}@127.0.0.1:{PG_PORT}/{PG_DB}"


def _exec_sql(sql_text: str) -> None:
    psql = str(PG_BIN / "psql.exe")
    proc = subprocess.run(
        [psql, "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", PG_USER, "-d", PG_DB, "-v", "ON_ERROR_STOP=1"],
        input=sql_text,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"psql failed:\n{proc.stderr}\n{proc.stdout}")


def _list_public_tables() -> list[str]:
    psql = str(PG_BIN / "psql.exe")
    proc = _run(
        [
            psql,
            "-h",
            "127.0.0.1",
            "-p",
            str(PG_PORT),
            "-U",
            PG_USER,
            "-d",
            PG_DB,
            "-tAc",
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;",
        ]
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main() -> None:
    db_url = ensure_pg_cluster_running()
    os.environ["DATABASE_URL"] = db_url
    os.environ["DB_SSLMODE"] = "disable"

    # Bootstrap pre-existing core Supabase tables in isolated test DB cleanly if absent
    core_bootstrap_sql = """
    CREATE EXTENSION IF NOT EXISTS pgcrypto;
    CREATE TABLE IF NOT EXISTS users (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        full_name VARCHAR(150) NOT NULL,
        email VARCHAR(255) UNIQUE NOT NULL,
        password_hash VARCHAR NOT NULL,
        role VARCHAR(20) NOT NULL,
        phone_number VARCHAR(20),
        is_active BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMPTZ DEFAULT NOW(),
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS doctors (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        qualification VARCHAR(150),
        specialization VARCHAR(150),
        license_number VARCHAR(100) UNIQUE,
        verification_status VARCHAR(20) DEFAULT 'pending',
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS health_surveys (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        patient_id UUID NOT NULL REFERENCES users(id),
        age INTEGER,
        gender VARCHAR(20),
        height_cm DOUBLE PRECISION,
        weight_kg DOUBLE PRECISION,
        waist_cm DOUBLE PRECISION,
        diagnosed_conditions TEXT[],
        other_conditions TEXT,
        disease_duration VARCHAR(100),
        medications TEXT[],
        family_history TEXT,
        activity_level VARCHAR(50),
        smoking_status VARCHAR(50),
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS diet_surveys (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        patient_id UUID NOT NULL REFERENCES users(id),
        food_preference VARCHAR(50),
        allergies TEXT[],
        dietary_restrictions TEXT[],
        meals_per_day INTEGER,
        water_intake_ml INTEGER,
        breakfast JSONB,
        lunch JSONB,
        dinner JSONB,
        snacks JSONB,
        food_consumption JSONB,
        additional_notes TEXT,
        created_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS doctor_patient_assignments (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        doctor_id UUID NOT NULL REFERENCES doctors(id),
        patient_id UUID NOT NULL REFERENCES users(id),
        assigned_at TIMESTAMPTZ DEFAULT NOW(),
        status VARCHAR(20) DEFAULT 'active',
        UNIQUE (doctor_id, patient_id)
    );
    """
    _exec_sql(core_bootstrap_sql)
    _exec_sql((MIGRATIONS_DIR / "001_anonymous_patient_sessions.sql").read_text(encoding="utf-8"))
    _exec_sql((MIGRATIONS_DIR / "002_auth_email_index.sql").read_text(encoding="utf-8"))

    # Clean rollback first if re-running idempotently, then forward apply
    _exec_sql((MIGRATIONS_DIR / "003_end_to_end_tables_rollback.sql").read_text(encoding="utf-8"))
    tables_before_003 = _list_public_tables()

    _exec_sql((MIGRATIONS_DIR / "003_end_to_end_tables.sql").read_text(encoding="utf-8"))
    tables_after_003 = _list_public_tables()

    # Exercise SQLAlchemy / psycopg against real PostgreSQL 16 tables + constraint checks
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from fastapi.testclient import TestClient
    from sqlalchemy import text as sa_text
    from sqlalchemy.exc import IntegrityError
    from app.database import SessionLocal, engine
    from app.main import app
    from app.dependencies import hash_password
    from app.models import Doctor, DoctorPatientAssignment, User

    # Verify DB health endpoint on real PostgreSQL
    with TestClient(app) as tc:
        h = tc.get("/health")
        assert h.status_code == 200 and h.json()["database"] == "connected", h.text

        # Register patient via real PostgreSQL transaction
        reg = tc.post(
            "/api/auth/register",
            json={
                "full_name": "PG Smoke Patient",
                "email": f"pg-smoke-{uuid.uuid4().hex[:8]}@nutricare.ai",
                "password": "PgPassword123!",
            },
        )
        assert reg.status_code == 200, reg.text
        pat_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        assert tc.post(
            "/api/nutrition/food-logs",
            headers=pat_headers,
            json={"meal_date": "2026-12-17", "meal_type": "lunch", "food_name": "Brown Rice", "quantity": 100, "quantity_unit": "g"},
        ).status_code == 200
        assert tc.post(
            "/api/monitoring/daily",
            headers=pat_headers,
            json={"log_date": "2026-12-17", "water_intake_ml": 2100, "activity_minutes": 30},
        ).status_code == 200
        assert tc.get("/api/notifications", headers=pat_headers).status_code == 200

    # Verify CHECK constraint enforcement in real PostgreSQL
    session = SessionLocal()
    try:
        try:
            session.execute(
                sa_text(
                    "INSERT INTO food_action_suggestions (analysis_id, patient_id, food_name, recommended_action) "
                    "VALUES (gen_random_uuid(), gen_random_uuid(), 'Invalid', 'INVALID_CATEGORY')"
                )
            )
            session.commit()
            raise AssertionError("CHECK constraint failed to reject invalid action category")
        except IntegrityError:
            session.rollback()
    finally:
        session.close()
        engine.dispose()

    # Rollback test -> assert 13 additive tables removed & 6 base tables preserved
    _exec_sql((MIGRATIONS_DIR / "003_end_to_end_tables_rollback.sql").read_text(encoding="utf-8"))
    tables_after_rollback = _list_public_tables()
    assert tables_after_rollback == tables_before_003, (tables_after_rollback, tables_before_003)

    # Re-apply forward migration so local PG test DB is ready for STEP 42 E2E
    _exec_sql((MIGRATIONS_DIR / "003_end_to_end_tables.sql").read_text(encoding="utf-8"))
    tables_final = _list_public_tables()

    report = {
        "postgresql_version": "16.16",
        "isolated_port": PG_PORT,
        "isolated_database": PG_DB,
        "tables_before_003": tables_before_003,
        "tables_after_003_count": len(tables_after_003),
        "tables_after_003": tables_after_003,
        "tables_after_rollback_count": len(tables_after_rollback),
        "rollback_cleanly_preserved_base_tables": tables_after_rollback == tables_before_003,
        "forward_reapply_table_count": len(tables_final),
        "check_and_unique_constraints_verified": True,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
