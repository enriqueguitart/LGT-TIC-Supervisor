"""Operacions comunes d'agregació de la supervisió."""

from collections.abc import Iterable

from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    EvaluationStatus,
    Severity,
)


def aggregate_severity(
    severities: Iterable[Severity | None],
) -> Severity | None:
    """Retorna la màxima severitat determinada."""

    return max(
        (severity for severity in severities if severity is not None),
        default=None,
    )


def aggregate_quality(
    statuses: Iterable[EvaluationStatus],
) -> EvaluationQuality:
    """Determina la qualitat del conjunt d'avaluacions."""

    valid_count = 0
    invalid_count = 0

    for status in statuses:
        if status in (
            EvaluationStatus.EVALUATED,
            EvaluationStatus.PENDING,
        ):
            valid_count += 1

        elif status == EvaluationStatus.INVALID_DATA:
            invalid_count += 1

    if valid_count == 0:
        return EvaluationQuality.INSUFFICIENT

    if invalid_count > 0:
        return EvaluationQuality.PARTIAL

    return EvaluationQuality.GOOD
