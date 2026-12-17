"""Proves unitàries de les operacions d'agregació."""

import pytest

from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    EvaluationStatus,
    Severity,
)

from lgt_tic_supervisor.evaluation.summary import (
    aggregate_quality,
    aggregate_severity,
)


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        ([], None),
        ([None], None),
        ([None, None], None),
        ([Severity.NORMAL], Severity.NORMAL),
        ([Severity.NORMAL, Severity.NORMAL], Severity.NORMAL),
        ([Severity.NORMAL, Severity.LOW], Severity.LOW),
        ([Severity.LOW, Severity.MEDIUM], Severity.MEDIUM),
        ([Severity.MEDIUM, Severity.HIGH], Severity.HIGH),
        ([Severity.HIGH, Severity.CRITICAL], Severity.CRITICAL),
        ([Severity.CRITICAL, Severity.NORMAL], Severity.CRITICAL),
        ([Severity.NORMAL, None], Severity.NORMAL),
        ([None, Severity.HIGH], Severity.HIGH),
        (
            [
                Severity.NORMAL,
                Severity.CRITICAL,
                Severity.LOW,
                None,
                Severity.HIGH,
            ],
            Severity.CRITICAL,
        ),
    ],
)
def test_aggregate_severity(severities, expected):
    assert aggregate_severity(severities) is expected


def test_aggregate_severity_generator():
    severities = (severity for severity in Severity)

    assert aggregate_severity(severities) is Severity.CRITICAL


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        (
            [],
            EvaluationQuality.INSUFFICIENT,
        ),
        (
            [EvaluationStatus.EVALUATED],
            EvaluationQuality.GOOD,
        ),
        (
            [EvaluationStatus.INVALID_DATA],
            EvaluationQuality.INSUFFICIENT,
        ),
        (
            [EvaluationStatus.NO_RULE],
            EvaluationQuality.INSUFFICIENT,
        ),
        (
            [EvaluationStatus.NOT_APPLICABLE],
            EvaluationQuality.INSUFFICIENT,
        ),
        (
            [EvaluationStatus.PENDING],
            EvaluationQuality.GOOD,
        ),
        (
            [
                EvaluationStatus.EVALUATED,
                EvaluationStatus.INVALID_DATA,
            ],
            EvaluationQuality.PARTIAL,
        ),
        (
            [
                EvaluationStatus.EVALUATED,
                EvaluationStatus.NO_RULE,
            ],
            EvaluationQuality.GOOD,
        ),
        (
            [
                EvaluationStatus.EVALUATED,
                EvaluationStatus.NOT_APPLICABLE,
            ],
            EvaluationQuality.GOOD,
        ),
        (
            [
                EvaluationStatus.PENDING,
                EvaluationStatus.INVALID_DATA,
            ],
            EvaluationQuality.PARTIAL,
        ),
        (
            [
                EvaluationStatus.NO_RULE,
                EvaluationStatus.INVALID_DATA,
                EvaluationStatus.NOT_APPLICABLE,
            ],
            EvaluationQuality.INSUFFICIENT,
        ),
    ],
)
def test_aggregate_quality(statuses, expected):
    assert aggregate_quality(statuses) is expected


def test_aggregate_quality_generator():
    statuses = (status for status in EvaluationStatus)

    assert aggregate_quality(statuses) is EvaluationQuality.PARTIAL
