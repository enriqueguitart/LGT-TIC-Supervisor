"""Definició i validació de les regles comunes d'avaluació."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Any

from lgt_tic_supervisor.evaluation.models import Severity


class RuleType(StrEnum):
    """Tipus de regla d'avaluació."""

    UPPER = "upper"
    LOWER = "lower"
    DISCRETE = "discrete"


def _is_finite_number(value: Any) -> bool:
    """Comprova si un valor és numèric i finit."""

    if type(value) is int:
        return True

    if type(value) is float:
        return isfinite(value)

    return False


@dataclass(frozen=True, slots=True)
class Threshold:
    """Llindar numèric associat a una severitat."""

    severity: Severity
    value: int | float

    def __post_init__(self) -> None:
        if not isinstance(self.severity, Severity):
            raise TypeError("Severitat del llindar no vàlida")

        if self.severity is Severity.NORMAL:
            raise ValueError("NORMAL no requereix llindar")

        if not _is_finite_number(self.value):
            raise ValueError("Llindar no numèric o no finit")


@dataclass(frozen=True, slots=True)
class DiscreteValue:
    """Correspondència entre un valor discret i una severitat."""

    value: bool | int | str
    severity: Severity

    def __post_init__(self) -> None:
        if type(self.value) not in (bool, int, str):
            raise TypeError("Valor discret no vàlid")

        if not isinstance(self.severity, Severity):
            raise TypeError("Severitat discreta no vàlida")

    def matches(self, value: Any) -> bool:
        """Compara el valor respectant estrictament el tipus."""

        return type(value) is type(self.value) and value == self.value


@dataclass(frozen=True, slots=True)
class EvaluationRule:
    """Regla individual del motor comú d'avaluació."""

    rule_id: str
    metric: str
    rule_type: RuleType

    instance: str | None = None

    thresholds: tuple[Threshold, ...] = ()
    discrete_values: tuple[DiscreteValue, ...] = ()

    enabled: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        validate_rule(self)


def validate_rule(rule: EvaluationRule) -> None:
    """Comprova la coherència d'una regla d'avaluació."""

    if not isinstance(rule.rule_id, str) or not rule.rule_id.strip():
        raise ValueError("Identificador de regla no vàlid")

    if not isinstance(rule.metric, str) or not rule.metric.strip():
        raise ValueError("Identificador de mètrica no vàlid")

    if not isinstance(rule.rule_type, RuleType):
        raise TypeError("Tipus de regla no vàlid")

    if rule.instance is not None:
        if not isinstance(rule.instance, str) or not rule.instance.strip():
            raise ValueError("Identificador d'instància no vàlid")

    if type(rule.enabled) is not bool:
        raise TypeError("El camp enabled ha de ser booleà")

    if not isinstance(rule.description, str):
        raise TypeError("La descripció ha de ser una cadena")

    if not isinstance(rule.thresholds, tuple):
        raise TypeError("Els llindars han de formar una tupla")

    if not isinstance(rule.discrete_values, tuple):
        raise TypeError("Els valors discrets han de formar una tupla")

    if rule.rule_type is RuleType.DISCRETE:
        _validate_discrete_rule(rule)
    else:
        _validate_numeric_rule(rule)


def _validate_discrete_rule(rule: EvaluationRule) -> None:
    """Valida una regla basada en valors discrets."""

    if rule.thresholds:
        raise ValueError("Regla discreta amb llindars")

    if not rule.discrete_values:
        raise ValueError("Regla discreta sense valors")

    values = set()

    for item in rule.discrete_values:
        if not isinstance(item, DiscreteValue):
            raise TypeError("Correspondència discreta no vàlida")

        key = (type(item.value), item.value)

        if key in values:
            raise ValueError("Valor discret duplicat")

        values.add(key)


def _validate_numeric_rule(rule: EvaluationRule) -> None:
    """Valida una regla basada en llindars numèrics."""

    if rule.discrete_values:
        raise ValueError("Regla numèrica amb valors discrets")

    if not rule.thresholds:
        raise ValueError("Regla sense llindars")

    severities = set()

    for threshold in rule.thresholds:
        if not isinstance(threshold, Threshold):
            raise TypeError("Llindar no vàlid")

        if threshold.severity in severities:
            raise ValueError("Severitat duplicada")

        severities.add(threshold.severity)

    ordered = sorted(
        rule.thresholds,
        key=lambda item: item.severity,
    )

    for previous, current in zip(ordered, ordered[1:]):
        if rule.rule_type is RuleType.UPPER:
            if current.value <= previous.value:
                raise ValueError("Llindars UPPER no creixents")

        elif rule.rule_type is RuleType.LOWER:
            if current.value >= previous.value:
                raise ValueError("Llindars LOWER no decreixents")


def validate_rules(
    rules: tuple[EvaluationRule, ...],
) -> None:
    """Valida un conjunt de regles i detecta conflictes."""

    if not isinstance(rules, tuple):
        raise TypeError("Les regles han de formar una tupla")

    identifiers = set()
    selectors = {}

    for rule in rules:
        if not isinstance(rule, EvaluationRule):
            raise TypeError("Regla d'avaluació no vàlida")

        validate_rule(rule)

        if rule.rule_id in identifiers:
            raise ValueError(f"Identificador de regla duplicat: {rule.rule_id}")

        identifiers.add(rule.rule_id)

        if not rule.enabled:
            continue

        selector = (
            rule.metric,
            rule.instance,
        )

        if selector in selectors:
            raise ValueError(
                f"Conflicte entre les regles {selectors[selector]} i {rule.rule_id}"
            )

        selectors[selector] = rule.rule_id


def parse_severity(value: str) -> Severity:
    """Converteix un nom de severitat al tipus corresponent."""

    if not isinstance(value, str):
        raise TypeError("La severitat ha de ser una cadena")

    try:
        return Severity[value.strip().upper()]

    except KeyError as exc:
        raise ValueError(f"Severitat desconeguda: {value}") from exc


def parse_rule(data: Mapping[str, Any]) -> EvaluationRule:
    """Construeix una regla a partir de la configuració."""

    if not isinstance(data, Mapping):
        raise TypeError("La regla ha de ser un mapa")

    allowed_fields = {
        "rule_id",
        "metric",
        "type",
        "instance",
        "thresholds",
        "values",
        "enabled",
        "description",
    }

    unknown_fields = data.keys() - allowed_fields

    if unknown_fields:
        raise ValueError(f"Camps de regla desconeguts: {unknown_fields}")

    raw_thresholds = data.get("thresholds", {})

    if not isinstance(raw_thresholds, Mapping):
        raise TypeError("Els llindars han de formar un mapa")

    raw_values = data.get("values", [])

    if not isinstance(raw_values, list):
        raise TypeError("Els valors discrets han de formar una llista")

    thresholds = tuple(
        Threshold(
            severity=parse_severity(severity),
            value=value,
        )
        for severity, value in raw_thresholds.items()
    )

    discrete_values = []

    for item in raw_values:
        if not isinstance(item, Mapping):
            raise TypeError("Correspondència discreta no vàlida")

        if set(item) != {"value", "severity"}:
            raise ValueError("Camps de correspondència discreta no vàlids")

        discrete_values.append(
            DiscreteValue(
                value=item["value"],
                severity=parse_severity(item["severity"]),
            )
        )

    return EvaluationRule(
        rule_id=data["rule_id"],
        metric=data["metric"],
        rule_type=RuleType(data["type"]),
        instance=data.get("instance"),
        thresholds=thresholds,
        discrete_values=tuple(discrete_values),
        enabled=data.get("enabled", True),
        description=data.get("description", ""),
    )


def parse_rules(
    data: list[Mapping[str, Any]],
) -> tuple[EvaluationRule, ...]:
    """Construeix i valida un conjunt de regles."""

    if not isinstance(data, list):
        raise TypeError("Les regles han de formar una llista")

    rules = []

    for index, raw_rule in enumerate(data, start=1):
        try:
            rules.append(parse_rule(raw_rule))

        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"Error a la regla {index}: {exc}") from exc

    result = tuple(rules)

    validate_rules(result)

    return result
