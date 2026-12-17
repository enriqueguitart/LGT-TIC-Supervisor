"""Proves unitàries del motor comú d'avaluació."""

import pytest

from lgt_tic_supervisor.evaluation.models import (
    DataStatus,
    EvaluationResult,
    EvaluationStatus,
    Severity,
)

from lgt_tic_supervisor.evaluation.rules import (
    DiscreteValue,
    EvaluationRule,
    RuleType,
    Threshold,
    parse_rules,
)

from lgt_tic_supervisor.evaluation.evaluator import Evaluator


# ============================================================
# REGLES DE REFERÈNCIA
# ============================================================


def upper_rule(**overrides):
    fields = {
        "rule_id": "cpu-usage",
        "metric": "cpu.usage",
        "rule_type": RuleType.UPPER,
        "thresholds": (
            Threshold(Severity.LOW, 70),
            Threshold(Severity.MEDIUM, 80),
            Threshold(Severity.HIGH, 90),
            Threshold(Severity.CRITICAL, 95),
        ),
    }

    fields.update(overrides)

    return EvaluationRule(**fields)


def lower_rule(**overrides):
    fields = {
        "rule_id": "storage-free",
        "metric": "storage.free",
        "rule_type": RuleType.LOWER,
        "thresholds": (
            Threshold(Severity.LOW, 20),
            Threshold(Severity.MEDIUM, 15),
            Threshold(Severity.HIGH, 10),
            Threshold(Severity.CRITICAL, 5),
        ),
    }

    fields.update(overrides)

    return EvaluationRule(**fields)


def discrete_rule(**overrides):
    fields = {
        "rule_id": "service-health",
        "metric": "service.healthy",
        "rule_type": RuleType.DISCRETE,
        "discrete_values": (
            DiscreteValue(True, Severity.NORMAL),
            DiscreteValue(False, Severity.CRITICAL),
        ),
    }

    fields.update(overrides)

    return EvaluationRule(**fields)


@pytest.fixture
def evaluator():
    return Evaluator(
        (
            upper_rule(),
            lower_rule(),
            discrete_rule(),
        )
    )


# ============================================================
# REGLES UPPER
# ============================================================


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (-10, Severity.NORMAL),
        (0, Severity.NORMAL),
        (69.99, Severity.NORMAL),
        (70, Severity.LOW),
        (70.01, Severity.LOW),
        (79.99, Severity.LOW),
        (80, Severity.MEDIUM),
        (80.01, Severity.MEDIUM),
        (89.99, Severity.MEDIUM),
        (90, Severity.HIGH),
        (90.01, Severity.HIGH),
        (94.99, Severity.HIGH),
        (95, Severity.CRITICAL),
        (95.01, Severity.CRITICAL),
        (100, Severity.CRITICAL),
        (10**400, Severity.CRITICAL),
    ],
)
def test_upper_thresholds(evaluator, value, expected):
    result = evaluator.evaluate(
        "cpu.usage",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected
    assert result.evaluated is True
    assert result.abnormal is (expected > Severity.NORMAL)


def test_upper_unordered_thresholds():
    evaluator = Evaluator(
        (
            upper_rule(
                thresholds=(
                    Threshold(Severity.CRITICAL, 95),
                    Threshold(Severity.LOW, 70),
                    Threshold(Severity.HIGH, 90),
                    Threshold(Severity.MEDIUM, 80),
                ),
            ),
        )
    )

    result = evaluator.evaluate("cpu.usage", 100)

    assert result.severity is Severity.CRITICAL


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (69, Severity.NORMAL),
        (70, Severity.LOW),
        (94, Severity.LOW),
        (95, Severity.CRITICAL),
    ],
)
def test_upper_missing_intermediate_levels(value, expected):
    evaluator = Evaluator(
        (
            upper_rule(
                thresholds=(
                    Threshold(Severity.LOW, 70),
                    Threshold(Severity.CRITICAL, 95),
                ),
            ),
        )
    )

    result = evaluator.evaluate("cpu.usage", value)

    assert result.severity is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (94, Severity.NORMAL),
        (95, Severity.CRITICAL),
        (96, Severity.CRITICAL),
    ],
)
def test_upper_single_threshold(value, expected):
    evaluator = Evaluator(
        (
            upper_rule(
                thresholds=(Threshold(Severity.CRITICAL, 95),),
            ),
        )
    )

    result = evaluator.evaluate("cpu.usage", value)

    assert result.severity is expected


# ============================================================
# REGLES LOWER
# ============================================================


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (100, Severity.NORMAL),
        (20.01, Severity.NORMAL),
        (20, Severity.LOW),
        (19.99, Severity.LOW),
        (15.01, Severity.LOW),
        (15, Severity.MEDIUM),
        (14.99, Severity.MEDIUM),
        (10.01, Severity.MEDIUM),
        (10, Severity.HIGH),
        (9.99, Severity.HIGH),
        (5.01, Severity.HIGH),
        (5, Severity.CRITICAL),
        (4.99, Severity.CRITICAL),
        (0, Severity.CRITICAL),
        (-10, Severity.CRITICAL),
        (-(10**400), Severity.CRITICAL),
    ],
)
def test_lower_thresholds(evaluator, value, expected):
    result = evaluator.evaluate(
        "storage.free",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected
    assert result.evaluated is True
    assert result.abnormal is (expected > Severity.NORMAL)


def test_lower_unordered_thresholds():
    evaluator = Evaluator(
        (
            lower_rule(
                thresholds=(
                    Threshold(Severity.CRITICAL, 5),
                    Threshold(Severity.LOW, 20),
                    Threshold(Severity.HIGH, 10),
                    Threshold(Severity.MEDIUM, 15),
                ),
            ),
        )
    )

    result = evaluator.evaluate("storage.free", 0)

    assert result.severity is Severity.CRITICAL


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (21, Severity.NORMAL),
        (20, Severity.LOW),
        (6, Severity.LOW),
        (5, Severity.CRITICAL),
    ],
)
def test_lower_missing_intermediate_levels(value, expected):
    evaluator = Evaluator(
        (
            lower_rule(
                thresholds=(
                    Threshold(Severity.LOW, 20),
                    Threshold(Severity.CRITICAL, 5),
                ),
            ),
        )
    )

    result = evaluator.evaluate("storage.free", value)

    assert result.severity is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1, Severity.NORMAL),
        (0, Severity.CRITICAL),
        (-1, Severity.CRITICAL),
    ],
)
def test_lower_single_threshold(value, expected):
    evaluator = Evaluator(
        (
            lower_rule(
                thresholds=(Threshold(Severity.CRITICAL, 0),),
            ),
        )
    )

    result = evaluator.evaluate("storage.free", value)

    assert result.severity is expected


# ============================================================
# REGLES DISCRETE
# ============================================================


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, Severity.NORMAL),
        (False, Severity.CRITICAL),
    ],
)
def test_discrete_boolean(evaluator, value, expected):
    result = evaluator.evaluate(
        "service.healthy",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("ONLINE", Severity.NORMAL),
        ("DEGRADED", Severity.HIGH),
        ("FAULTED", Severity.CRITICAL),
    ],
)
def test_discrete_string(value, expected):
    evaluator = Evaluator(
        (
            discrete_rule(
                discrete_values=(
                    DiscreteValue("ONLINE", Severity.NORMAL),
                    DiscreteValue("DEGRADED", Severity.HIGH),
                    DiscreteValue("FAULTED", Severity.CRITICAL),
                ),
            ),
        )
    )

    result = evaluator.evaluate(
        "service.healthy",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, Severity.NORMAL),
        (70, Severity.LOW),
        (130, Severity.MEDIUM),
        (1, Severity.CRITICAL),
    ],
)
def test_discrete_integer(value, expected):
    evaluator = Evaluator(
        (
            discrete_rule(
                discrete_values=(
                    DiscreteValue(0, Severity.NORMAL),
                    DiscreteValue(70, Severity.LOW),
                    DiscreteValue(130, Severity.MEDIUM),
                    DiscreteValue(1, Severity.CRITICAL),
                ),
            ),
        )
    )

    result = evaluator.evaluate(
        "service.healthy",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, Severity.NORMAL),
        (1, Severity.HIGH),
        (False, Severity.LOW),
        (0, Severity.CRITICAL),
        ("1", Severity.MEDIUM),
    ],
)
def test_discrete_strict_types(value, expected):
    evaluator = Evaluator(
        (
            discrete_rule(
                discrete_values=(
                    DiscreteValue(True, Severity.NORMAL),
                    DiscreteValue(1, Severity.HIGH),
                    DiscreteValue(False, Severity.LOW),
                    DiscreteValue(0, Severity.CRITICAL),
                    DiscreteValue("1", Severity.MEDIUM),
                ),
            ),
        )
    )

    result = evaluator.evaluate(
        "service.healthy",
        value,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        0,
        1,
        0.0,
        1.0,
        "true",
        "false",
        "",
        [],
        {},
        float("nan"),
        float("inf"),
    ],
)
def test_discrete_invalid_value(evaluator, value):
    result = evaluator.evaluate(
        "service.healthy",
        value,
    )

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None
    assert result.evaluated is False
    assert result.abnormal is False


def test_discrete_case_sensitive():
    evaluator = Evaluator(
        (
            discrete_rule(
                discrete_values=(DiscreteValue("ONLINE", Severity.NORMAL),),
            ),
        )
    )

    result = evaluator.evaluate(
        "service.healthy",
        "online",
    )

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None


# ============================================================
# VALORS NUMÈRICS INVÀLIDS
# ============================================================


@pytest.mark.parametrize(
    "metric",
    ["cpu.usage", "storage.free"],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "80",
        "",
        [],
        {},
        (),
        complex(80, 0),
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_numeric_invalid_value(evaluator, metric, value):
    result = evaluator.evaluate(metric, value)

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None
    assert result.evaluated is False
    assert result.abnormal is False


# ============================================================
# SELECCIÓ DE REGLES
# ============================================================


def test_general_rule_without_instance(evaluator):
    result = evaluator.evaluate("cpu.usage", 85)

    assert result.severity is Severity.MEDIUM


def test_general_rule_with_instance(evaluator):
    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.severity is Severity.MEDIUM
    assert result.instance == "node01"


@pytest.mark.parametrize("reverse", [False, True])
def test_specific_rule_has_priority(reverse):
    general = upper_rule()

    specific = upper_rule(
        rule_id="cpu-node01",
        instance="node01",
        thresholds=(Threshold(Severity.CRITICAL, 80),),
    )

    rules = (general, specific)

    if reverse:
        rules = rules[::-1]

    evaluator = Evaluator(rules)

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.severity is Severity.CRITICAL


def test_general_rule_fallback():
    evaluator = Evaluator(
        (
            upper_rule(),
            upper_rule(
                rule_id="cpu-node01",
                instance="node01",
                thresholds=(Threshold(Severity.CRITICAL, 80),),
            ),
        )
    )

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node02",
    )

    assert result.severity is Severity.MEDIUM


def test_specific_rule_without_general():
    evaluator = Evaluator((upper_rule(instance="node01"),))

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.severity is Severity.MEDIUM


@pytest.mark.parametrize("instance", [None, "node02"])
def test_specific_rule_does_not_match_other_instances(instance):
    evaluator = Evaluator((upper_rule(instance="node01"),))

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance=instance,
    )

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None


def test_multiple_specific_rules():
    evaluator = Evaluator(
        (
            upper_rule(
                rule_id="cpu-node01",
                instance="node01",
                thresholds=(Threshold(Severity.LOW, 80),),
            ),
            upper_rule(
                rule_id="cpu-node02",
                instance="node02",
                thresholds=(Threshold(Severity.CRITICAL, 80),),
            ),
        )
    )

    first = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    second = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node02",
    )

    assert first.severity is Severity.LOW
    assert second.severity is Severity.CRITICAL


def test_metric_matching_is_exact(evaluator):
    result = evaluator.evaluate("CPU.USAGE", 85)

    assert result.status is EvaluationStatus.NO_RULE


def test_instance_matching_is_exact():
    evaluator = Evaluator((upper_rule(instance="node01"),))

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="NODE01",
    )

    assert result.status is EvaluationStatus.NO_RULE


def test_specific_invalid_value_does_not_use_general_rule():
    evaluator = Evaluator(
        (
            upper_rule(),
            discrete_rule(
                rule_id="cpu-node01",
                metric="cpu.usage",
                instance="node01",
            ),
        )
    )

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None


# ============================================================
# REGLES DESACTIVADES
# ============================================================


def test_disabled_rule():
    evaluator = Evaluator((upper_rule(enabled=False),))

    result = evaluator.evaluate("cpu.usage", 100)

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None


def test_disabled_specific_rule_uses_general():
    evaluator = Evaluator(
        (
            upper_rule(),
            upper_rule(
                rule_id="cpu-node01",
                instance="node01",
                enabled=False,
                thresholds=(Threshold(Severity.CRITICAL, 80),),
            ),
        )
    )

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.severity is Severity.MEDIUM


def test_disabled_general_rule_with_active_specific():
    evaluator = Evaluator(
        (
            upper_rule(enabled=False),
            upper_rule(
                rule_id="cpu-node01",
                instance="node01",
            ),
        )
    )

    result = evaluator.evaluate(
        "cpu.usage",
        85,
        instance="node01",
    )

    assert result.severity is Severity.MEDIUM


def test_active_and_disabled_same_selector():
    evaluator = Evaluator(
        (
            upper_rule(),
            upper_rule(
                rule_id="disabled",
                enabled=False,
                thresholds=(Threshold(Severity.CRITICAL, 80),),
            ),
        )
    )

    result = evaluator.evaluate("cpu.usage", 85)

    assert result.severity is Severity.MEDIUM


# ============================================================
# DISPONIBILITAT
# ============================================================


@pytest.mark.parametrize(
    "data_status",
    [
        DataStatus.UNKNOWN,
        DataStatus.STALE,
        DataStatus.UNAVAILABLE,
    ],
)
@pytest.mark.parametrize(
    ("metric", "value"),
    [
        ("cpu.usage", 100),
        ("storage.free", 0),
        ("service.healthy", False),
    ],
)
def test_unavailable_data(
    evaluator,
    data_status,
    metric,
    value,
):
    result = evaluator.evaluate(
        metric,
        value,
        data_status=data_status,
    )

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None
    assert result.evaluated is False
    assert result.abnormal is False


def test_available_data(evaluator):
    result = evaluator.evaluate(
        "cpu.usage",
        100,
        data_status=DataStatus.AVAILABLE,
    )

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is Severity.CRITICAL


# ============================================================
# APLICABILITAT I PRIORITAT DELS ESTATS
# ============================================================


@pytest.mark.parametrize(
    "data_status",
    list(DataStatus),
)
@pytest.mark.parametrize(
    "metric",
    ["cpu.usage", "unknown.metric"],
)
def test_not_applicable_has_priority(
    evaluator,
    data_status,
    metric,
):
    result = evaluator.evaluate(
        metric,
        None,
        applicable=False,
        data_status=data_status,
    )

    assert result.status is EvaluationStatus.NOT_APPLICABLE
    assert result.severity is None
    assert result.evaluated is False
    assert result.abnormal is False


@pytest.mark.parametrize(
    "data_status",
    list(DataStatus),
)
def test_no_rule_precedes_data_validation(
    evaluator,
    data_status,
):
    result = evaluator.evaluate(
        "unknown.metric",
        None,
        data_status=data_status,
    )

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None


def test_disabled_rule_precedes_data_validation():
    evaluator = Evaluator((upper_rule(enabled=False),))

    result = evaluator.evaluate(
        "cpu.usage",
        None,
        data_status=DataStatus.UNAVAILABLE,
    )

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None


def test_unavailable_precedes_value_validation(evaluator):
    result = evaluator.evaluate(
        "cpu.usage",
        None,
        data_status=DataStatus.STALE,
    )

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.message == "Dada no disponible: stale"


def test_empty_evaluator():
    evaluator = Evaluator(())

    result = evaluator.evaluate("cpu.usage", 100)

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None


# ============================================================
# CONTRACTE DEL RESULTAT
# ============================================================


def test_result_type(evaluator):
    result = evaluator.evaluate("cpu.usage", 85)

    assert isinstance(result, EvaluationResult)


@pytest.mark.parametrize(
    ("metric", "value", "applicable", "status"),
    [
        ("cpu.usage", 85, True, EvaluationStatus.EVALUATED),
        ("cpu.usage", None, True, EvaluationStatus.INVALID_DATA),
        ("unknown", 85, True, EvaluationStatus.NO_RULE),
        ("cpu.usage", 85, False, EvaluationStatus.NOT_APPLICABLE),
    ],
)
def test_result_preserves_metadata(
    evaluator,
    metric,
    value,
    applicable,
    status,
):
    result = evaluator.evaluate(
        metric,
        value,
        instance="node01",
        unit="%",
        applicable=applicable,
    )

    assert result.metric == metric
    assert result.value == value
    assert result.instance == "node01"
    assert result.unit == "%"
    assert result.status is status


def test_result_without_optional_metadata(evaluator):
    result = evaluator.evaluate("cpu.usage", 50)

    assert result.instance is None
    assert result.unit is None
    assert result.message is None


def test_result_preserves_original_value(evaluator):
    value = {"cpu": 85}

    result = evaluator.evaluate("cpu.usage", value)

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.value is value
    assert value == {"cpu": 85}


def test_result_rule_description():
    evaluator = Evaluator((upper_rule(description="Ús de CPU"),))

    result = evaluator.evaluate("cpu.usage", 85)

    assert result.message == "Ús de CPU"


def test_invalid_result_does_not_use_rule_description():
    evaluator = Evaluator((upper_rule(description="Ús de CPU"),))

    result = evaluator.evaluate("cpu.usage", None)

    assert result.message == "Valor absent"


# ============================================================
# VALIDACIÓ DEL CONTRACTE D'ENTRADA
# ============================================================


@pytest.mark.parametrize(
    "metric",
    [None, "", " ", 1, True, []],
)
def test_invalid_metric(evaluator, metric):
    with pytest.raises(ValueError):
        evaluator.evaluate(metric, 85)


@pytest.mark.parametrize(
    "instance",
    ["", " ", 1, True, []],
)
def test_invalid_instance(evaluator, instance):
    with pytest.raises(ValueError):
        evaluator.evaluate(
            "cpu.usage",
            85,
            instance=instance,
        )


@pytest.mark.parametrize("unit", [1, True, [], {}])
def test_invalid_unit(evaluator, unit):
    with pytest.raises(TypeError):
        evaluator.evaluate(
            "cpu.usage",
            85,
            unit=unit,
        )


@pytest.mark.parametrize(
    "data_status",
    [None, "available", "stale", 1, True],
)
def test_invalid_data_status(evaluator, data_status):
    with pytest.raises(TypeError):
        evaluator.evaluate(
            "cpu.usage",
            85,
            data_status=data_status,
        )


@pytest.mark.parametrize(
    "applicable",
    [None, 0, 1, "true", []],
)
def test_invalid_applicable(evaluator, applicable):
    with pytest.raises(TypeError):
        evaluator.evaluate(
            "cpu.usage",
            85,
            applicable=applicable,
        )


# ============================================================
# VALIDACIÓ DE CONFIGURACIÓ DEL MOTOR
# ============================================================


def test_evaluator_duplicate_rule_identifier():
    with pytest.raises(ValueError):
        Evaluator(
            (
                upper_rule(),
                upper_rule(metric="memory.usage"),
            )
        )


def test_evaluator_duplicate_general_selector():
    with pytest.raises(ValueError):
        Evaluator(
            (
                upper_rule(),
                upper_rule(rule_id="other"),
            )
        )


def test_evaluator_duplicate_specific_selector():
    with pytest.raises(ValueError):
        Evaluator(
            (
                upper_rule(instance="node01"),
                upper_rule(
                    rule_id="other",
                    instance="node01",
                ),
            )
        )


def test_evaluator_invalid_rule_collection():
    with pytest.raises(TypeError):
        Evaluator([])


def test_evaluator_invalid_rule():
    with pytest.raises(TypeError):
        Evaluator((None,))


# ============================================================
# INTEGRACIÓ AMB EL MODEL DE REGLES
# ============================================================


def test_evaluator_from_parsed_rules():
    rules = parse_rules(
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
            {
                "rule_id": "service-health",
                "metric": "service.healthy",
                "type": "discrete",
                "values": [
                    {"value": True, "severity": "normal"},
                    {"value": False, "severity": "critical"},
                    {"value": 1, "severity": "high"},
                ],
            },
        ]
    )

    evaluator = Evaluator(rules)

    assert evaluator.evaluate("cpu.usage", 85).severity is Severity.MEDIUM

    assert evaluator.evaluate("service.healthy", True).severity is Severity.NORMAL

    assert evaluator.evaluate("service.healthy", False).severity is Severity.CRITICAL

    assert evaluator.evaluate("service.healthy", 1).severity is Severity.HIGH


# ============================================================
# INDEPENDÈNCIA I ABSÈNCIA D'ESTAT TEMPORAL
# ============================================================


def test_evaluator_has_no_temporal_state(evaluator):
    for value, expected in (
        (100, Severity.CRITICAL),
        (50, Severity.NORMAL),
        (85, Severity.MEDIUM),
        (50, Severity.NORMAL),
    ):
        result = evaluator.evaluate("cpu.usage", value)

        assert result.severity is expected


def test_evaluator_recovers_after_invalid_data(evaluator):
    first = evaluator.evaluate("cpu.usage", None)
    second = evaluator.evaluate("cpu.usage", 50)

    assert first.status is EvaluationStatus.INVALID_DATA
    assert second.status is EvaluationStatus.EVALUATED
    assert second.severity is Severity.NORMAL


def test_evaluator_independent_instances(evaluator):
    first = evaluator.evaluate(
        "cpu.usage",
        100,
        instance="node01",
    )

    second = evaluator.evaluate(
        "cpu.usage",
        50,
        instance="node02",
    )

    assert first.severity is Severity.CRITICAL
    assert second.severity is Severity.NORMAL


def test_evaluators_independent_rule_sets():
    first = Evaluator(
        (
            upper_rule(
                thresholds=(Threshold(Severity.LOW, 80),),
            ),
        )
    )

    second = Evaluator(
        (
            upper_rule(
                thresholds=(Threshold(Severity.CRITICAL, 80),),
            ),
        )
    )

    assert first.evaluate("cpu.usage", 85).severity is Severity.LOW

    assert second.evaluate("cpu.usage", 85).severity is Severity.CRITICAL


def test_repeated_evaluation_is_deterministic(evaluator):
    first = evaluator.evaluate("cpu.usage", 85)
    second = evaluator.evaluate("cpu.usage", 85)

    assert first == second
