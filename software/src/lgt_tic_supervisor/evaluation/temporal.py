"""Tractament temporal comú de les dades de supervisió."""

from datetime import datetime, timezone
from math import isfinite


def parse_timestamp(value: str | datetime) -> datetime:
    """Interpreta un timestamp i el normalitza a UTC."""

    if isinstance(value, datetime):
        moment = value

    elif isinstance(value, str):
        if not value.strip():
            raise ValueError("Timestamp buit")

        try:
            moment = datetime.fromisoformat(value)

        except ValueError as exc:
            raise ValueError("Timestamp invàlid") from exc

    else:
        raise ValueError("Tipus de timestamp no vàlid")

    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Timestamp sense zona horària")

    try:
        return moment.astimezone(timezone.utc)

    except OverflowError as exc:
        raise ValueError(
            "Timestamp fora del rang temporal vàlid"
        ) from exc


def calculate_age_hours(
    value: str | datetime,
    *,
    now: datetime | None = None,
    future_tolerance_hours: int | float = 0.0,
) -> float:
    """Calcula l'antiguitat d'un timestamp en hores."""

    if (
        type(future_tolerance_hours) not in (int, float)
        or (
            type(future_tolerance_hours) is float
            and not isfinite(future_tolerance_hours)
        )
        or future_tolerance_hours < 0
    ):
        raise ValueError("Tolerància temporal no vàlida")

    moment = parse_timestamp(value)

    if now is None:
        reference = datetime.now(timezone.utc)

    else:
        if not isinstance(now, datetime):
            raise ValueError("Moment de referència no vàlid")

        reference = parse_timestamp(now)

    age = (reference - moment).total_seconds() / 3600

    if age < -future_tolerance_hours:
        raise ValueError("Timestamp futur")

    return max(0.0, age)
