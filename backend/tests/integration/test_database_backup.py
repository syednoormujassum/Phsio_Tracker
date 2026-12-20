from contextlib import closing

from app.db.backup import backup_database, restore_database
from app.db.connection import connect_db
from app.db.migrations import run_migrations


def test_online_backup_contains_a_consistent_database_copy(tmp_path):
    source_path = tmp_path / "source.sqlite"
    backup_path = tmp_path / "backups" / "attendance.sqlite"
    restored_path = tmp_path / "restored.sqlite"
    with closing(connect_db(str(source_path))) as source:
        run_migrations(source)
        source.execute(
            """INSERT INTO users (id, role, email_normalized, display_name, password_hash, active)
               VALUES ('doctor-1', 'doctor', 'doctor@example.com', 'Doctor', 'hash', 1)"""
        )
        source.commit()
        assert backup_database(source, backup_path) == backup_path.resolve()

    with closing(connect_db(str(backup_path))) as backup:
        assert backup.execute("SELECT display_name FROM users WHERE id = 'doctor-1'").fetchone()[0] == "Doctor"
    assert restore_database(backup_path, restored_path) == restored_path.resolve()
    with closing(connect_db(str(restored_path))) as restored:
        assert restored.execute("SELECT display_name FROM users WHERE id = 'doctor-1'").fetchone()[0] == "Doctor"
