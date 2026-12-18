"""Proves del model comú d'avaluació de serveis."""

from dataclasses import FrozenInstanceError

import pytest

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    EvaluationSummary,
    Incident,
    ServiceEvaluation,
    Severity,
)


@pytest.fixture
def result():
    return EvaluationResult(
        metric="vpn.nodes.active",
        value=0,
        status=EvaluationStatus.EVALUATED,
        severity=Severity.CRITICAL,
    )


@pytest.fixture
def summary():
    return EvaluationSummary(
        severity=Severity.CRITICAL,
        quality=EvaluationQuality.GOOD,
        available=True,
        incidents=(
            Incident(
                severity=Severity.CRITICAL,
                message="VPN sense nodes actius",
                metric="vpn.nodes.active",
            ),
        ),
    )


@pytest.fixture
def service(result, summary):
    return ServiceEvaluation(
        service="vpn",
        results=(result,),
        summary=summary,
    )


def test_service_construction(service, result, summary):
    assert service.service == "vpn"
    assert service.results == (result,)
    assert service.summary is summary


def test_service_severity(service):
    assert service.severity is Severity.CRITICAL


def test_service_quality(service):
    assert service.quality is EvaluationQuality.GOOD


def test_service_availability(service):
    assert service.available is True


def test_service_incidents(service, summary):
    assert service.incidents is summary.incidents


@pytest.mark.parametrize(
    "field",
    ("service", "results", "summary"),
)
def test_service_immutability(service, field):
    with pytest.raises(FrozenInstanceError):
        setattr(service, field, None)


@pytest.mark.parametrize("name", ("", " ", "\t"))
def test_empty_service_name(name, summary):
    with pytest.raises(ValueError):
        ServiceEvaluation(
            service=name,
            results=(),
            summary=summary,
        )


@pytest.mark.parametrize("name", (None, 1, True, []))
def test_invalid_service_name(name, summary):
    with pytest.raises(TypeError):
        ServiceEvaluation(
            service=name,
            results=(),
            summary=summary,
        )


@pytest.mark.parametrize("results", ([], None, {}, ""))
def test_invalid_results_container(results, summary):
    with pytest.raises(TypeError):
        ServiceEvaluation(
            service="vpn",
            results=results,
            summary=summary,
        )


@pytest.mark.parametrize(
    "item",
    (None, 1, "invalid", {}),
)
def test_invalid_result_item(item, summary):
    with pytest.raises(TypeError):
        ServiceEvaluation(
            service="vpn",
            results=(item,),
            summary=summary,
        )


@pytest.mark.parametrize("summary", (None, {}, 1))
def test_invalid_summary(summary):
    with pytest.raises(TypeError):
        ServiceEvaluation(
            service="vpn",
            results=(),
            summary=summary,
        )


def test_empty_service():
    summary = EvaluationSummary(
        severity=None,
        quality=EvaluationQuality.INSUFFICIENT,
        available=False,
        incidents=(),
    )

    service = ServiceEvaluation(
        service="vpn",
        results=(),
        summary=summary,
    )

    assert service.results == ()
    assert service.severity is None
    assert service.quality is EvaluationQuality.INSUFFICIENT
    assert service.available is False
    assert service.incidents == ()
