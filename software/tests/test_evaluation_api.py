"""Proves de la interfície pública del paquet d'avaluació."""

import pytest

from lgt_tic_supervisor import evaluation

from lgt_tic_supervisor.evaluation import (
    evaluator,
    models,
    rules,
    summary,
    temporal,
)


PUBLIC_API = {
    # Tractament temporal
    "calculate_age_hours": temporal.calculate_age_hours,
    "parse_timestamp": temporal.parse_timestamp,
    # Models
    "DataStatus": models.DataStatus,
    "EvaluationQuality": models.EvaluationQuality,
    "EvaluationResult": models.EvaluationResult,
    "EvaluationStatus": models.EvaluationStatus,
    "EvaluationSummary": models.EvaluationSummary,
    "Incident": models.Incident,
    "Severity": models.Severity,
    # Regles
    "DiscreteValue": rules.DiscreteValue,
    "EvaluationRule": rules.EvaluationRule,
    "RuleType": rules.RuleType,
    "Threshold": rules.Threshold,
    "parse_rule": rules.parse_rule,
    "parse_rules": rules.parse_rules,
    "parse_severity": rules.parse_severity,
    "validate_rule": rules.validate_rule,
    "validate_rules": rules.validate_rules,
    # Motor
    "Evaluator": evaluator.Evaluator,
    # Agregació
    "aggregate_quality": summary.aggregate_quality,
    "aggregate_severity": summary.aggregate_severity,
    "ServiceEvaluation": models.ServiceEvaluation,
    "build_incidents": summary.build_incidents,
    "build_summary": summary.build_summary,
    "build_service_evaluation": summary.build_service_evaluation,
}


def test_public_api_exports():
    """Comprova el conjunt complet d'exportacions."""

    assert set(evaluation.__all__) == set(PUBLIC_API)


def test_public_api_without_duplicates():
    """Comprova que no hi ha exportacions duplicades."""

    assert len(evaluation.__all__) == len(set(evaluation.__all__))


@pytest.mark.parametrize(
    ("name", "expected"),
    list(PUBLIC_API.items()),
)
def test_public_api_component_identity(name, expected):
    """Comprova la identitat dels components exportats."""

    assert getattr(evaluation, name) is expected


def test_public_api_integration():
    """Valida el motor utilitzant només la interfície pública."""

    configured_rules = evaluation.parse_rules(
        [
            {
                "rule_id": "cpu-usage",
                "metric": "cpu.usage",
                "type": "upper",
                "thresholds": {
                    "low": 70,
                    "medium": 80,
                    "high": 90,
                    "critical": 95,
                },
            },
        ]
    )

    engine = evaluation.Evaluator(configured_rules)

    result = engine.evaluate(
        "cpu.usage",
        85,
        instance="node01",
        unit="%",
    )

    assert isinstance(
        result,
        evaluation.EvaluationResult,
    )

    assert result.status is evaluation.EvaluationStatus.EVALUATED
    assert result.severity is evaluation.Severity.MEDIUM
    assert result.abnormal is True

    assert (
        evaluation.aggregate_severity([result.severity]) is evaluation.Severity.MEDIUM
    )

    assert (
        evaluation.aggregate_quality([result.status])
        is evaluation.EvaluationQuality.GOOD
    )
