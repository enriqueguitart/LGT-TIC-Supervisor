"""Regles d'avaluació del servei PC Asterix."""

from math import isfinite

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    DiscreteValue,
    EvaluationRule,
    RuleType,
    Severity,
    Threshold,
    validate_rules,
)


METRIC_CPU = "pc_asterix.temperature.cpu_package"
METRIC_NVME = "pc_asterix.temperature.nvme"
METRIC_ACPI = "pc_asterix.temperature.acpi"

METRIC_KOPIA_STATUS = "pc_asterix.kopia.status"
METRIC_KOPIA_AGE = "pc_asterix.kopia.age_hours"

METRIC_EINES_STATUS = "pc_asterix.eines.status"
METRIC_EINES_AGE = "pc_asterix.eines.execution_age_hours"

METRIC_TOOL_STATUS = "pc_asterix.eines.tool.status"
METRIC_TOOL_COPY_STATUS = "pc_asterix.eines.tool.copy_status"
METRIC_TOOL_COPY_AGE = "pc_asterix.eines.tool.copy_age_hours"


_THRESHOLD_LEVELS = (
    ("low", Severity.LOW),
    ("medium", Severity.MEDIUM),
    ("high", Severity.HIGH),
    ("critical", Severity.CRITICAL),
)


def _obtenir_seccio(
    config: dict,
    clau: str,
    context: str,
) -> dict:
    """Obté una secció obligatòria de configuració."""

    seccio = config.get(clau)

    if not isinstance(seccio, dict):
        raise ErrorConfiguracio(
            f"PC Asterix: configuració de "
            f"{context}.{clau} no vàlida"
        )

    return seccio


def _validar_enabled(
    seccio: dict,
    context: str,
) -> bool:
    """Valida un indicador d'habilitació."""

    enabled = seccio.get("enabled")

    if type(enabled) is not bool:
        raise ErrorConfiguracio(
            f"PC Asterix: {context}.enabled "
            "ha de ser booleà"
        )

    return enabled


def _construir_llindars(
    seccio: dict,
    context: str,
    *,
    sufix: str = "",
) -> tuple[Threshold, ...]:
    """Construeix quatre llindars positius i creixents."""

    llindars = []

    for nom, severitat in _THRESHOLD_LEVELS:
        camp = f"{nom}{sufix}"
        valor = seccio.get(camp)

        if (
            type(valor) not in (int, float)
            or (
                type(valor) is float
                and not isfinite(valor)
            )
            or valor <= 0
        ):
            raise ErrorConfiguracio(
                f"PC Asterix: {context}.{camp} "
                "ha de ser numèric, positiu i finit"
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
                f"PC Asterix: els llindars de {context} "
                "han de ser estrictament creixents"
            )

    return tuple(llindars)


def _regla_numerica(
    metric: str,
    thresholds: tuple[Threshold, ...],
    enabled: bool,
) -> EvaluationRule:
    """Construeix una regla de llindars superiors."""

    return EvaluationRule(
        rule_id=metric,
        metric=metric,
        rule_type=RuleType.UPPER,
        thresholds=thresholds,
        enabled=enabled,
    )


def _regla_discreta(
    metric: str,
    valors: tuple,
    enabled: bool,
) -> EvaluationRule:
    """Construeix una regla de valors discrets."""

    return EvaluationRule(
        rule_id=metric,
        metric=metric,
        rule_type=RuleType.DISCRETE,
        discrete_values=tuple(
            DiscreteValue(
                value=valor,
                severity=severitat,
            )
            for valor, severitat in valors
        ),
        enabled=enabled,
    )


def construir_regles_pc_asterix(
    config: dict,
) -> tuple[EvaluationRule, ...]:
    """Construeix les regles comunes de PC Asterix."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio(
            "Configuració PC Asterix no vàlida"
        )

    if (
        "servei" in config
        and config["servei"] != "pc-asterix"
    ):
        raise ErrorConfiguracio(
            "PC Asterix: identificador de servei incorrecte"
        )

    temperatura = _obtenir_seccio(
        config, "temperatura", "config"
    )

    temperatura_enabled = _validar_enabled(
        temperatura, "temperatura"
    )

    regles = []

    # ---------------------------------------------------------
    # TEMPERATURES
    # ---------------------------------------------------------

    for clau, metric in (
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ):
        context = f"temperatura.{clau}"

        seccio = _obtenir_seccio(
            temperatura, clau, "temperatura"
        )

        enabled = _validar_enabled(
            seccio, context
        )

        llindars = _construir_llindars(
            seccio, context
        )

        regles.append(
            _regla_numerica(
                metric,
                llindars,
                temperatura_enabled and enabled,
            )
        )

    # ---------------------------------------------------------
    # KOPIA
    # ---------------------------------------------------------

    kopia = _obtenir_seccio(
        config, "kopia", "config"
    )

    kopia_enabled = _validar_enabled(
        kopia, "kopia"
    )

    kopia_freshness = _obtenir_seccio(
        kopia, "freshness", "kopia"
    )

    kopia_llindars = _construir_llindars(
        kopia_freshness,
        "kopia.freshness",
        sufix="_hours",
    )

    regles.extend((
        _regla_discreta(
            METRIC_KOPIA_STATUS,
            (
                ("ok", Severity.NORMAL),
                ("empty", Severity.HIGH),
            ),
            kopia_enabled,
        ),
        _regla_numerica(
            METRIC_KOPIA_AGE,
            kopia_llindars,
            kopia_enabled,
        ),
    ))

    # ---------------------------------------------------------
    # EINES
    # ---------------------------------------------------------

    regles.extend(
        construir_regles_eines(
            _obtenir_seccio(
                config, "eines", "config"
            )
        )
    )

    resultat = tuple(regles)

    validate_rules(resultat)

    return resultat


def construir_regles_eines(
    eines: dict,
) -> tuple[EvaluationRule, ...]:
    """Construeix les regles comunes de les eines."""

    if not isinstance(eines, dict):
        raise ErrorConfiguracio(
            "Configuració d'eines no vàlida"
        )

    eines_enabled = _validar_enabled(
        eines, "eines"
    )

    eines_freshness = _obtenir_seccio(
        eines, "freshness", "eines"
    )

    eines_llindars = _construir_llindars(
        eines_freshness,
        "eines.freshness",
        sufix="_hours",
    )

    resultat = (
        _regla_discreta(
            METRIC_EINES_STATUS,
            (
                ("ok", Severity.NORMAL),
                ("parcial", Severity.MEDIUM),
                ("error", Severity.HIGH),
            ),
            eines_enabled,
        ),
        _regla_numerica(
            METRIC_EINES_AGE,
            eines_llindars,
            eines_enabled,
        ),
        _regla_discreta(
            METRIC_TOOL_STATUS,
            (
                ("ok", Severity.NORMAL),
                ("error", Severity.MEDIUM),
            ),
            eines_enabled,
        ),
        _regla_discreta(
            METRIC_TOOL_COPY_STATUS,
            (
                (True, Severity.NORMAL),
                (False, Severity.HIGH),
            ),
            eines_enabled,
        ),
        _regla_numerica(
            METRIC_TOOL_COPY_AGE,
            eines_llindars,
            eines_enabled,
        ),
    )


    validate_rules(resultat)

    return resultat
