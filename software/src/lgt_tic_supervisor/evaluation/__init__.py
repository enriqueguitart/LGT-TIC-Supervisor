"""Interfície pública del sistema comú d'avaluació."""

from lgt_tic_supervisor.evaluation.models import (
    DataStatus,
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    EvaluationSummary,
    Incident,
    Severity,
)

from lgt_tic_supervisor.evaluation.rules import (
    DiscreteValue,
    EvaluationRule,
    RuleType,
    Threshold,
    parse_rule,
    parse_rules,
    parse_severity,
    validate_rule,
    validate_rules,
)

from lgt_tic_supervisor.evaluation.evaluator import (
    Evaluator,
)

from lgt_tic_supervisor.evaluation.summary import (
    aggregate_quality,
    aggregate_severity,
)


__all__ = [
    # Models
    "DataStatus",
    "EvaluationQuality",
    "EvaluationResult",
    "EvaluationStatus",
    "EvaluationSummary",
    "Incident",
    "Severity",
    # Regles
    "DiscreteValue",
    "EvaluationRule",
    "RuleType",
    "Threshold",
    "parse_rule",
    "parse_rules",
    "parse_severity",
    "validate_rule",
    "validate_rules",
    # Motor
    "Evaluator",
    # Agregació
    "aggregate_quality",
    "aggregate_severity",
]
