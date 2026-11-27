from datetime import date, datetime, time, timedelta, timezone

CN_TZ = timezone(timedelta(hours=8))


def to_iso(value: datetime) -> str:
    """Convert a naive UTC datetime from the database to Asia/Shanghai ISO 8601."""
    return value.replace(tzinfo=timezone.utc).astimezone(CN_TZ).isoformat(
        timespec="seconds"
    )


def local_date_range(value: str) -> tuple[datetime, datetime]:
    """Parse YYYY-MM-DD in Asia/Shanghai into a naive UTC half-open range."""
    try:
        day = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("invalid_date") from exc
    start_local = datetime.combine(day, time.min, tzinfo=CN_TZ)
    end_local = start_local + timedelta(days=1)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )
