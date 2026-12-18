"""Operacions comunes d'agregació de la supervisió."""

from collections.abc import Iterable

from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    EvaluationSummary,
    Incident,
    ServiceEvaluation,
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


def build_incidents(
    results: Iterable[EvaluationResult],
) -> tuple[Incident, ...]:
    """Construeix les incidències de les anomalies avaluades."""

    incidents: list[Incident] = []

    for result in results:
        if not result.abnormal:
            continue

        severity = result.severity

        if severity is None:
            continue

        message = result.message

        if not message or not message.strip():
            identifier = result.metric

            if result.instance is not None:
                identifier = f"{identifier}[{result.instance}]"

            message = (
                f"{identifier}: {severity.name}"
            )

        incidents.append(
            Incident(
                severity=severity,
                message=message,
                metric=result.metric,
                instance=result.instance,
            )
        )

    return tuple(incidents)


def build_summary(
    results: Iterable[EvaluationResult],
    *,
    available: bool,
) -> EvaluationSummary:
    """Construeix el resum comú d'avaluació d'un servei."""

    if type(available) is not bool:
        raise TypeError("La disponibilitat ha de ser booleana")

    items = tuple(results)

    if any(
        not isinstance(item, EvaluationResult)
        for item in items
    ):
        raise TypeError("Resultat d'avaluació no vàlid")

    severity = aggregate_severity(
        item.severity
        for item in items
        if item.evaluated
    )

    quality = aggregate_quality(
        item.status
        for item in items
    )

    return EvaluationSummary(
        severity=severity,
        quality=quality,
        available=available,
        incidents=build_incidents(items),
    )


def build_service_evaluation(
    service: str,
    results: Iterable[EvaluationResult],
    *,
    available: bool,
) -> ServiceEvaluation:
    """Construeix el resultat complet d'avaluació d'un servei."""

    items = tuple(results)

    return ServiceEvaluation(
        service=service,
        results=items,
        summary=build_summary(
            items,
            available=available,
        ),
    )
