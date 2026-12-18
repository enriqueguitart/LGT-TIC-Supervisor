"""Proves de construcció comuna de resultats d'avaluació."""

import pytest

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    ServiceEvaluation,
    Severity,
    build_incidents,
    build_summary,
    build_service_evaluation,
)


def evaluated(severity, **kwargs):
    return EvaluationResult(
        metric=kwargs.pop("metric", "test.metric"),
        value=kwargs.pop("value", 1),
        status=EvaluationStatus.EVALUATED,
        severity=severity,
        **kwargs,
    )


def unevaluated(status):
    return EvaluationResult(
        metric="test.metric",
        value=None,
        status=status,
    )


@pytest.mark.parametrize("severity", tuple(Severity))
def test_single_severity(severity):
    summary = build_summary(
        (evaluated(severity),),
        available=True,
    )

    assert summary.severity is severity
    assert summary.quality is EvaluationQuality.GOOD
    assert summary.available is True


@pytest.mark.parametrize(
    "severities",
    (
        (Severity.NORMAL, Severity.LOW),
        (Severity.LOW, Severity.MEDIUM),
        (Severity.CRITICAL, Severity.NORMAL),
        (Severity.HIGH, Severity.MEDIUM),
        tuple(Severity),
    ),
)
def test_maximum_severity(severities):
    summary = build_summary(
        tuple(evaluated(item) for item in severities),
        available=True,
    )

    assert summary.severity is max(severities)


@pytest.mark.parametrize(
    "status",
    (
        EvaluationStatus.INVALID_DATA,
        EvaluationStatus.NO_RULE,
        EvaluationStatus.NOT_APPLICABLE,
        EvaluationStatus.PENDING,
    ),
)
def test_unevaluated_has_no_severity(status):
    summary = build_summary(
        (unevaluated(status),),
        available=True,
    )

    assert summary.severity is None
    assert summary.incidents == ()


@pytest.mark.parametrize("severity", tuple(Severity))
def test_partial_quality_preserves_severity(severity):
    summary = build_summary(
        (
            evaluated(severity),
            unevaluated(EvaluationStatus.INVALID_DATA),
        ),
        available=True,
    )

    assert summary.severity is severity
    assert summary.quality is EvaluationQuality.PARTIAL


@pytest.mark.parametrize(
    "status",
    (
        EvaluationStatus.INVALID_DATA,
        EvaluationStatus.NO_RULE,
        EvaluationStatus.NOT_APPLICABLE,
    ),
)
def test_insufficient_quality(status):
    summary = build_summary(
        (unevaluated(status),),
        available=True,
    )

    assert summary.quality is EvaluationQuality.INSUFFICIENT


def test_pending_quality():
    summary = build_summary(
        (unevaluated(EvaluationStatus.PENDING),),
        available=True,
    )

    assert summary.quality is EvaluationQuality.GOOD
    assert summary.severity is None


@pytest.mark.parametrize("available", (True, False))
def test_empty_summary(available):
    summary = build_summary(
        (),
        available=available,
    )

    assert summary.severity is None
    assert summary.quality is EvaluationQuality.INSUFFICIENT
    assert summary.available is available
    assert summary.incidents == ()


@pytest.mark.parametrize("available", (True, False))
def test_availability_is_independent(available):
    summary = build_summary(
        (evaluated(Severity.NORMAL),),
        available=available,
    )

    assert summary.available is available
    assert summary.severity is Severity.NORMAL


@pytest.mark.parametrize("available", (None, 0, 1, "true"))
def test_invalid_availability(available):
    with pytest.raises(TypeError):
        build_summary((), available=available)


@pytest.mark.parametrize("item", (None, 1, {}, "invalid"))
def test_invalid_summary_result(item):
    with pytest.raises(TypeError):
        build_summary((item,), available=True)


def test_normal_does_not_generate_incident():
    assert build_incidents(
        (evaluated(Severity.NORMAL),)
    ) == ()


@pytest.mark.parametrize(
    "severity",
    (
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ),
)
def test_abnormal_generates_incident(severity):
    incidents = build_incidents(
        (evaluated(severity),)
    )

    assert len(incidents) == 1
    assert incidents[0].severity is severity
    assert incidents[0].metric == "test.metric"


def test_explicit_incident_message():
    result = evaluated(
        Severity.HIGH,
        message="Missatge específic",
    )

    incident = build_incidents((result,))[0]

    assert incident.message == "Missatge específic"


@pytest.mark.parametrize("message", (None, "", " "))
def test_default_incident_message(message):
    result = evaluated(
        Severity.HIGH,
        message=message,
    )

    incident = build_incidents((result,))[0]

    assert incident.message == "test.metric: HIGH"


def test_incident_instance():
    result = evaluated(
        Severity.CRITICAL,
        instance="eth0",
    )

    incident = build_incidents((result,))[0]

    assert incident.instance == "eth0"
    assert incident.message == "test.metric[eth0]: CRITICAL"


def test_incident_order():
    results = (
        evaluated(Severity.LOW, metric="test.first"),
        evaluated(Severity.NORMAL, metric="test.second"),
        evaluated(Severity.CRITICAL, metric="test.third"),
        evaluated(Severity.HIGH, metric="test.fourth"),
    )

    incidents = build_incidents(results)

    assert tuple(item.metric for item in incidents) == (
        "test.first",
        "test.third",
        "test.fourth",
    )


def test_service_builder():
    results = (
        evaluated(Severity.NORMAL),
        evaluated(Severity.CRITICAL),
    )

    service = build_service_evaluation(
        "vpn",
        results,
        available=True,
    )

    assert isinstance(service, ServiceEvaluation)
    assert service.service == "vpn"
    assert service.results == results
    assert service.severity is Severity.CRITICAL
    assert service.quality is EvaluationQuality.GOOD
    assert service.available is True
    assert len(service.incidents) == 1


def test_service_builder_generator():
    results = tuple(
        evaluated(severity)
        for severity in Severity
    )

    service = build_service_evaluation(
        "vpn",
        (item for item in results),
        available=True,
    )

    assert service.results == results
    assert service.severity is Severity.CRITICAL
    assert len(service.incidents) == 4


def test_empty_service_builder():
    service = build_service_evaluation(
        "vpn",
        (),
        available=False,
    )

    assert service.results == ()
    assert service.severity is None
    assert service.quality is EvaluationQuality.INSUFFICIENT
    assert service.available is False
    assert service.incidents == ()
