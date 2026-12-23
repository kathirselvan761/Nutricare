import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DB_SSLMODE = os.getenv("DB_SSLMODE", "").strip()

if DATABASE_URL:
    # Normalize Render/Heroku postgres:// or plain postgresql:// URLs for SQLAlchemy + psycopg 3
    if DATABASE_URL.startswith("postgres://"):
        database_url = "postgresql+psycopg://" + DATABASE_URL[len("postgres://"):]
    elif DATABASE_URL.startswith("postgresql://"):
        database_url = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]
    else:
        database_url = DATABASE_URL
    parsed = urlparse(database_url)
    db_host = parsed.hostname or ""
else:
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_HOST = os.getenv("DB_HOST")
    DB_PORT = int(os.getenv("DB_PORT", "5432"))
    DB_NAME = os.getenv("DB_NAME", "postgres")

    required_variables = {
        "DB_USER": DB_USER,
        "DB_PASSWORD": DB_PASSWORD,
        "DB_HOST": DB_HOST,
    }
    missing_variables = [
        name for name, value in required_variables.items() if not value
    ]
    if missing_variables:
        raise RuntimeError(
            f"Missing database environment variables: {', '.join(missing_variables)}"
        )

    db_host = DB_HOST or ""
    database_url = URL.create(
        drivername="postgresql+psycopg",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )

is_local_host = db_host in {"localhost", "127.0.0.1", "::1"}
effective_sslmode = DB_SSLMODE or ("disable" if is_local_host else "require")
connect_args = {"sslmode": effective_sslmode} if effective_sslmode else {}

# On Vercel serverless, use NullPool so short-lived function invocations do not
# hold idle connections against Neon/Supabase PgBouncer limits.
is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
if is_serverless:
    engine = create_engine(
        database_url,
        poolclass=NullPool,
        connect_args=connect_args,
    )
else:
    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        connect_args=connect_args,
    )

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
