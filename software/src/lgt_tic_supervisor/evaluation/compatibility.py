"""Compatibilitat temporal amb el model antic del Supervisor."""

from typing import Any

from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    Incident,
    ServiceEvaluation,
    Severity,
)


_LEGACY_SEVERITIES = {
    Severity.NORMAL: "verd",
    Severity.LOW: "groc",
    Severity.MEDIUM: "groc",
    Severity.HIGH: "vermell",
    Severity.CRITICAL: "vermell",
}


def to_legacy_severity(
    severity: Severity | None,
) -> str:
    """Converteix una severitat al model antic."""

    if severity is None:
        return "vermell"

    if not isinstance(severity, Severity):
        raise TypeError("Severitat no vàlida")

    return _LEGACY_SEVERITIES[severity]


def to_legacy_service_state(
    evaluation: ServiceEvaluation,
) -> str:
    """Converteix l'estat global al contracte antic."""

    if not isinstance(evaluation, ServiceEvaluation):
        raise TypeError("Avaluació de servei no vàlida")

    if not evaluation.available:
        return "vermell"

    if evaluation.severity is None:
        return "vermell"

    if evaluation.quality is EvaluationQuality.INSUFFICIENT:
        return "vermell"

    if (
        evaluation.quality is EvaluationQuality.PARTIAL
        and evaluation.severity is Severity.NORMAL
    ):
        return "groc"

    return to_legacy_severity(evaluation.severity)


def to_legacy_metric_state(
    result: EvaluationResult,
) -> str:
    """Determina l'estat antic d'una mètrica."""

    if not isinstance(result, EvaluationResult):
        raise TypeError("Resultat d'avaluació no vàlid")

    if result.status is EvaluationStatus.EVALUATED:
        return to_legacy_severity(result.severity)

    if result.status is EvaluationStatus.INVALID_DATA:
        return "vermell"

    return "none"


def to_legacy_incident(
    incident: Incident,
) -> dict[str, Any]:
    """Converteix una incidència al format antic."""

    if not isinstance(incident, Incident):
        raise TypeError("Incidència no vàlida")

    return {
        "nivell": to_legacy_severity(incident.severity),
        "missatge": incident.message,
    }


def to_legacy_evaluation(
    evaluation: ServiceEvaluation,
    *,
    metrics: dict[str, Any],
) -> dict[str, Any]:
    """Construeix una avaluació compatible amb el nucli antic."""

    if not isinstance(evaluation, ServiceEvaluation):
        raise TypeError("Avaluació de servei no vàlida")

    if not isinstance(metrics, dict):
        raise TypeError("Les mètriques han de formar un diccionari")

    return {
        "estat": to_legacy_service_state(evaluation),
        "incidencies": [
            to_legacy_incident(incident) for incident in evaluation.incidents
        ],
        "metriques": dict(metrics),
    }
