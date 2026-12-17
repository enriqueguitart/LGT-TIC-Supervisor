"""Proves unitàries dels models comuns d'avaluació."""

import json

import pytest

from lgt_tic_supervisor.evaluation.models import (
    DataStatus,
    EvaluationQuality,
    EvaluationStatus,
    Severity,
    EvaluationResult,
    EvaluationSummary,
    Incident,
)


def test_severity_values():
    assert [(item.name, item.value) for item in Severity] == [
        ("NORMAL", 0),
        ("LOW", 1),
        ("MEDIUM", 2),
        ("HIGH", 3),
        ("CRITICAL", 4),
    ]


def test_severity_order():
    assert (
        Severity.NORMAL
        < Severity.LOW
        < Severity.MEDIUM
        < Severity.HIGH
        < Severity.CRITICAL
    )


def test_severity_maximum():
    assert (
        max(
            Severity.NORMAL,
            Severity.HIGH,
            Severity.LOW,
        )
        == Severity.HIGH
    )


@pytest.mark.parametrize("severity", list(Severity))
def test_severity_json(severity):
    assert json.loads(json.dumps(severity)) == severity.value


@pytest.mark.parametrize("severity", list(Severity))
def test_severity_conversion(severity):
    assert Severity(severity.value) is severity
    assert Severity[severity.name] is severity


@pytest.mark.parametrize("value", [-1, 5, 10])
def test_invalid_severity(value):
    with pytest.raises(ValueError):
        Severity(value)


def test_quality_values():
    assert [(item.name, item.value) for item in EvaluationQuality] == [
        ("GOOD", 0),
        ("PARTIAL", 1),
        ("INSUFFICIENT", 2),
    ]


def test_quality_order():
    assert (
        EvaluationQuality.GOOD
        < EvaluationQuality.PARTIAL
        < EvaluationQuality.INSUFFICIENT
    )


@pytest.mark.parametrize("quality", list(EvaluationQuality))
def test_quality_json(quality):
    assert json.loads(json.dumps(quality)) == quality.value


def test_evaluation_status_values():
    assert {item.value for item in EvaluationStatus} == {
        "evaluated",
        "no_rule",
        "invalid_data",
        "pending",
        "not_applicable",
    }


def test_data_status_values():
    assert {item.value for item in DataStatus} == {
        "unknown",
        "available",
        "stale",
        "unavailable",
    }


def test_unknown_severity_json():
    assert json.dumps({"estat": None}) == '{"estat": null}'


@pytest.mark.parametrize("severity", list(Severity))
def test_evaluation_result_evaluated(severity):
    result = EvaluationResult(
        metric="cpu.usage",
        value=45.0,
        status=EvaluationStatus.EVALUATED,
        severity=severity,
    )

    assert result.evaluated is True
    assert result.abnormal is (severity > Severity.NORMAL)


@pytest.mark.parametrize(
    "status",
    [
        EvaluationStatus.NO_RULE,
        EvaluationStatus.INVALID_DATA,
        EvaluationStatus.PENDING,
        EvaluationStatus.NOT_APPLICABLE,
    ],
)
def test_evaluation_result_not_evaluated(status):
    result = EvaluationResult(
        metric="cpu.usage",
        value=None,
        status=status,
    )

    assert result.evaluated is False
    assert result.abnormal is False
    assert result.severity is None


def test_evaluation_result_instance():
    result = EvaluationResult(
        metric="storage.usage",
        instance="hddpool",
        value=85.0,
        unit="%",
        status=EvaluationStatus.EVALUATED,
        severity=Severity.MEDIUM,
    )

    assert result.metric == "storage.usage"
    assert result.instance == "hddpool"
    assert result.value == 85.0
    assert result.unit == "%"


@pytest.mark.parametrize(
    "severity",
    [
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ],
)
def test_incident_severity(severity):
    incident = Incident(
        severity=severity,
        message="Anomalia detectada",
    )

    assert incident.to_dict() == {
        "nivell": severity.value,
        "missatge": "Anomalia detectada",
    }


def test_incident_normal_rejected():
    with pytest.raises(ValueError):
        Incident(
            severity=Severity.NORMAL,
            message="Sense anomalies",
        )


def test_incident_invalid_severity():
    with pytest.raises(TypeError):
        Incident(
            severity="vermell",
            message="Anomalia",
        )


def test_incident_with_instance():
    incident = Incident(
        severity=Severity.HIGH,
        message="Ocupació elevada",
        metric="storage.usage",
        instance="hddpool",
    )

    assert incident.to_dict() == {
        "nivell": 3,
        "missatge": "Ocupació elevada",
        "metrica": "storage.usage",
        "instancia": "hddpool",
    }


def test_evaluation_summary_normal():
    summary = EvaluationSummary(
        severity=Severity.NORMAL,
        quality=EvaluationQuality.GOOD,
        available=True,
    )

    assert summary.severity is Severity.NORMAL
    assert summary.quality is EvaluationQuality.GOOD
    assert summary.available is True
    assert summary.incidents == ()


def test_evaluation_summary_unavailable():
    summary = EvaluationSummary(
        severity=None,
        quality=EvaluationQuality.INSUFFICIENT,
        available=False,
    )

    assert summary.severity is None
    assert summary.available is False


def test_evaluation_summary_with_incidents():
    incident = Incident(
        severity=Severity.HIGH,
        message="Anomalia detectada",
    )

    summary = EvaluationSummary(
        severity=Severity.HIGH,
        quality=EvaluationQuality.PARTIAL,
        available=True,
        incidents=(incident,),
    )

    assert summary.severity is Severity.HIGH
    assert summary.quality is EvaluationQuality.PARTIAL
    assert summary.incidents == (incident,)


def test_evaluated_result_requires_severity():
    with pytest.raises(ValueError):
        EvaluationResult(
            metric="cpu.usage",
            value=45.0,
            status=EvaluationStatus.EVALUATED,
        )


@pytest.mark.parametrize(
    "status",
    [
        EvaluationStatus.NO_RULE,
        EvaluationStatus.NOT_APPLICABLE,
    ],
)
def test_not_applicable_severity_rejected(status):
    with pytest.raises(ValueError):
        EvaluationResult(
            metric="cpu.usage",
            value=45.0,
            status=status,
            severity=Severity.NORMAL,
        )


@pytest.mark.parametrize(
    "status",
    [
        EvaluationStatus.INVALID_DATA,
        EvaluationStatus.PENDING,
    ],
)
def test_previous_severity_allowed(status):
    result = EvaluationResult(
        metric="cpu.usage",
        value=None,
        status=status,
        severity=Severity.HIGH,
    )

    assert result.severity is Severity.HIGH
    assert result.evaluated is False
    assert result.abnormal is False


def test_evaluation_result_invalid_status():
    with pytest.raises(TypeError):
        EvaluationResult(
            metric="cpu.usage",
            value=45.0,
            status="evaluated",
            severity=Severity.NORMAL,
        )


@pytest.mark.parametrize("severity", [0, 3, "vermell", True])
def test_evaluation_result_invalid_severity(severity):
    with pytest.raises(TypeError):
        EvaluationResult(
            metric="cpu.usage",
            value=45.0,
            status=EvaluationStatus.EVALUATED,
            severity=severity,
        )
