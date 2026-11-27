from datetime import datetime, timedelta, timezone

CN_TZ = timezone(timedelta(hours=8))


def to_iso(value: datetime) -> str:
    """Convert a naive UTC datetime from the database to Asia/Shanghai ISO 8601."""
    return value.replace(tzinfo=timezone.utc).astimezone(CN_TZ).isoformat(
        timespec="seconds"
    )
