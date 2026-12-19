"""Avaluació específica del servei RRE."""

from dataclasses import replace
from datetime import datetime
from math import isfinite

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    DiscreteValue,
    EvaluationStatus,
    Evaluator,
    ServiceEvaluation,
    build_service_evaluation,
    calculate_age_hours,
    EvaluationRule,
    RuleType,
    Severity,
    Threshold,
    validate_rules,
)


from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_evaluation,
    to_legacy_metric_state,
)


METRIC_EXIT_CODE = "rre.backup.exit_code"
METRIC_AGE = "rre.backup.age_hours"
METRIC_EXIT_REASON = "rre.backup.exit_reason"


def construir_regles_rre(
    config: dict,
) -> tuple[EvaluationRule, ...]:
    """Construeix les regles comunes del servei RRE."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio("Configuració RRE no vàlida")

    metriques = config.get("metriques")
    freshness = config.get("freshness")

    if not isinstance(metriques, dict):
        raise ErrorConfiguracio(
            "RRE: configuració de mètriques no vàlida"
        )

    backup = metriques.get("backup")

    if not isinstance(backup, dict):
        raise ErrorConfiguracio(
            "RRE: configuració de backup no vàlida"
        )

    if not isinstance(freshness, dict):
        raise ErrorConfiguracio(
            "RRE: configuració de freshness no vàlida"
        )

    backup_enabled = backup.get("enabled")
    freshness_enabled = freshness.get("enabled")

    if type(backup_enabled) is not bool:
        raise ErrorConfiguracio(
            "RRE: backup.enabled ha de ser booleà"
        )

    if type(freshness_enabled) is not bool:
        raise ErrorConfiguracio(
            "RRE: freshness.enabled ha de ser booleà"
        )

    camps = (
        ("low_hours", Severity.LOW),
        ("medium_hours", Severity.MEDIUM),
        ("high_hours", Severity.HIGH),
        ("critical_hours", Severity.CRITICAL),
    )

    llindars = []

    for camp, severitat in camps:
        valor = freshness.get(camp)

        if (
            type(valor) not in (int, float)
            or (
                type(valor) is float
                and not isfinite(valor)
            )
            or valor <= 0
        ):
            raise ErrorConfiguracio(
                f"RRE: {camp} ha de ser un nombre positiu i finit"
            )

        llindars.append(
            Threshold(
                severity=severitat,
                value=valor,
            )
        )

    for anterior, actual in zip(
        llindars,
        llindars[1:],
    ):
        if actual.value <= anterior.value:
            raise ErrorConfiguracio(
                "RRE: els llindars de freshness "
                "han de ser estrictament creixents"
            )

    regles = (
        EvaluationRule(
            rule_id=METRIC_EXIT_CODE,
            metric=METRIC_EXIT_CODE,
            rule_type=RuleType.DISCRETE,
            discrete_values=(
                DiscreteValue(
                    value="success",
                    severity=Severity.NORMAL,
                ),
                DiscreteValue(
                    value="incomplete",
                    severity=Severity.MEDIUM,
                ),
                DiscreteValue(
                    value="error",
                    severity=Severity.HIGH,
                ),
            ),
            enabled=backup_enabled,
        ),
        EvaluationRule(
            rule_id=METRIC_AGE,
            metric=METRIC_AGE,
            rule_type=RuleType.UPPER,
            thresholds=tuple(llindars),
            enabled=freshness_enabled,
        ),
    )

    validate_rules(regles)

    return regles


def _classificar_exit_code(value) -> str | None:
    """Classifica el resultat tècnic del backup RRE."""

    if type(value) is not int:
        return None

    if value == 0:
        return "success"

    if value in (70, 130):
        return "incomplete"

    return "error"


def avaluar_servei_rre(
    dades: dict,
    config: dict,
    *,
    now: datetime | None = None,
) -> ServiceEvaluation:
    """Avalua el servei RRE mitjançant el model comú."""

    regles = construir_regles_rre(config)
    motor = Evaluator(regles)

    # ---------------------------------------------------------
    # VALIDACIÓ DE LES DADES
    # ---------------------------------------------------------

    available = isinstance(dades, dict) and bool(dades)

    if not isinstance(dades, dict):
        dades = {}

    exit_code = dades.get("exit_code")
    exit_motiu = dades.get("exit_motiu")
    timestamp = dades.get("timestamp")

    # ---------------------------------------------------------
    # RESULTAT TÈCNIC DEL BACKUP
    # ---------------------------------------------------------

    classificacio = _classificar_exit_code(exit_code)

    resultat_backup = motor.evaluate(
        METRIC_EXIT_CODE,
        classificacio,
    )

    resultat_backup = replace(
        resultat_backup,
        value=exit_code,
    )

    if resultat_backup.status is EvaluationStatus.INVALID_DATA:
        resultat_backup = replace(
            resultat_backup,
            message="Codi de sortida RRE invàlid o absent",
        )

    elif resultat_backup.abnormal:
        if classificacio == "incomplete":
            missatge = (
                f"Backup RRE no completat "
                f"(exit_code {exit_code})"
            )

        else:
            missatge = (
                f"Error en backup RRE "
                f"(exit_code {exit_code})"
            )

        resultat_backup = replace(
            resultat_backup,
            message=missatge,
        )

    # ---------------------------------------------------------
    # FRESCOR DEL RESULTAT
    # ---------------------------------------------------------

    antiguitat = None
    error_temporal = None

    if config["freshness"]["enabled"]:
        if timestamp is None or timestamp == "":
            error_temporal = (
                "El resultat RRE no conté timestamp"
            )

        else:
            try:
                antiguitat = calculate_age_hours(
                    timestamp,
                    now=now,
                )

            except ValueError as exc:
                error_temporal = (
                    f"Timestamp RRE invàlid: {exc}"
                )

    resultat_frescor = motor.evaluate(
        METRIC_AGE,
        antiguitat,
        unit="h",
    )

    if (
        resultat_frescor.status
        is EvaluationStatus.INVALID_DATA
        and error_temporal is not None
    ):
        resultat_frescor = replace(
            resultat_frescor,
            message=error_temporal,
        )

    elif resultat_frescor.abnormal:
        resultat_frescor = replace(
            resultat_frescor,
            message=(
                f"Últim backup RRE fa "
                f"{antiguitat:.1f} hores"
            ),
        )

    # ---------------------------------------------------------
    # MÈTRIQUES INFORMATIVES
    # ---------------------------------------------------------

    resultat_motiu = motor.evaluate(
        METRIC_EXIT_REASON,
        exit_motiu,
    )

    # ---------------------------------------------------------
    # RESULTAT COMÚ DEL SERVEI
    # ---------------------------------------------------------

    return build_service_evaluation(
        service="rre",
        results=(
            resultat_backup,
            resultat_frescor,
            resultat_motiu,
        ),
        available=available,
    )


def avaluar_complet_rre(
    dades,
    config,
    *,
    now: datetime | None = None,
) -> tuple[ServiceEvaluation, dict]:
    """Retorna l'avaluació comuna i el resultat legacy."""

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=now,
    )

    results = {
        result.metric: result
        for result in evaluation.results
    }

    dades_dict = dades if isinstance(dades, dict) else {}
    metriques = {}

    backup = results[METRIC_EXIT_CODE]
    frescor = results[METRIC_AGE]
    motiu = results[METRIC_EXIT_REASON]

    # ---------------------------------------------------------
    # RESULTAT TÈCNIC DEL BACKUP
    # ---------------------------------------------------------

    if config["metriques"]["backup"]["enabled"]:
        metriques["backup"] = {
            "valor": backup.value,
            "unitat": backup.unit,
            "estat": to_legacy_metric_state(backup),
            "motiu": motiu.value,
        }

    # ---------------------------------------------------------
    # FRESCOR DEL RESULTAT
    # ---------------------------------------------------------

    if config["freshness"]["enabled"]:
        antiguitat = frescor.value
        timestamp = dades_dict.get("timestamp")

        metriques["frescor"] = {
            "valor": (
                round(antiguitat, 1)
                if antiguitat is not None
                else None
            ),
            "valor_formatat": (
                f"{antiguitat:.1f} h"
                if antiguitat is not None
                else None
            ),
            "unitat": frescor.unit,
            "estat": to_legacy_metric_state(frescor),
            "timestamp": timestamp if timestamp else None,
        }

    # ---------------------------------------------------------
    # CONVERSIÓ COMUNA
    # ---------------------------------------------------------

    legacy = to_legacy_evaluation(
        evaluation,
        metrics=metriques,
    )

    # ---------------------------------------------------------
    # PARTICULARITATS LEGACY RRE
    # ---------------------------------------------------------

    for result in (backup, frescor):
        if result.status is EvaluationStatus.INVALID_DATA:
            legacy["estat"] = "vermell"

            legacy["incidencies"].append({
                "nivell": "vermell",
                "missatge": (
                    result.message
                    or f"Dada RRE invàlida: {result.metric}"
                ),
            })

    # ---------------------------------------------------------
    # ESTAT GLOBAL
    # ---------------------------------------------------------

    estat = legacy["estat"]

    legacy["metriques"]["estat"] = {
        "valor": estat,
        "unitat": None,
        "estat": estat,
    }

    return evaluation, legacy


def avaluar_rre(
    dades,
    config,
    *,
    now: datetime | None = None,
):
    """Retorna l'avaluació compatible amb el Supervisor actual."""

    _, legacy = avaluar_complet_rre(
        dades,
        config,
        now=now,
    )

    return legacy
