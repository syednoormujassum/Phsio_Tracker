from __future__ import annotations

import argparse
from datetime import UTC, datetime
from uuid import uuid4

from app.auth.session_service import ensure_doctor_account
from app.core.config import (
    PROJECT_ROOT,
    Settings,
    validate_database_settings,
    validate_settings,
)
from app.db.backup import backup_database, restore_database
from app.db.connection import connect_db, initialize_database


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage the physiotherapy attendance database.")
    parser.add_argument("command", choices=("migrate", "bootstrap", "backup", "restore"))
    parser.add_argument("backup_path", nargs="?")
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.command == "migrate":
        validate_database_settings(settings)
        initialize_database(settings)
        print("Database migrations applied.")
        return
    validate_settings(settings)
    if args.command == "restore":
        if settings.database_engine != "sqlite":
            raise SystemExit("SQLite restore is unavailable when DATABASE_ENGINE=mysql.")
        if not args.backup_path:
            parser.error("restore requires the backup file path")
        target = restore_database(args.backup_path, settings.database_path)
        print(f"SQLite database restored from {args.backup_path} to {target}")
        return
    initialize_database(settings)
    if args.command == "bootstrap":
        db = connect_db(settings)
        try:
            existing = db.execute("SELECT id FROM users WHERE role = 'doctor'").fetchone()
            if existing:
                print("Doctor account already exists.")
                return
            if not settings.doctor_bootstrap_email or not settings.doctor_bootstrap_password:
                raise SystemExit("DOCTOR_BOOTSTRAP_EMAIL and DOCTOR_BOOTSTRAP_PASSWORD are required.")
            result = ensure_doctor_account(
                db,
                email=settings.doctor_bootstrap_email,
                password=settings.doctor_bootstrap_password,
                display_name=settings.doctor_display_name,
                clinic_name=settings.clinic_name,
                time_zone=settings.clinic_time_zone,
                doctor_email=settings.doctor_email or settings.doctor_bootstrap_email,
            )
        finally:
            db.close()
        print("Doctor account created." if result["created"] else "Doctor account already exists.")
        return
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%S")
    if settings.database_engine != "sqlite":
        raise SystemExit("Use MySQL's managed backup or mysqldump tooling for MySQL databases.")
    backup_path = PROJECT_ROOT / "backups" / f"attendance-{stamp}-{uuid4().hex[:8]}.sqlite"
    db = connect_db(settings)
    try:
        target = backup_database(db, backup_path)
    finally:
        db.close()
    print(f"SQLite backup written to {target}")


if __name__ == "__main__":
    main()
