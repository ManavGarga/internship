from datetime import date, datetime, timezone


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def today_utc() -> date:
    """Return the current UTC date."""
    return utc_now().date()


def ensure_utc(dt: datetime) -> datetime:
    """Validate that a datetime is timezone-aware and normalize it to UTC."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Datetime must be timezone-aware (e.g. end with 'Z' or '+00:00').")
    return dt.astimezone(timezone.utc)
