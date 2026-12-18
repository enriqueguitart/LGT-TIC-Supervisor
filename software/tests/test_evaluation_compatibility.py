"""Proves de compatibilitat temporal amb el Supervisor antic."""

import pytest

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    EvaluationSummary,
    Incident,
    ServiceEvaluation,
    Severity,
    build_service_evaluation,
)

from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_severity,
    to_legacy_service_state,
    to_legacy_metric_state,
    to_legacy_incident,
    to_legacy_evaluation,
)


LEGACY_CASES = (
    (Severity.NORMAL, "verd"),
    (Severity.LOW, "groc"),
    (Severity.MEDIUM, "groc"),
    (Severity.HIGH, "vermell"),
    (Severity.CRITICAL, "vermell"),
    (None, "vermell"),
)


def evaluated(severity):
    return EvaluationResult(
        metric="test.metric",
        value=1,
        status=EvaluationStatus.EVALUATED,
        severity=severity,
        message="Anomalia de prova",
    )


@pytest.mark.parametrize("severity, expected", LEGACY_CASES)
def test_legacy_severity(severity, expected):
    assert to_legacy_severity(severity) == expected


@pytest.mark.parametrize("severity", (0, 1, True, "NORMAL", {}))
def test_invalid_legacy_severity(severity):
    with pytest.raises(TypeError):
        to_legacy_severity(severity)


@pytest.mark.parametrize("severity, expected", LEGACY_CASES[:-1])
def test_legacy_evaluated_metric(severity, expected):
    assert to_legacy_metric_state(
        evaluated(severity)
    ) == expected


@pytest.mark.parametrize(
    "status, expected",
    (
        (EvaluationStatus.INVALID_DATA, "vermell"),
        (EvaluationStatus.NO_RULE, "none"),
        (EvaluationStatus.NOT_APPLICABLE, "none"),
        (EvaluationStatus.PENDING, "none"),
    ),
)
def test_legacy_unevaluated_metric(status, expected):
    result = EvaluationResult(
        metric="test.metric",
        value=None,
        status=status,
    )

    assert to_legacy_metric_state(result) == expected


@pytest.mark.parametrize("severity, expected", LEGACY_CASES[:-1])
def test_legacy_available_service(severity, expected):
    service = build_service_evaluation(
        "vpn",
        (evaluated(severity),),
        available=True,
    )

    assert to_legacy_service_state(service) == expected


@pytest.mark.parametrize("severity", tuple(Severity))
def test_legacy_unavailable_service(severity):
    service = build_service_evaluation(
        "vpn",
        (evaluated(severity),),
        available=False,
    )

    assert to_legacy_service_state(service) == "vermell"


@pytest.mark.parametrize("available", (True, False))
def test_legacy_unknown_service(available):
    service = build_service_evaluation(
        "vpn",
        (),
        available=available,
    )

    assert to_legacy_service_state(service) == "vermell"


def test_legacy_partial_quality():
    invalid = EvaluationResult(
        metric="test.invalid",
        value=None,
        status=EvaluationStatus.INVALID_DATA,
    )

    service = build_service_evaluation(
        "vpn",
        (evaluated(Severity.NORMAL), invalid),
        available=True,
    )

    assert to_legacy_service_state(service) == "groc"

    assert service.severity is Severity.NORMAL
    assert service.quality is EvaluationQuality.PARTIAL
    assert service.available is True
    assert not service.incidents


@pytest.mark.parametrize("severity, expected", LEGACY_CASES[1:-1])
def test_legacy_incident(severity, expected):
    incident = Incident(
        severity=severity,
        message="Anomalia de prova",
        metric="test.metric",
        instance="test",
    )

    assert to_legacy_incident(incident) == {
        "nivell": expected,
        "missatge": "Anomalia de prova",
    }


def test_legacy_complete_evaluation():
    result = evaluated(Severity.CRITICAL)

    service = build_service_evaluation(
        "vpn",
        (result,),
        available=True,
    )

    metrics = {
        "test": {
            "valor": 1,
            "unitat": None,
            "estat": "vermell",
        },
    }

    legacy = to_legacy_evaluation(
        service,
        metrics=metrics,
    )

    assert legacy == {
        "estat": "vermell",
        "incidencies": [
            {
                "nivell": "vermell",
                "missatge": "Anomalia de prova",
            },
        ],
        "metriques": metrics,
    }

    assert legacy["metriques"] is not metrics
    assert service.severity is Severity.CRITICAL
    assert service.results == (result,)


@pytest.mark.parametrize("metrics", (None, [], "", 1))
def test_invalid_legacy_metrics(metrics):
    service = build_service_evaluation(
        "vpn",
        (),
        available=False,
    )

    with pytest.raises(TypeError):
        to_legacy_evaluation(
            service,
            metrics=metrics,
        )


@pytest.mark.parametrize(
    "function",
    (
        to_legacy_service_state,
        to_legacy_metric_state,
        to_legacy_incident,
    ),
)
@pytest.mark.parametrize("value", (None, {}, 1))
def test_invalid_legacy_object(function, value):
    with pytest.raises(TypeError):
        function(value)


def test_invalid_legacy_evaluation():
    with pytest.raises(TypeError):
        to_legacy_evaluation(None, metrics={})


LEGACY_SERVICE_MATRIX = (
    # Severitat, GOOD, PARTIAL, INSUFFICIENT
    (
        Severity.NORMAL,
        "verd", "groc", "vermell",
    ),
    (
        Severity.LOW,
        "groc", "groc", "vermell",
    ),
    (
        Severity.MEDIUM,
        "groc", "groc", "vermell",
    ),
    (
        Severity.HIGH,
        "vermell", "vermell", "vermell",
    ),
    (
        Severity.CRITICAL,
        "vermell", "vermell", "vermell",
    ),
    (
        None,
        "vermell", "vermell", "vermell",
    ),
)


@pytest.mark.parametrize(
    "severity, good, partial, insufficient",
    LEGACY_SERVICE_MATRIX,
)
@pytest.mark.parametrize(
    "quality",
    tuple(EvaluationQuality),
)
@pytest.mark.parametrize(
    "available",
    (True, False),
)
def test_legacy_service_state_matrix(
    severity,
    good,
    partial,
    insufficient,
    quality,
    available,
):
    """Valida la matriu completa de compatibilitat."""

    summary = EvaluationSummary(
        severity=severity,
        quality=quality,
        available=available,
    )

    service = ServiceEvaluation(
        service="test",
        results=(),
        summary=summary,
    )

    expected_by_quality = {
        EvaluationQuality.GOOD: good,
        EvaluationQuality.PARTIAL: partial,
        EvaluationQuality.INSUFFICIENT: insufficient,
    }

    expected = (
        expected_by_quality[quality]
        if available
        else "vermell"
    )

    assert to_legacy_service_state(service) == expected

    # La conversió no modifica el model comú.
    assert service.summary is summary
    assert service.severity is severity
    assert service.quality is quality
    assert service.available is available
    assert not service.incidents
