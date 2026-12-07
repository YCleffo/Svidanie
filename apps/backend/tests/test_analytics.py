from datetime import UTC, date, datetime

from app.admin.analytics import Daily, Funnel, aggregate_funnels, period


def test_reporting_period_utc() -> None:
    start, end = period(7, date(2026, 11, 28))
    assert start == datetime(2026, 11, 22, tzinfo=UTC)
    assert end == datetime(2026, 11, 29, tzinfo=UTC)


def test_empty_daily_values() -> None:
    daily = Daily(day=date(2026, 11, 28))
    assert daily.live_minor == daily.test_minor == daily.live_paid == daily.test_paid == 0


def test_aggregate_conversion_by_template() -> None:
    a = Funnel(
        created=3,
        checkout=2,
        paid=1,
        paid_test=1,
        published=2,
        opened=1,
        accepted=1,
        declined=0,
        finished=0,
    )
    b = Funnel(
        created=4,
        checkout=2,
        paid=0,
        paid_test=1,
        published=1,
        opened=1,
        accepted=0,
        declined=0,
        finished=1,
    )
    result = aggregate_funnels([a, b])
    assert (result.created, result.checkout, result.paid, result.paid_test) == (7, 4, 1, 2)
    assert (result.published, result.opened, result.accepted, result.finished) == (3, 2, 1, 1)
    assert all(value == 0 for value in aggregate_funnels([]).model_dump().values())
