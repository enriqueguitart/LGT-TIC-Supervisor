"""Motor comú d'avaluació instantània de mètriques."""

from math import isfinite
from typing import Any

from lgt_tic_supervisor.evaluation.models import (
    DataStatus,
    EvaluationResult,
    EvaluationStatus,
    Severity,
)

from lgt_tic_supervisor.evaluation.rules import (
    EvaluationRule,
    RuleType,
    validate_rules,
)


class Evaluator:
    """Avalua mètriques segons les regles configurades."""

    def __init__(
        self,
        rules: tuple[EvaluationRule, ...],
    ) -> None:
        """Valida i registra les regles actives."""

        validate_rules(rules)

        self._rules = {
            (rule.metric, rule.instance): rule for rule in rules if rule.enabled
        }

    def _find_rule(
        self,
        metric: str,
        instance: str | None,
    ) -> EvaluationRule | None:
        """Selecciona la regla aplicable més específica."""

        if instance is not None:
            specific = self._rules.get((metric, instance))

            if specific is not None:
                return specific

        return self._rules.get((metric, None))

    @staticmethod
    def _evaluate_numeric(
        rule: EvaluationRule,
        value: Any,
    ) -> Severity | None:
        """Avalua una regla numèrica."""

        if type(value) not in (int, float):
            return None

        if type(value) is float and not isfinite(value):
            return None

        severity = Severity.NORMAL

        for threshold in rule.thresholds:
            if rule.rule_type is RuleType.UPPER:
                matched = value >= threshold.value

            else:
                matched = value <= threshold.value

            if matched:
                severity = max(
                    severity,
                    threshold.severity,
                )

        return severity

    @staticmethod
    def _evaluate_discrete(
        rule: EvaluationRule,
        value: Any,
    ) -> Severity | None:
        """Avalua una regla basada en valors discrets."""

        for item in rule.discrete_values:
            if item.matches(value):
                return item.severity

        return None

    def evaluate(
        self,
        metric: str,
        value: Any,
        *,
        instance: str | None = None,
        unit: str | None = None,
        data_status: DataStatus = DataStatus.AVAILABLE,
        applicable: bool = True,
    ) -> EvaluationResult:
        """Avalua individualment una mètrica."""

        # ----------------------------------------------------
        # VALIDACIÓ DEL CONTRACTE D'ENTRADA
        # ----------------------------------------------------

        if not isinstance(metric, str) or not metric.strip():
            raise ValueError("Identificador de mètrica no vàlid")

        if instance is not None:
            if not isinstance(instance, str) or not instance.strip():
                raise ValueError("Identificador d'instància no vàlid")

        if unit is not None and not isinstance(unit, str):
            raise TypeError("La unitat ha de ser una cadena")

        if not isinstance(data_status, DataStatus):
            raise TypeError("Estat de disponibilitat no vàlid")

        if type(applicable) is not bool:
            raise TypeError("El camp applicable ha de ser booleà")

        # ----------------------------------------------------
        # CONSTRUCCIÓ DEL RESULTAT
        # ----------------------------------------------------

        def result(
            status: EvaluationStatus,
            severity: Severity | None = None,
            message: str | None = None,
        ) -> EvaluationResult:

            return EvaluationResult(
                metric=metric,
                value=value,
                instance=instance,
                unit=unit,
                status=status,
                severity=severity,
                message=message,
            )

        # ----------------------------------------------------
        # APLICABILITAT
        # ----------------------------------------------------

        if not applicable:
            return result(
                status=EvaluationStatus.NOT_APPLICABLE,
                message="Mètrica no aplicable",
            )

        # ----------------------------------------------------
        # SELECCIÓ DE LA REGLA
        # ----------------------------------------------------

        rule = self._find_rule(
            metric,
            instance,
        )

        if rule is None:
            return result(
                status=EvaluationStatus.NO_RULE,
                message="Sense regla aplicable",
            )

        # ----------------------------------------------------
        # DISPONIBILITAT DE LA DADA
        # ----------------------------------------------------

        if data_status is not DataStatus.AVAILABLE:
            return result(
                status=EvaluationStatus.INVALID_DATA,
                message=(f"Dada no disponible: {data_status.value}"),
            )

        if value is None:
            return result(
                status=EvaluationStatus.INVALID_DATA,
                message="Valor absent",
            )

        # ----------------------------------------------------
        # AVALUACIÓ
        # ----------------------------------------------------

        if rule.rule_type is RuleType.DISCRETE:
            severity = self._evaluate_discrete(
                rule,
                value,
            )

        else:
            severity = self._evaluate_numeric(
                rule,
                value,
            )

        if severity is None:
            return result(
                status=EvaluationStatus.INVALID_DATA,
                message="Valor incompatible amb la regla",
            )

        # ----------------------------------------------------
        # RESULTAT VÀLID
        # ----------------------------------------------------

        return result(
            status=EvaluationStatus.EVALUATED,
            severity=severity,
            message=rule.description or None,
        )
