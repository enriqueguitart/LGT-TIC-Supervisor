"""Avaluació específica del servei VPN / Headscale."""

from dataclasses import replace

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    DataStatus,
    DiscreteValue,
    EvaluationRule,
    Evaluator,
    RuleType,
    ServiceEvaluation,
    Severity,
    Threshold,
    build_service_evaluation,
    validate_rules,
)


from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_evaluation,
    to_legacy_metric_state,
    to_legacy_service_state,
)


METRIC_HEALTH = "vpn.headscale.health"
METRIC_ACTIVE = "vpn.nodes.active"
METRIC_INACTIVE = "vpn.nodes.inactive"
METRIC_VERSION = "vpn.headscale.version"


def construir_regles_vpn(
    config: dict,
) -> tuple[EvaluationRule, ...]:
    """Construeix les regles comunes del servei VPN."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio("Configuració VPN no vàlida")

    metriques = config.get("metriques")

    if not isinstance(metriques, dict):
        raise ErrorConfiguracio("VPN: configuració de mètriques no vàlida")

    headscale = metriques.get("headscale")
    nodes = metriques.get("nodes")

    if not isinstance(headscale, dict):
        raise ErrorConfiguracio("VPN: configuració Headscale no vàlida")

    if not isinstance(nodes, dict):
        raise ErrorConfiguracio("VPN: configuració de nodes no vàlida")

    health_enabled = headscale.get("enabled")
    nodes_enabled = nodes.get("enabled")

    if type(health_enabled) is not bool:
        raise ErrorConfiguracio("VPN: headscale.enabled ha de ser booleà")

    if type(nodes_enabled) is not bool:
        raise ErrorConfiguracio("VPN: nodes.enabled ha de ser booleà")

    minim_actius = nodes.get("minim_actius", 1)

    if type(minim_actius) is not int or minim_actius < 0:
        raise ErrorConfiguracio("VPN: minim_actius ha de ser un enter no negatiu")

    regles = (
        EvaluationRule(
            rule_id=METRIC_HEALTH,
            metric=METRIC_HEALTH,
            rule_type=RuleType.DISCRETE,
            discrete_values=(
                DiscreteValue(
                    value="pass",
                    severity=Severity.NORMAL,
                ),
                DiscreteValue(
                    value="fail",
                    severity=Severity.CRITICAL,
                ),
            ),
            enabled=health_enabled,
        ),
        EvaluationRule(
            rule_id=METRIC_ACTIVE,
            metric=METRIC_ACTIVE,
            rule_type=RuleType.LOWER,
            thresholds=(
                Threshold(
                    severity=Severity.CRITICAL,
                    value=minim_actius - 1,
                ),
            ),
            enabled=nodes_enabled,
        ),
    )

    validate_rules(regles)

    return regles


def _validar_recompte(value) -> bool:
    """Comprova si un recompte de nodes és vàlid."""

    return type(value) is int and value >= 0


def avaluar_servei_vpn(
    dades: dict,
    config: dict,
) -> ServiceEvaluation:
    """Avalua la VPN mitjançant el model comú."""

    regles = construir_regles_vpn(config)
    motor = Evaluator(regles)

    # ---------------------------------------------------------
    # VALIDACIÓ DE LES DADES
    # ---------------------------------------------------------

    available = isinstance(dades, dict) and bool(dades)

    if not isinstance(dades, dict):
        dades = {}

    headscale = dades.get("headscale")

    if not isinstance(headscale, dict):
        headscale = {}

    nodes = dades.get("nodes")

    if not isinstance(nodes, dict):
        nodes = {}

    health = headscale.get("health")
    versio = headscale.get("versio")

    actius = nodes.get("actius")
    no_actius = nodes.get("no_actius")

    # ---------------------------------------------------------
    # HEADSCALE
    # ---------------------------------------------------------

    resultat_health = motor.evaluate(
        METRIC_HEALTH,
        health,
    )

    if resultat_health.abnormal:
        resultat_health = replace(
            resultat_health,
            message="Headscale no està saludable",
        )

    # ---------------------------------------------------------
    # NODES ACTIUS
    # ---------------------------------------------------------

    resultat_actius = motor.evaluate(
        METRIC_ACTIVE,
        actius,
        data_status=(
            DataStatus.AVAILABLE
            if _validar_recompte(actius)
            else DataStatus.UNAVAILABLE
        ),
    )

    if resultat_actius.abnormal:
        minim_actius = config["metriques"]["nodes"].get("minim_actius", 1)

        resultat_actius = replace(
            resultat_actius,
            message=(f"VPN sense prou nodes actius ({actius}/{minim_actius})"),
        )

    # ---------------------------------------------------------
    # MÈTRIQUES INFORMATIVES
    # ---------------------------------------------------------

    resultat_inactius = motor.evaluate(
        METRIC_INACTIVE,
        no_actius,
    )

    resultat_versio = motor.evaluate(
        METRIC_VERSION,
        versio,
    )

    # ---------------------------------------------------------
    # RESULTAT COMÚ DEL SERVEI
    # ---------------------------------------------------------

    return build_service_evaluation(
        service="vpn",
        results=(
            resultat_health,
            resultat_actius,
            resultat_inactius,
            resultat_versio,
        ),
        available=available,
    )


def avaluar_complet_vpn(
    dades, config,
) -> tuple[ServiceEvaluation, dict]:
    """Retorna l’avaluació comuna i el resultat legacy."""

    evaluation = avaluar_servei_vpn(
        dades,
        config,
    )

    results = {result.metric: result for result in evaluation.results}

    metriques = {}
    cfg = config["metriques"]

    # ---------------------------------------------------------
    # HEADSCALE
    # ---------------------------------------------------------

    if cfg["headscale"]["enabled"]:
        health = results[METRIC_HEALTH]
        version = results[METRIC_VERSION]

        metriques["headscale"] = {
            "valor": health.value,
            "unitat": health.unit,
            "estat": to_legacy_metric_state(health),
            "versio": version.value,
        }

    # ---------------------------------------------------------
    # NODES
    # ---------------------------------------------------------

    if cfg["nodes"]["enabled"]:
        active = results[METRIC_ACTIVE]
        inactive = results[METRIC_INACTIVE]

        metriques["nodes"] = {
            "actius": {
                "valor": active.value,
                "unitat": active.unit,
                "estat": to_legacy_metric_state(active),
            },
            "no_actius": {
                "valor": inactive.value,
                "unitat": inactive.unit,
                "estat": to_legacy_metric_state(inactive),
            },
        }

    # ---------------------------------------------------------
    # ESTAT GLOBAL
    # ---------------------------------------------------------

    estat = to_legacy_service_state(evaluation)

    metriques["estat"] = {
        "valor": estat,
        "unitat": None,
        "estat": estat,
    }

    legacy = to_legacy_evaluation(
        evaluation,
        metrics=metriques,
    )

    return evaluation, legacy


def avaluar_vpn(dades, config):
    """Retorna l'avaluació compatible amb el Supervisor actual."""

    _, legacy = avaluar_complet_vpn(dades, config)

    return legacy
