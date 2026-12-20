from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from app.db.migrations import transaction

SHORT_WINDOW = timedelta(minutes=5)
DAILY_WINDOW = timedelta(hours=24)
SHORT_LIMIT = 3
DAILY_LIMIT = 10


def register_gateway_dispatch(
    db,
    *,
    patient_id: str,
    now: datetime,
) -> int | None:
    current_time = now.astimezone(UTC)
    cutoff_24h = current_time - DAILY_WINDOW
    cutoff_5m = current_time - SHORT_WINDOW
    cutoff_text = _timestamp(cutoff_24h)
    current_text = _timestamp(current_time)
    retry_after: int | None = None

    with transaction(db):
        db.execute(
            "DELETE FROM voice_processing_attempts WHERE dispatched_at <= ?",
            (cutoff_text,),
        )
        rows = db.execute(
            """
            SELECT dispatched_at
            FROM voice_processing_attempts
            WHERE patient_id = ? AND dispatched_at > ?
            ORDER BY dispatched_at
            """,
            (patient_id, cutoff_text),
        ).fetchall()
        recent_5m = [
            _parse_timestamp(row["dispatched_at"])
            for row in rows
            if row["dispatched_at"] > _timestamp(cutoff_5m)
        ]
        retry_times = []
        if len(recent_5m) >= SHORT_LIMIT:
            retry_times.append(recent_5m[0] + SHORT_WINDOW)
        if len(rows) >= DAILY_LIMIT:
            retry_times.append(_parse_timestamp(rows[0]["dispatched_at"]) + DAILY_WINDOW)
        if retry_times:
            retry_after = max(
                1,
                math.ceil((max(retry_times) - current_time).total_seconds()),
            )
        else:
            db.execute(
                "INSERT INTO voice_processing_attempts (patient_id, dispatched_at) VALUES (?, ?)",
                (patient_id, current_text),
            )
    return retry_after


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
