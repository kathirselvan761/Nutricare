"""Controlled CLI script to create the initial NutriCare AI admin user.

Usage (interactive prompt):
    .\venv\Scripts\python.exe scripts\create_admin.py

Usage (via environment variables):
    $env:ADMIN_EMAIL="admin@example.com"
    $env:ADMIN_FULL_NAME="NutriCare Admin"
    $env:ADMIN_PASSWORD="..."
    .\venv\Scripts\python.exe scripts\create_admin.py
"""

import getpass
import os
import sys
from pathlib import Path

from sqlalchemy import func

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal  # noqa: E402
from app.dependencies import hash_password  # noqa: E402
from app.models import User  # noqa: E402
from app.schemas.auth import EMAIL_REGEX  # noqa: E402


def create_admin() -> None:
    email = (os.getenv("ADMIN_EMAIL") or input("Admin email: ")).strip().lower()
    if not EMAIL_REGEX.match(email):
        print("Error: Invalid email format.")
        sys.exit(1)

    full_name = (os.getenv("ADMIN_FULL_NAME") or input("Admin full name: ")).strip()
    if not full_name:
        print("Error: Full name cannot be blank.")
        sys.exit(1)

    password = os.getenv("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Admin password (min 8 chars): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("Error: Passwords do not match.")
            sys.exit(1)

    if len(password) < 8:
        print("Error: Password must be at least 8 characters.")
        sys.exit(1)

    db = SessionLocal()
    try:
        existing = db.query(User).filter(func.lower(User.email) == email).first()
        if existing:
            print(f"Error: A user with email '{email}' already exists (role={existing.role}).")
            sys.exit(1)

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        print(f"Admin account created successfully: id={admin.id}, email={admin.email}, role={admin.role}")
    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
