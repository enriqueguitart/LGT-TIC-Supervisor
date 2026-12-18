"""Proves de les regles comunes de PC Asterix."""

from copy import deepcopy

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationStatus,
    Evaluator,
    RuleType,
    Severity,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_CPU,
    METRIC_NVME,
    METRIC_ACPI,
    METRIC_KOPIA_STATUS,
    METRIC_KOPIA_AGE,
    METRIC_EINES_STATUS,
    METRIC_EINES_AGE,
    METRIC_TOOL_STATUS,
    METRIC_TOOL_COPY_STATUS,
    METRIC_TOOL_COPY_AGE,
    construir_regles_pc_asterix,
)


def temperatura(low, medium, high, critical):
    return {
        "enabled": True,
        "low": low,
        "medium": medium,
        "high": high,
        "critical": critical,
    }


def freshness(low, medium, high, critical):
    return {
        "enabled": True,
        "freshness": {
            "low_hours": low,
            "medium_hours": medium,
            "high_hours": high,
            "critical_hours": critical,
        },
    }


CONFIG = {
    "servei": "pc-asterix",
    "temperatura": {
        "enabled": True,
        "cpu": temperatura(80, 90, 100, 105),
        "nvme": temperatura(60, 65, 70, 80),
        "acpi": temperatura(50, 55, 60, 70),
    },
    "kopia": freshness(6, 7, 8, 12),
    "eines": freshness(30, 36, 48, 72),
}


@pytest.fixture
def config():
    return deepcopy(CONFIG)


def test_construccio_regles(config):
    regles = construir_regles_pc_asterix(config)

    assert len(regles) == 10
    assert len({r.rule_id for r in regles}) == 10
    assert all(r.enabled for r in regles)
    assert all(r.instance is None for r in regles)

    assert sum(
        r.rule_type is RuleType.UPPER
        for r in regles
    ) == 6

    assert sum(
        r.rule_type is RuleType.DISCRETE
        for r in regles
    ) == 4


@pytest.mark.parametrize(
    "metric,llindars",
    [
        (METRIC_CPU, (80, 90, 100, 105)),
        (METRIC_NVME, (60, 65, 70, 80)),
        (METRIC_ACPI, (50, 55, 60, 70)),
        (METRIC_KOPIA_AGE, (6, 7, 8, 12)),
        (METRIC_EINES_AGE, (30, 36, 48, 72)),
        (METRIC_TOOL_COPY_AGE, (30, 36, 48, 72)),
    ],
)
def test_llindars(config, metric, llindars):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    assert motor.evaluate(
        metric, llindars[0] - 0.1
    ).severity is Severity.NORMAL

    for valor, severitat in zip(
        llindars,
        (
            Severity.LOW,
            Severity.MEDIUM,
            Severity.HIGH,
            Severity.CRITICAL,
        ),
    ):
        resultat = motor.evaluate(metric, valor)

        assert resultat.status is EvaluationStatus.EVALUATED
        assert resultat.severity is severitat


@pytest.mark.parametrize(
    "metric,valor,severitat",
    [
        (METRIC_KOPIA_STATUS, "ok", Severity.NORMAL),
        (METRIC_KOPIA_STATUS, "empty", Severity.HIGH),
        (METRIC_EINES_STATUS, "ok", Severity.NORMAL),
        (METRIC_EINES_STATUS, "parcial", Severity.MEDIUM),
        (METRIC_EINES_STATUS, "error", Severity.HIGH),
        (METRIC_TOOL_STATUS, "ok", Severity.NORMAL),
        (METRIC_TOOL_STATUS, "error", Severity.MEDIUM),
        (METRIC_TOOL_COPY_STATUS, True, Severity.NORMAL),
        (METRIC_TOOL_COPY_STATUS, False, Severity.HIGH),
    ],
)
def test_regles_discretes(
    config, metric, valor, severitat
):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    resultat = motor.evaluate(metric, valor)

    assert resultat.severity is severitat


def test_instancies_dinamiques(config):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    primer = motor.evaluate(
        METRIC_KOPIA_AGE,
        2,
        instance="/home/enric",
    )

    segon = motor.evaluate(
        METRIC_KOPIA_AGE,
        9,
        instance="/opt",
    )

    assert primer.instance == "/home/enric"
    assert segon.instance == "/opt"

    assert primer.severity is Severity.NORMAL
    assert segon.severity is Severity.HIGH


def test_temperatures_deshabilitades(config):
    config["temperatura"]["enabled"] = False

    regles = construir_regles_pc_asterix(config)

    assert all(
        not r.enabled
        for r in regles
        if r.metric in (
            METRIC_CPU,
            METRIC_NVME,
            METRIC_ACPI,
        )
    )


def test_sensor_deshabilitat(config):
    config["temperatura"]["nvme"]["enabled"] = False

    regles = {
        r.metric: r
        for r in construir_regles_pc_asterix(config)
    }

    assert not regles[METRIC_NVME].enabled
    assert regles[METRIC_CPU].enabled
    assert regles[METRIC_ACPI].enabled


@pytest.mark.parametrize(
    "seccio,prefix",
    [
        ("kopia", "pc_asterix.kopia."),
        ("eines", "pc_asterix.eines."),
    ],
)
def test_bloc_deshabilitat(config, seccio, prefix):
    config[seccio]["enabled"] = False

    regles = construir_regles_pc_asterix(config)

    assert all(
        not r.enabled
        for r in regles
        if r.metric.startswith(prefix)
    )


@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        False,
        "80",
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_llindar_invalid(config, valor):
    config["temperatura"]["cpu"]["low"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "valor",
    [80, 79],
)
def test_llindars_no_creixents(config, valor):
    config["temperatura"]["cpu"]["medium"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "valor",
    [None, 0, 1, "true", [], {}],
)
def test_enabled_invalid(config, valor):
    config["temperatura"]["enabled"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "seccio",
    ["temperatura", "kopia", "eines"],
)
def test_seccio_absent(config, seccio):
    del config[seccio]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


def test_servei_incorrecte(config):
    config["servei"] = "docker"

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


def test_configuracio_no_modificada(config):
    original = deepcopy(config)

    construir_regles_pc_asterix(config)

    assert config == original


# -------------------------------------------------------------
# VALIDACIÓ EXHAUSTIVA DE LA CONFIGURACIÓ
# -------------------------------------------------------------


def obtenir_seccio(config, ruta):
    seccio = config

    for clau in ruta:
        seccio = seccio[clau]

    return seccio


@pytest.mark.parametrize(
    "ruta,sufix",
    [
        (("temperatura", "cpu"), ""),
        (("temperatura", "nvme"), ""),
        (("temperatura", "acpi"), ""),
        (("kopia", "freshness"), "_hours"),
        (("eines", "freshness"), "_hours"),
    ],
)
@pytest.mark.parametrize(
    "nivell",
    ["low", "medium", "high", "critical"],
)
def test_llindar_obligatori(
    config, ruta, sufix, nivell
):
    seccio = obtenir_seccio(config, ruta)

    del seccio[f"{nivell}{sufix}"]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "ruta,sufix",
    [
        (("temperatura", "cpu"), ""),
        (("temperatura", "nvme"), ""),
        (("temperatura", "acpi"), ""),
        (("kopia", "freshness"), "_hours"),
        (("eines", "freshness"), "_hours"),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        False,
        "10",
        [],
        {},
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_tipus_llindars(
    config, ruta, sufix, valor
):
    seccio = obtenir_seccio(config, ruta)

    seccio[f"low{sufix}"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "ruta,sufix",
    [
        (("temperatura", "cpu"), ""),
        (("temperatura", "nvme"), ""),
        (("temperatura", "acpi"), ""),
        (("kopia", "freshness"), "_hours"),
        (("eines", "freshness"), "_hours"),
    ],
)
@pytest.mark.parametrize(
    "anterior,seguent",
    [
        ("low", "medium"),
        ("medium", "high"),
        ("high", "critical"),
    ],
)
def test_llindars_duplicats(
    config, ruta, sufix, anterior, seguent
):
    seccio = obtenir_seccio(config, ruta)

    seccio[f"{seguent}{sufix}"] = (
        seccio[f"{anterior}{sufix}"]
    )

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "ruta",
    [
        ("temperatura",),
        ("temperatura", "cpu"),
        ("temperatura", "nvme"),
        ("temperatura", "acpi"),
        ("kopia",),
        ("eines",),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [None, 0, 1, "true", [], {}],
)
def test_tipus_enabled(config, ruta, valor):
    seccio = obtenir_seccio(config, ruta)

    seccio["enabled"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "bloc,ruta,camp",
    [
        ("temperatura", ("cpu",), "low"),
        ("temperatura", ("nvme",), "low"),
        ("temperatura", ("acpi",), "low"),
        ("kopia", ("freshness",), "low_hours"),
        ("eines", ("freshness",), "low_hours"),
    ],
)
def test_validacio_bloc_deshabilitat(
    config, bloc, ruta, camp
):
    config[bloc]["enabled"] = False

    seccio = obtenir_seccio(
        config[bloc], ruta
    )

    seccio[camp] = None

    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "metric,valor",
    [
        (METRIC_KOPIA_STATUS, "unknown"),
        (METRIC_KOPIA_STATUS, True),
        (METRIC_EINES_STATUS, "unknown"),
        (METRIC_EINES_STATUS, "OK"),
        (METRIC_TOOL_STATUS, "parcial"),
        (METRIC_TOOL_STATUS, 0),
        (METRIC_TOOL_COPY_STATUS, 0),
        (METRIC_TOOL_COPY_STATUS, 1),
        (METRIC_TOOL_COPY_STATUS, "true"),
        (METRIC_TOOL_COPY_STATUS, None),
    ],
)
def test_valors_discrets_invalids(
    config, metric, valor
):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    resultat = motor.evaluate(metric, valor)

    assert resultat.status is EvaluationStatus.INVALID_DATA
    assert resultat.severity is None


@pytest.mark.parametrize(
    "metric",
    [
        METRIC_TOOL_STATUS,
        METRIC_TOOL_COPY_STATUS,
        METRIC_TOOL_COPY_AGE,
    ],
)
def test_instancies_dinamiques_eines(config, metric):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    valors = {
        METRIC_TOOL_STATUS: ("ok", "error"),
        METRIC_TOOL_COPY_STATUS: (True, False),
        METRIC_TOOL_COPY_AGE: (1, 50),
    }

    normal, anormal = valors[metric]

    primer = motor.evaluate(
        metric,
        normal,
        instance="antigravity",
    )

    segon = motor.evaluate(
        metric,
        anormal,
        instance="freecad",
    )

    assert primer.instance == "antigravity"
    assert segon.instance == "freecad"

    assert primer.severity is Severity.NORMAL
    assert segon.abnormal


def test_totes_les_regles_deshabilitades(config):
    for bloc in ("temperatura", "kopia", "eines"):
        config[bloc]["enabled"] = False

    regles = construir_regles_pc_asterix(config)

    assert len(regles) == 10
    assert not any(r.enabled for r in regles)


@pytest.mark.parametrize(
    "valor",
    [None, [], "", 0, True],
)
def test_configuracio_arrel_invalida(valor):
    with pytest.raises(ErrorConfiguracio):
        construir_regles_pc_asterix(valor)
