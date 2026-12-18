"""Proves del component temporal comú d'avaluació."""

from datetime import datetime, timedelta, timezone

import pytest

from lgt_tic_supervisor.evaluation import (
    calculate_age_hours,
    parse_timestamp,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)


# ============================================================
# INTERPRETACIÓ I NORMALITZACIÓ
# ============================================================


@pytest.mark.parametrize(
    "value",
    [
        "2026-12-18T12:00:00Z",
        "2026-12-18T12:00:00+00:00",
        "2026-12-18T13:00:00+01:00",
        "2026-12-18T07:00:00-05:00",
        "2026-12-18T12:00:00+0000",
        "2026-12-18T12:00:00.000000Z",
        NOW,
        NOW.astimezone(
            timezone(timedelta(hours=2))
        ),
    ],
)
def test_parse_timestamp_utc(value):
    result = parse_timestamp(value)

    assert result == NOW
    assert result.tzinfo is timezone.utc


def test_parse_timestamp_microseconds():
    result = parse_timestamp(
        "2026-12-18T12:00:00.123456Z"
    )

    assert result.microsecond == 123456


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "   ",
        "invalid",
        "2026-02-30T12:00:00Z",
        "2026-12-18",
        "2026-12-18T12:00:00",
        datetime(2026, 12, 18, 12, 0),
        0,
        123.45,
        True,
        False,
        [],
        {},
    ],
)
def test_parse_timestamp_invalid(value):
    with pytest.raises(ValueError):
        parse_timestamp(value)


# ============================================================
# CÀLCUL D'ANTIGUITAT
# ============================================================


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, 0.0),
        (60, 1 / 60),
        (1800, 0.5),
        (3600, 1.0),
        (5400, 1.5),
        (86400, 24.0),
        (172800, 48.0),
        (266400, 74.0),
    ],
)
def test_calculate_age_hours(seconds, expected):
    moment = NOW - timedelta(seconds=seconds)

    result = calculate_age_hours(
        moment,
        now=NOW,
    )

    assert result == pytest.approx(expected)


def test_calculate_age_hours_string():
    assert calculate_age_hours(
        "2026-12-17T12:00:00Z",
        now=NOW,
    ) == 24.0


def test_calculate_age_hours_timezone():
    assert calculate_age_hours(
        "2026-12-18T12:00:00+02:00",
        now=NOW,
    ) == 2.0


def test_calculate_age_hours_reference_timezone():
    reference = NOW.astimezone(
        timezone(timedelta(hours=3))
    )

    assert calculate_age_hours(
        NOW - timedelta(hours=2),
        now=reference,
    ) == 2.0


def test_calculate_age_hours_precision():
    moment = NOW - timedelta(seconds=1)

    result = calculate_age_hours(
        moment,
        now=NOW,
    )

    assert result == pytest.approx(1 / 3600)
    assert result > 0


def test_calculate_age_hours_default_now():
    before = datetime.now(timezone.utc)
    moment = before - timedelta(hours=1)

    result = calculate_age_hours(moment)

    after = datetime.now(timezone.utc)

    minimum = (
        before - moment
    ).total_seconds() / 3600

    maximum = (
        after - moment
    ).total_seconds() / 3600

    assert minimum <= result <= maximum


# ============================================================
# TIMESTAMPS FUTURS
# ============================================================


@pytest.mark.parametrize(
    "seconds",
    [0.000001, 1, 60, 3600],
)
def test_future_timestamp_rejected(seconds):
    moment = NOW + timedelta(seconds=seconds)

    with pytest.raises(
        ValueError,
        match="Timestamp futur",
    ):
        calculate_age_hours(moment, now=NOW)


@pytest.mark.parametrize(
    "seconds",
    [1, 60, 180, 359, 360],
)
def test_future_timestamp_within_tolerance(seconds):
    moment = NOW + timedelta(seconds=seconds)

    result = calculate_age_hours(
        moment,
        now=NOW,
        future_tolerance_hours=0.1,
    )

    assert result == 0.0


@pytest.mark.parametrize(
    "seconds",
    [360.000001, 361, 600, 3600],
)
def test_future_timestamp_outside_tolerance(seconds):
    moment = NOW + timedelta(seconds=seconds)

    with pytest.raises(
        ValueError,
        match="Timestamp futur",
    ):
        calculate_age_hours(
            moment,
            now=NOW,
            future_tolerance_hours=0.1,
        )


def test_tolerance_does_not_change_past_age():
    moment = NOW - timedelta(hours=2)

    assert calculate_age_hours(
        moment,
        now=NOW,
        future_tolerance_hours=0.1,
    ) == 2.0


# ============================================================
# VALIDACIÓ DELS PARÀMETRES
# ============================================================


@pytest.mark.parametrize(
    "tolerance",
    [
        -1,
        -0.1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        None,
        "0.1",
        [],
        {},
    ],
)
def test_invalid_future_tolerance(tolerance):
    with pytest.raises(
        ValueError,
        match="Tolerància temporal no vàlida",
    ):
        calculate_age_hours(
            NOW,
            now=NOW,
            future_tolerance_hours=tolerance,
        )


@pytest.mark.parametrize(
    "reference",
    [
        "2026-12-18T12:00:00Z",
        datetime(2026, 12, 18, 12, 0),
        0,
        True,
        [],
        {},
    ],
)
def test_invalid_reference(reference):
    with pytest.raises(ValueError):
        calculate_age_hours(
            NOW,
            now=reference,
        )


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid",
        "2026-12-18T12:00:00",
        True,
        123,
    ],
)
def test_invalid_age_timestamp(value):
    with pytest.raises(ValueError):
        calculate_age_hours(
            value,
            now=NOW,
        )


@pytest.mark.parametrize(
    "timestamp",
    (
        "0001-01-01T00:00:00+01:00",
        "9999-12-31T23:59:59-01:00",
    ),
)
def test_timestamp_fora_rang_utc(timestamp):
    with pytest.raises(
        ValueError,
        match="Timestamp fora del rang temporal",
    ):
        parse_timestamp(timestamp)
