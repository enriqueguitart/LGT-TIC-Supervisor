"""Interfície pública del sistema comú d'avaluació."""

from lgt_tic_supervisor.evaluation.models import (
    DataStatus,
    EvaluationQuality,
    EvaluationResult,
    EvaluationStatus,
    EvaluationSummary,
    Incident,
    Severity,
    ServiceEvaluation,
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
    build_incidents,
    build_summary,
    build_service_evaluation,
)


from lgt_tic_supervisor.evaluation.temporal import (
    calculate_age_hours,
    parse_timestamp,
)


__all__ = [
    # Tractament temporal
    "calculate_age_hours",
    "parse_timestamp",
    # Models
    "DataStatus",
    "EvaluationQuality",
    "EvaluationResult",
    "EvaluationStatus",
    "EvaluationSummary",
    "Incident",
    "Severity",
    "ServiceEvaluation",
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
    "build_incidents",
    "build_summary",
    "build_service_evaluation",
]
