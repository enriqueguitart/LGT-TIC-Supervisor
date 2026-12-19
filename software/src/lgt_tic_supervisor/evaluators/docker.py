"""Avaluació específica del servei Docker."""

from dataclasses import replace
from math import isfinite

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    DataStatus,
    DiscreteValue,
    EvaluationResult,
    EvaluationRule,
    EvaluationStatus,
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
    to_legacy_severity,
)


METRIC_CPU = "docker.resources.cpu"
METRIC_MEMORY = "docker.resources.memory"
METRIC_CONTAINER_STATE = "docker.container.state"
METRIC_CONTAINER_HEALTH = "docker.container.health"
METRIC_INVENTORY = "docker.containers.inventory"

_THRESHOLD_LEVELS = (
    ("low", Severity.LOW),
    ("medium", Severity.MEDIUM),
    ("high", Severity.HIGH),
    ("critical", Severity.CRITICAL),
)


def _es_numero_finit(valor) -> bool:
    """Comprova si un valor és un enter o flotant finit (excloent booleans)."""

    if type(valor) is int:
        return True

    if type(valor) is float:
        return isfinite(valor)

    return False


def _validar_seccio_booleana(metriques: dict, clau: str) -> bool:
    """Valida una secció de mètrica amb camp booleà estrictament tipat."""

    seccio = metriques.get(clau)

    if not isinstance(seccio, dict):
        raise ErrorConfiguracio(f"Docker: configuració de {clau} no vàlida")

    enabled = seccio.get("enabled")

    if type(enabled) is not bool:
        raise ErrorConfiguracio(f"Docker: {clau}.enabled ha de ser booleà")

    return enabled


def _validar_llindars_recurs(
    metriques: dict,
    clau: str,
    *,
    maxim: int | float | None = None,
) -> tuple[bool, tuple[Threshold, ...]]:
    """Valida una mètrica numèrica amb els quatre llindars creixents."""

    enabled = _validar_seccio_booleana(metriques, clau)
    seccio = metriques[clau]
    llindars_raw = seccio.get("thresholds")

    if not isinstance(llindars_raw, dict):
        raise ErrorConfiguracio(f"Docker: thresholds de {clau} no vàlid")

    claus_esperades = {nom for nom, _ in _THRESHOLD_LEVELS}

    if set(llindars_raw) != claus_esperades:
        raise ErrorConfiguracio(
            f"Docker: {clau}.thresholds ha de contenir exactament low, medium, high i critical"
        )

    valors = []
    thresholds = []

    for nom, severitat in _THRESHOLD_LEVELS:
        valor = llindars_raw[nom]

        if not _es_numero_finit(valor):
            raise ErrorConfiguracio(
                f"Docker: el llindar {clau}.{nom} ha de ser numèric i finit"
            )

        if valor < 0:
            raise ErrorConfiguracio(
                f"Docker: el llindar {clau}.{nom} no pot ser negatiu"
            )

        if maxim is not None and valor > maxim:
            raise ErrorConfiguracio(
                f"Docker: el llindar {clau}.{nom} no pot superar {maxim}"
            )

        valors.append(valor)
        thresholds.append(Threshold(severity=severitat, value=valor))

    for anterior, seguent in zip(valors, valors[1:]):
        if seguent <= anterior:
            raise ErrorConfiguracio(
                f"Docker: els llindars de {clau} han de ser estrictament creixents"
            )

    return enabled, tuple(thresholds)


def construir_regles_docker(
    config: dict,
) -> tuple[EvaluationRule, ...]:
    """Construeix les regles comunes del servei Docker."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio("Configuració Docker no vàlida")

    if "servei" in config and config["servei"] != "docker":
        raise ErrorConfiguracio("Docker: el camp servei ha de ser 'docker'")

    metriques = config.get("metriques")

    if not isinstance(metriques, dict):
        raise ErrorConfiguracio("Docker: configuració de mètriques no vàlida")

    try:
        cpu_enabled, cpu_thresholds = _validar_llindars_recurs(
            metriques,
            "cpu",
        )
        memoria_enabled, memoria_thresholds = _validar_llindars_recurs(
            metriques,
            "memoria",
            maxim=100,
        )
        contenidors_enabled = _validar_seccio_booleana(
            metriques,
            "contenidors",
        )
        health_enabled = _validar_seccio_booleana(
            metriques,
            "health",
        )
        _validar_seccio_booleana(
            metriques,
            "reinicis",
        )

        regles = (
            EvaluationRule(
                rule_id=METRIC_CPU,
                metric=METRIC_CPU,
                rule_type=RuleType.UPPER,
                thresholds=cpu_thresholds,
                enabled=cpu_enabled,
            ),
            EvaluationRule(
                rule_id=METRIC_MEMORY,
                metric=METRIC_MEMORY,
                rule_type=RuleType.UPPER,
                thresholds=memoria_thresholds,
                enabled=memoria_enabled,
            ),
            EvaluationRule(
                rule_id=METRIC_CONTAINER_STATE,
                metric=METRIC_CONTAINER_STATE,
                rule_type=RuleType.DISCRETE,
                discrete_values=(
                    DiscreteValue(value="running", severity=Severity.NORMAL),
                    DiscreteValue(value="created", severity=Severity.MEDIUM),
                    DiscreteValue(value="restarting", severity=Severity.HIGH),
                    DiscreteValue(value="paused", severity=Severity.HIGH),
                    DiscreteValue(value="removing", severity=Severity.HIGH),
                    DiscreteValue(value="exited", severity=Severity.CRITICAL),
                    DiscreteValue(value="dead", severity=Severity.CRITICAL),
                ),
                enabled=contenidors_enabled,
            ),
            EvaluationRule(
                rule_id=METRIC_CONTAINER_HEALTH,
                metric=METRIC_CONTAINER_HEALTH,
                rule_type=RuleType.DISCRETE,
                discrete_values=(
                    DiscreteValue(value="healthy", severity=Severity.NORMAL),
                    DiscreteValue(value="starting", severity=Severity.LOW),
                    DiscreteValue(value="unhealthy", severity=Severity.CRITICAL),
                ),
                enabled=contenidors_enabled and health_enabled,
            ),
            EvaluationRule(
                rule_id=METRIC_INVENTORY,
                metric=METRIC_INVENTORY,
                rule_type=RuleType.DISCRETE,
                discrete_values=(
                    DiscreteValue(value=True, severity=Severity.NORMAL),
                ),
                enabled=contenidors_enabled,
            ),
        )

        validate_rules(regles)

    except ErrorConfiguracio:
        raise

    except (TypeError, ValueError) as exc:
        raise ErrorConfiguracio(f"Docker: configuració no vàlida: {exc}") from exc

    return regles


def _validar_cpu(value) -> bool:
    """Comprova si el percentatge de CPU és numèric, finit i no negatiu."""

    return _es_numero_finit(value) and value >= 0


def _validar_memoria(value) -> bool:
    """Comprova si el percentatge de memòria és entre 0 i 100."""

    return _es_numero_finit(value) and 0 <= value <= 100


def _agrupar_stacks_valids(
    contenidors,
) -> tuple[bool, dict[str, list[tuple[str, dict]]]]:
    """Valida l'inventari complet i agrupa per stack els contenidors vàlids."""

    if not isinstance(contenidors, dict):
        return False, {}

    stacks: dict[str, list[tuple[str, dict]]] = {}

    for nom, info in contenidors.items():
        if not isinstance(nom, str) or not nom.strip():
            return False, {}

        if not isinstance(info, dict):
            return False, {}

        stack = info.get("stack")

        if stack is None:
            continue

        if not isinstance(stack, str):
            return False, {}

        if not stack.strip():
            continue

        stacks.setdefault(stack, []).append((nom, info))

    return True, stacks


def avaluar_servei_docker(
    dades: dict,
    config: dict,
) -> ServiceEvaluation:
    """Avalua Docker mitjançant el model comú."""

    regles = construir_regles_docker(config)
    motor = Evaluator(regles)

    # ---------------------------------------------------------
    # VALIDACIÓ DE LES DADES
    # ---------------------------------------------------------

    available = isinstance(dades, dict) and bool(dades)

    dades_dict = dades if isinstance(dades, dict) else {}

    recursos = dades_dict.get("recursos")
    if not isinstance(recursos, dict):
        recursos = {}

    cpu = recursos.get("cpu_pct")
    memoria = recursos.get("memoria_pct")

    resultats = []

    # ---------------------------------------------------------
    # RECURSOS
    # ---------------------------------------------------------

    resultat_cpu = motor.evaluate(
        METRIC_CPU,
        cpu,
        unit="%",
        data_status=(
            DataStatus.AVAILABLE
            if _validar_cpu(cpu)
            else DataStatus.UNAVAILABLE
        ),
    )

    if resultat_cpu.abnormal:
        resultat_cpu = replace(
            resultat_cpu,
            message=f"CPU Docker {cpu}%",
        )

    resultats.append(resultat_cpu)

    resultat_memoria = motor.evaluate(
        METRIC_MEMORY,
        memoria,
        unit="%",
        data_status=(
            DataStatus.AVAILABLE
            if _validar_memoria(memoria)
            else DataStatus.UNAVAILABLE
        ),
    )

    if resultat_memoria.abnormal:
        resultat_memoria = replace(
            resultat_memoria,
            message=f"Memòria Docker {memoria}%",
        )

    resultats.append(resultat_memoria)

    # ---------------------------------------------------------
    # CONTENIDORS I INVENTARI
    # ---------------------------------------------------------

    contenidors_habilitats = config["metriques"]["contenidors"]["enabled"]

    if not contenidors_habilitats:
        resultats.append(
            motor.evaluate(
                METRIC_INVENTORY,
                None,
            )
        )
    else:
        inventari_valid, stacks = _agrupar_stacks_valids(
            dades_dict.get("contenidors")
        )

        if not inventari_valid:
            resultats.append(
                motor.evaluate(
                    METRIC_INVENTORY,
                    None,
                    data_status=DataStatus.UNAVAILABLE,
                )
            )
        else:
            resultats.append(
                motor.evaluate(
                    METRIC_INVENTORY,
                    True,
                    data_status=DataStatus.AVAILABLE,
                )
            )

            for stack, contenidors_stack in stacks.items():
                es_stack_compost = len(contenidors_stack) > 1

                for nom, contenidor in contenidors_stack:
                    estat = contenidor.get("estat")

                    resultat_estat = motor.evaluate(
                        METRIC_CONTAINER_STATE,
                        estat,
                        instance=nom,
                        applicable=es_stack_compost,
                    )

                    if resultat_estat.abnormal:
                        resultat_estat = replace(
                            resultat_estat,
                            message=(
                                f"Contenidor {nom} "
                                f"de l'stack {stack} "
                                f"en estat {estat}"
                            ),
                        )

                    resultats.append(resultat_estat)

                    health = contenidor.get("health")

                    resultat_health = motor.evaluate(
                        METRIC_CONTAINER_HEALTH,
                        health,
                        instance=nom,
                        applicable=(health is not None),
                    )

                    if resultat_health.abnormal:
                        resultat_health = replace(
                            resultat_health,
                            message=(
                                f"Contenidor {nom} "
                                f"de l'stack {stack} "
                                f"{health}"
                            ),
                        )

                    resultats.append(resultat_health)

    # ---------------------------------------------------------
    # RESULTAT COMÚ DEL SERVEI
    # ---------------------------------------------------------

    return build_service_evaluation(
        service="docker",
        results=tuple(resultats),
        available=available,
    )


def _estat_legacy_contenidor(
    resultat_estat: EvaluationResult,
    resultat_health: EvaluationResult,
) -> str:
    """Converteix els resultats d'estat i health d'un contenidor al format antic."""

    if (
        resultat_estat.status is EvaluationStatus.INVALID_DATA
        or resultat_health.status is EvaluationStatus.INVALID_DATA
    ):
        return "vermell"

    if (
        resultat_estat.status is EvaluationStatus.NOT_APPLICABLE
        and resultat_health.status is EvaluationStatus.EVALUATED
        and resultat_health.severity is Severity.NORMAL
    ):
        return "none"

    severitats = [
        resultat.severity
        for resultat in (resultat_estat, resultat_health)
        if resultat.status is EvaluationStatus.EVALUATED
        and resultat.severity is not None
    ]

    if not severitats:
        return "none"

    return to_legacy_severity(max(severitats))


def avaluar_complet_docker(
    dades, config,
) -> tuple[ServiceEvaluation, dict]:
    """Retorna l’avaluació comuna i el resultat legacy."""

    evaluation = avaluar_servei_docker(dades, config)

    results = {
        (result.metric, result.instance): result
        for result in evaluation.results
    }

    metriques = {}
    cfg = config["metriques"]

    # ---------------------------------------------------------
    # RECURSOS
    # ---------------------------------------------------------

    recursos = {}

    if cfg["cpu"]["enabled"]:
        cpu = results[(METRIC_CPU, None)]
        recursos["cpu"] = {
            "valor": cpu.value,
            "unitat": cpu.unit,
            "estat": to_legacy_metric_state(cpu),
        }

    if cfg["memoria"]["enabled"]:
        memoria = results[(METRIC_MEMORY, None)]
        recursos["memoria"] = {
            "valor": memoria.value,
            "unitat": memoria.unit,
            "estat": to_legacy_metric_state(memoria),
        }

    if recursos:
        metriques["recursos"] = recursos

    # ---------------------------------------------------------
    # CONTENIDORS
    # ---------------------------------------------------------

    if cfg["contenidors"]["enabled"]:
        inventari = results[(METRIC_INVENTORY, None)]

        if inventari.status is not EvaluationStatus.EVALUATED:
            metriques["contenidors"] = {}
        else:
            contenidors_originals = dades["contenidors"]
            contenidors_metriques = {}

            for result in evaluation.results:
                if (
                    result.metric != METRIC_CONTAINER_STATE
                    or result.instance is None
                ):
                    continue

                nom = result.instance
                resultat_health = results[(METRIC_CONTAINER_HEALTH, nom)]
                info = contenidors_originals[nom]

                contenidors_metriques[nom] = {
                    "stack": info.get("stack"),
                    "valor": info.get("estat", "unknown"),
                    "health": resultat_health.value,
                    "unitat": result.unit,
                    "estat": _estat_legacy_contenidor(
                        result,
                        resultat_health,
                    ),
                }

            metriques["contenidors"] = contenidors_metriques

    legacy = to_legacy_evaluation(
        evaluation,
        metrics=metriques,
    )

    return evaluation, legacy


def avaluar_docker(dades, config):
    """Retorna l'avaluació compatible amb el Supervisor actual."""

    _, legacy = avaluar_complet_docker(dades, config)

    return legacy
