from datetime import UTC, date, datetime

from app.admin.analytics import Daily, period


def test_reporting_period_utc() -> None:
    start, end = period(7, date(2026, 11, 28))
    assert start == datetime(2026, 11, 22, tzinfo=UTC)
    assert end == datetime(2026, 11, 29, tzinfo=UTC)


def test_empty_daily_values() -> None:
    daily = Daily(day=date(2026, 11, 28))
    assert daily.live_minor == daily.test_minor == daily.live_paid == daily.test_paid == 0
