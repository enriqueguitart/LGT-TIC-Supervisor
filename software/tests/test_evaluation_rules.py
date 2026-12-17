"""Proves unitàries del model comú de regles d'avaluació."""

from dataclasses import FrozenInstanceError

import pytest

from lgt_tic_supervisor.evaluation.models import Severity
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


def numeric_rule(**overrides):
    """Construeix una regla numèrica de referència."""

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


def discrete_rule(**overrides):
    """Construeix una regla discreta de referència."""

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


def raw_numeric_rule(**overrides):
    """Genera una configuració numèrica de referència."""

    data = {
        "rule_id": "cpu-usage",
        "metric": "cpu.usage",
        "type": "upper",
        "thresholds": {
            "low": 70,
            "medium": 80,
            "high": 90,
            "critical": 95,
        },
    }

    data.update(overrides)

    return data


# ============================================================
# TIPUS DE REGLES
# ============================================================


@pytest.mark.parametrize(
    ("rule_type", "value"),
    [
        (RuleType.UPPER, "upper"),
        (RuleType.LOWER, "lower"),
        (RuleType.DISCRETE, "discrete"),
    ],
)
def test_rule_type_values(rule_type, value):
    assert rule_type.value == value


# ============================================================
# LLINDARS
# ============================================================


@pytest.mark.parametrize(
    "severity",
    [
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ],
)
def test_threshold_valid_severity(severity):
    threshold = Threshold(severity, 80)

    assert threshold.severity is severity
    assert threshold.value == 80


@pytest.mark.parametrize(
    "value",
    [0, -10, 10, 0.0, -2.5, 85.5, 10**400],
)
def test_threshold_valid_numeric_value(value):
    threshold = Threshold(Severity.LOW, value)

    assert threshold.value == value


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        None,
        "80",
        float("nan"),
        float("inf"),
        float("-inf"),
        [],
        {},
    ],
)
def test_threshold_invalid_value(value):
    with pytest.raises(ValueError):
        Threshold(Severity.LOW, value)


def test_threshold_rejects_normal():
    with pytest.raises(ValueError):
        Threshold(Severity.NORMAL, 0)


@pytest.mark.parametrize("severity", [1, "LOW", None, True])
def test_threshold_invalid_severity(severity):
    with pytest.raises(TypeError):
        Threshold(severity, 80)


def test_threshold_immutable():
    threshold = Threshold(Severity.LOW, 80)

    with pytest.raises(FrozenInstanceError):
        threshold.value = 90


# ============================================================
# VALORS DISCRETS
# ============================================================


@pytest.mark.parametrize(
    "value",
    [True, False, 0, 1, -1, "ONLINE", "running", ""],
)
def test_discrete_value_valid(value):
    item = DiscreteValue(value, Severity.NORMAL)

    assert item.matches(value)


@pytest.mark.parametrize(
    "value",
    [None, 1.0, [], {}, float("nan")],
)
def test_discrete_value_invalid(value):
    with pytest.raises(TypeError):
        DiscreteValue(value, Severity.NORMAL)


@pytest.mark.parametrize("severity", [0, "NORMAL", None])
def test_discrete_invalid_severity(severity):
    with pytest.raises(TypeError):
        DiscreteValue("ONLINE", severity)


@pytest.mark.parametrize(
    ("configured", "received", "expected"),
    [
        (True, True, True),
        (True, 1, False),
        (False, 0, False),
        (1, True, False),
        (0, False, False),
        (1, 1.0, False),
        (1, "1", False),
        ("1", 1, False),
        ("ONLINE", "online", False),
        ("ONLINE", "ONLINE", True),
        ("ONLINE", None, False),
    ],
)
def test_discrete_strict_comparison(
    configured,
    received,
    expected,
):
    item = DiscreteValue(configured, Severity.NORMAL)

    assert item.matches(received) is expected


def test_discrete_value_immutable():
    item = DiscreteValue(True, Severity.NORMAL)

    with pytest.raises(FrozenInstanceError):
        item.value = False


# ============================================================
# REGLES NUMÈRIQUES
# ============================================================


def test_upper_rule_valid():
    rule = numeric_rule()

    assert rule.rule_type is RuleType.UPPER
    assert len(rule.thresholds) == 4

    validate_rule(rule)


def test_lower_rule_valid():
    rule = numeric_rule(
        rule_type=RuleType.LOWER,
        thresholds=(
            Threshold(Severity.LOW, 20),
            Threshold(Severity.MEDIUM, 15),
            Threshold(Severity.HIGH, 10),
            Threshold(Severity.CRITICAL, 5),
        ),
    )

    validate_rule(rule)


@pytest.mark.parametrize(
    "rule_type",
    [RuleType.UPPER, RuleType.LOWER],
)
def test_numeric_rule_single_threshold(rule_type):
    rule = numeric_rule(
        rule_type=rule_type,
        thresholds=(Threshold(Severity.CRITICAL, 10),),
    )

    validate_rule(rule)


def test_numeric_rule_missing_intermediate_levels():
    rule = numeric_rule(
        thresholds=(
            Threshold(Severity.LOW, 70),
            Threshold(Severity.CRITICAL, 95),
        ),
    )

    validate_rule(rule)


def test_numeric_rule_unordered_thresholds():
    rule = numeric_rule(
        thresholds=(
            Threshold(Severity.CRITICAL, 95),
            Threshold(Severity.LOW, 70),
            Threshold(Severity.HIGH, 90),
        ),
    )

    validate_rule(rule)


@pytest.mark.parametrize(
    ("rule_type", "first", "second"),
    [
        (RuleType.UPPER, 80, 70),
        (RuleType.UPPER, 80, 80),
        (RuleType.LOWER, 10, 20),
        (RuleType.LOWER, 10, 10),
    ],
)
def test_numeric_rule_incoherent_thresholds(
    rule_type,
    first,
    second,
):
    with pytest.raises(ValueError):
        numeric_rule(
            rule_type=rule_type,
            thresholds=(
                Threshold(Severity.LOW, first),
                Threshold(Severity.HIGH, second),
            ),
        )


def test_numeric_rule_duplicate_severity():
    with pytest.raises(ValueError):
        numeric_rule(
            thresholds=(
                Threshold(Severity.LOW, 70),
                Threshold(Severity.LOW, 80),
            ),
        )


def test_numeric_rule_without_thresholds():
    with pytest.raises(ValueError):
        numeric_rule(thresholds=())


def test_numeric_rule_with_discrete_values():
    with pytest.raises(ValueError):
        numeric_rule(
            discrete_values=(DiscreteValue(True, Severity.NORMAL),),
        )


def test_numeric_rule_invalid_threshold_object():
    with pytest.raises(TypeError):
        numeric_rule(thresholds=(80,))


# ============================================================
# REGLES DISCRETES
# ============================================================


def test_discrete_rule_valid():
    rule = discrete_rule()

    assert rule.rule_type is RuleType.DISCRETE
    assert len(rule.discrete_values) == 2

    validate_rule(rule)


def test_discrete_rule_without_values():
    with pytest.raises(ValueError):
        discrete_rule(discrete_values=())


def test_discrete_rule_with_thresholds():
    with pytest.raises(ValueError):
        discrete_rule(
            thresholds=(Threshold(Severity.LOW, 80),),
        )


def test_discrete_rule_duplicate_value():
    with pytest.raises(ValueError):
        discrete_rule(
            discrete_values=(
                DiscreteValue("ONLINE", Severity.NORMAL),
                DiscreteValue("ONLINE", Severity.HIGH),
            ),
        )


def test_discrete_rule_distinguishes_bool_and_int():
    rule = discrete_rule(
        discrete_values=(
            DiscreteValue(True, Severity.NORMAL),
            DiscreteValue(1, Severity.HIGH),
            DiscreteValue(False, Severity.LOW),
            DiscreteValue(0, Severity.CRITICAL),
        ),
    )

    assert len(rule.discrete_values) == 4

    validate_rule(rule)


def test_discrete_rule_invalid_value_object():
    with pytest.raises(TypeError):
        discrete_rule(discrete_values=("ONLINE",))


# ============================================================
# VALIDACIÓ GENERAL DE REGLES
# ============================================================


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("rule_id", ""),
        ("rule_id", " "),
        ("rule_id", None),
        ("metric", ""),
        ("metric", " "),
        ("metric", 1),
        ("instance", ""),
        ("instance", " "),
        ("instance", 1),
    ],
)
def test_rule_invalid_identifier(field, value):
    with pytest.raises(ValueError):
        numeric_rule(**{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("rule_type", "upper"),
        ("rule_type", None),
        ("enabled", 1),
        ("enabled", "true"),
        ("description", None),
        ("thresholds", []),
        ("discrete_values", []),
    ],
)
def test_rule_invalid_field_type(field, value):
    with pytest.raises(TypeError):
        numeric_rule(**{field: value})


def test_rule_specific_instance():
    rule = numeric_rule(instance="node01")

    assert rule.instance == "node01"


def test_rule_disabled():
    rule = numeric_rule(enabled=False)

    assert rule.enabled is False


def test_disabled_rule_still_validated():
    with pytest.raises(ValueError):
        numeric_rule(
            enabled=False,
            thresholds=(),
        )


def test_rule_immutable():
    rule = numeric_rule()

    with pytest.raises(FrozenInstanceError):
        rule.enabled = False


# ============================================================
# CONJUNTS DE REGLES
# ============================================================


def test_validate_empty_rules():
    validate_rules(())


def test_validate_single_rule():
    validate_rules((numeric_rule(),))


def test_validate_rules_duplicate_identifier():
    first = numeric_rule()

    second = numeric_rule(
        metric="memory.usage",
    )

    with pytest.raises(ValueError):
        validate_rules((first, second))


def test_validate_rules_duplicate_selector():
    first = numeric_rule()

    second = numeric_rule(
        rule_id="another-rule",
    )

    with pytest.raises(ValueError):
        validate_rules((first, second))


def test_validate_rules_general_and_specific():
    general = numeric_rule()

    specific = numeric_rule(
        rule_id="cpu-node01",
        instance="node01",
    )

    validate_rules((general, specific))


def test_validate_rules_different_instances():
    first = numeric_rule(
        rule_id="cpu-node01",
        instance="node01",
    )

    second = numeric_rule(
        rule_id="cpu-node02",
        instance="node02",
    )

    validate_rules((first, second))


def test_validate_rules_same_specific_selector():
    first = numeric_rule(
        rule_id="cpu-node01",
        instance="node01",
    )

    second = numeric_rule(
        rule_id="cpu-node01-other",
        instance="node01",
    )

    with pytest.raises(ValueError):
        validate_rules((first, second))


def test_validate_rules_disabled_selector():
    active = numeric_rule()

    disabled = numeric_rule(
        rule_id="disabled-rule",
        enabled=False,
    )

    validate_rules((active, disabled))


def test_validate_rules_disabled_duplicate_identifier():
    active = numeric_rule()

    disabled = numeric_rule(enabled=False)

    with pytest.raises(ValueError):
        validate_rules((active, disabled))


def test_validate_rules_invalid_collection():
    with pytest.raises(TypeError):
        validate_rules([])


def test_validate_rules_invalid_object():
    with pytest.raises(TypeError):
        validate_rules((None,))


# ============================================================
# INTERPRETACIÓ DE SEVERITATS
# ============================================================


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("normal", Severity.NORMAL),
        ("low", Severity.LOW),
        ("medium", Severity.MEDIUM),
        ("high", Severity.HIGH),
        ("critical", Severity.CRITICAL),
        (" LOW ", Severity.LOW),
        ("Critical", Severity.CRITICAL),
    ],
)
def test_parse_severity_valid(value, expected):
    assert parse_severity(value) is expected


@pytest.mark.parametrize(
    "value",
    ["", "unknown", "warning", "verd", "1"],
)
def test_parse_severity_unknown(value):
    with pytest.raises(ValueError):
        parse_severity(value)


@pytest.mark.parametrize("value", [None, 1, True])
def test_parse_severity_invalid_type(value):
    with pytest.raises(TypeError):
        parse_severity(value)


# ============================================================
# INTERPRETACIÓ DE REGLES
# ============================================================


def test_parse_upper_rule():
    rule = parse_rule(raw_numeric_rule())

    assert rule.rule_id == "cpu-usage"
    assert rule.metric == "cpu.usage"
    assert rule.rule_type is RuleType.UPPER
    assert rule.instance is None
    assert rule.enabled is True
    assert len(rule.thresholds) == 4


def test_parse_lower_rule():
    rule = parse_rule(
        raw_numeric_rule(
            type="lower",
            thresholds={
                "low": 20,
                "critical": 5,
            },
        ),
    )

    assert rule.rule_type is RuleType.LOWER


def test_parse_discrete_rule():
    rule = parse_rule(
        {
            "rule_id": "health",
            "metric": "service.health",
            "type": "discrete",
            "values": [
                {"value": True, "severity": "normal"},
                {"value": False, "severity": "critical"},
                {"value": 1, "severity": "high"},
                {"value": 0, "severity": "low"},
            ],
        }
    )

    assert rule.rule_type is RuleType.DISCRETE
    assert len(rule.discrete_values) == 4

    assert rule.discrete_values[0].matches(True)
    assert not rule.discrete_values[0].matches(1)
    assert rule.discrete_values[2].matches(1)


def test_parse_rule_optional_fields():
    rule = parse_rule(
        raw_numeric_rule(
            instance="node01",
            enabled=False,
            description="Ús de CPU",
        ),
    )

    assert rule.instance == "node01"
    assert rule.enabled is False
    assert rule.description == "Ús de CPU"


@pytest.mark.parametrize(
    "field",
    ["rule_id", "metric", "type"],
)
def test_parse_rule_missing_required_field(field):
    data = raw_numeric_rule()
    del data[field]

    with pytest.raises(KeyError):
        parse_rule(data)


def test_parse_rule_unknown_field():
    with pytest.raises(ValueError):
        parse_rule(raw_numeric_rule(unknown=True))


def test_parse_rule_unknown_type():
    with pytest.raises(ValueError):
        parse_rule(raw_numeric_rule(type="unknown"))


def test_parse_rule_invalid_mapping():
    with pytest.raises(TypeError):
        parse_rule([])


def test_parse_rule_invalid_threshold_mapping():
    with pytest.raises(TypeError):
        parse_rule(raw_numeric_rule(thresholds=[]))


def test_parse_rule_invalid_discrete_collection():
    with pytest.raises(TypeError):
        parse_rule(raw_numeric_rule(values={}))


@pytest.mark.parametrize(
    "item",
    [
        None,
        True,
        "ONLINE",
        {"value": True},
        {"severity": "normal"},
        {
            "value": True,
            "severity": "normal",
            "extra": 1,
        },
    ],
)
def test_parse_rule_invalid_discrete_item(item):
    with pytest.raises((TypeError, ValueError)):
        parse_rule(
            {
                "rule_id": "health",
                "metric": "service.health",
                "type": "discrete",
                "values": [item],
            }
        )


def test_parse_rule_duplicate_normalized_severity():
    with pytest.raises(ValueError):
        parse_rule(
            raw_numeric_rule(
                thresholds={
                    "low": 70,
                    "LOW": 80,
                },
            ),
        )


# ============================================================
# INTERPRETACIÓ DE CONJUNTS DE REGLES
# ============================================================


def test_parse_rules_empty():
    assert parse_rules([]) == ()


def test_parse_rules_valid():
    rules = parse_rules(
        [
            raw_numeric_rule(),
            raw_numeric_rule(
                rule_id="cpu-node01",
                instance="node01",
            ),
        ]
    )

    assert isinstance(rules, tuple)
    assert len(rules) == 2


def test_parse_rules_invalid_collection():
    with pytest.raises(TypeError):
        parse_rules({})


def test_parse_rules_invalid_rule():
    with pytest.raises(ValueError, match="Error a la regla 2"):
        parse_rules(
            [
                raw_numeric_rule(),
                {},
            ]
        )


def test_parse_rules_duplicate_identifier():
    with pytest.raises(ValueError):
        parse_rules(
            [
                raw_numeric_rule(),
                raw_numeric_rule(metric="memory.usage"),
            ]
        )


def test_parse_rules_duplicate_selector():
    with pytest.raises(ValueError):
        parse_rules(
            [
                raw_numeric_rule(),
                raw_numeric_rule(rule_id="other-rule"),
            ]
        )
