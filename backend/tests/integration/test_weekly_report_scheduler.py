from contextlib import closing
from datetime import UTC, datetime

from app.db.connection import connect_db
from app.main import _generate_scheduled_report
from tests.conftest import create_test_system


class EmailCollector:
    def __init__(self):
        self.sent = []

    def send_report_ready(self, recipient: str, report_url: str):
        self.sent.append((recipient, report_url))


def test_weekly_scheduler_waits_until_monday_eight_am_local_and_sends_once(tmp_path):
    current_time = [datetime(2026, 12, 21, 2, 59, tzinfo=UTC)]
    notifier = EmailCollector()
    system = create_test_system(
        tmp_path,
        now=lambda: current_time[0],
        email_notifier=notifier,
    )
    try:
        _generate_scheduled_report(system.app)
        with closing(connect_db(str(system.db_path))) as db:
            assert db.execute("SELECT count(*) FROM weekly_report_runs").fetchone()[0] == 0

        current_time[0] = datetime(2026, 12, 21, 3, 0, tzinfo=UTC)
        _generate_scheduled_report(system.app)
        with closing(connect_db(str(system.db_path))) as db:
            report = db.execute(
                "SELECT week_start_local, status, email_status FROM weekly_report_runs"
            ).fetchone()
        assert tuple(report) == ("2026-12-14", "ready", "sent")
        assert len(notifier.sent) == 1
        assert "reportWeek=2026-12-14" in notifier.sent[0][1]

        _generate_scheduled_report(system.app)
        assert len(notifier.sent) == 1
    finally:
        system.close()
