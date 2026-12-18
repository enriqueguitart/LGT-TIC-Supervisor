"""Proves de l'avaluació de temperatures del PC Asterix."""

from copy import deepcopy
from math import isnan

import pytest

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_CPU,
    METRIC_NVME,
    METRIC_ACPI,
)

from lgt_tic_supervisor.evaluators.pc_asterix_temperatures import (
    SENSORS_TEMPERATURA,
    extreure_temperatures,
)


# -------------------------------------------------------------
# DADES DE PROVA
# -------------------------------------------------------------


def crear_dades():
    return {
        "host": "asterix",
        "temperatures": {
            "coretemp-isa-0000": {
                "Package id 0": {
                    "temp1_input": 42.5,
                },
            },
            "nvme-pci-0100": {
                "Composite": {
                    "temp1_input": 38.2,
                },
            },
            "acpitz-acpi-0": {
                "temp1": {
                    "temp1_input": 31.0,
                },
            },
        },
    }


@pytest.fixture
def dades():
    return crear_dades()


SENSORS = (
    (
        METRIC_CPU,
        "coretemp-isa-0000",
        "Package id 0",
    ),
    (
        METRIC_NVME,
        "nvme-pci-0100",
        "Composite",
    ),
    (
        METRIC_ACPI,
        "acpitz-acpi-0",
        "temp1",
    ),
)


# -------------------------------------------------------------
# EXTRACCIÓ CORRECTA
# -------------------------------------------------------------


def test_extraccio_correcta(dades):
    assert extreure_temperatures(dades) == {
        METRIC_CPU: 42.5,
        METRIC_NVME: 38.2,
        METRIC_ACPI: 31.0,
    }


def test_definicio_sensors():
    assert len(SENSORS_TEMPERATURA) == 3

    assert {
        sensor[0]
        for sensor in SENSORS_TEMPERATURA
    } == {
        "cpu",
        "nvme",
        "acpi",
    }

    assert {
        sensor[1]
        for sensor in SENSORS_TEMPERATURA
    } == {
        METRIC_CPU,
        METRIC_NVME,
        METRIC_ACPI,
    }


def test_ordre_metriques(dades):
    assert tuple(
        extreure_temperatures(dades)
    ) == (
        METRIC_CPU,
        METRIC_NVME,
        METRIC_ACPI,
    )


def test_ignora_sensors_addicionals(dades):
    dades["temperatures"]["altre-sensor"] = {
        "temp1": {
            "temp1_input": 100,
        },
    }

    assert extreure_temperatures(dades) == {
        METRIC_CPU: 42.5,
        METRIC_NVME: 38.2,
        METRIC_ACPI: 31.0,
    }


def test_no_modifica_dades(dades):
    original = deepcopy(dades)

    extreure_temperatures(dades)

    assert dades == original


# -------------------------------------------------------------
# ESTRUCTURA GLOBAL INCORRECTA
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        None,
        {},
        [],
        (),
        "",
        "invalid",
        0,
        42,
        True,
        False,
    ],
)
def test_dades_globals_invalides(valor):
    assert extreure_temperatures(valor) == {
        METRIC_CPU: None,
        METRIC_NVME: None,
        METRIC_ACPI: None,
    }


@pytest.mark.parametrize(
    "valor",
    [
        None,
        {},
        [],
        (),
        "",
        "invalid",
        0,
        42,
        True,
        False,
    ],
)
def test_seccio_temperatures_invalida(
    dades, valor
):
    dades["temperatures"] = valor

    assert extreure_temperatures(dades) == {
        METRIC_CPU: None,
        METRIC_NVME: None,
        METRIC_ACPI: None,
    }


# -------------------------------------------------------------
# SENSORS ABSENTS O INCORRECTES
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_dispositiu_absent(
    dades, metric, dispositiu, seccio
):
    esperat = extreure_temperatures(dades)

    del dades["temperatures"][dispositiu]

    esperat[metric] = None

    assert extreure_temperatures(dades) == esperat


@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_seccio_sensor_absent(
    dades, metric, dispositiu, seccio
):
    esperat = extreure_temperatures(dades)

    del dades["temperatures"][dispositiu][seccio]

    esperat[metric] = None

    assert extreure_temperatures(dades) == esperat


@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_camp_temperatura_absent(
    dades, metric, dispositiu, seccio
):
    esperat = extreure_temperatures(dades)

    del dades["temperatures"][dispositiu][seccio][
        "temp1_input"
    ]

    esperat[metric] = None

    assert extreure_temperatures(dades) == esperat


@pytest.mark.parametrize(
    "valor",
    [None, [], (), "", "invalid", 42, True],
)
@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_dispositiu_invalid(
    dades, metric, dispositiu, seccio, valor
):
    esperat = extreure_temperatures(dades)

    dades["temperatures"][dispositiu] = valor

    esperat[metric] = None

    assert extreure_temperatures(dades) == esperat


@pytest.mark.parametrize(
    "valor",
    [None, [], (), "", "invalid", 42, True],
)
@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_seccio_sensor_invalida(
    dades, metric, dispositiu, seccio, valor
):
    esperat = extreure_temperatures(dades)

    dades["temperatures"][dispositiu][seccio] = valor

    esperat[metric] = None

    assert extreure_temperatures(dades) == esperat


# -------------------------------------------------------------
# PRESERVACIÓ DELS VALORS ORIGINALS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        None,
        0,
        -10,
        42,
        42.56789,
        150,
        True,
        False,
        "42.5",
        "",
        "invalid",
        [],
        {},
        float("inf"),
        float("-inf"),
    ],
)
@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_preserva_valor_original(
    dades, metric, dispositiu, seccio, valor
):
    dades["temperatures"][dispositiu][seccio][
        "temp1_input"
    ] = valor

    resultat = extreure_temperatures(dades)

    assert resultat[metric] is valor


@pytest.mark.parametrize(
    "metric,dispositiu,seccio",
    SENSORS,
)
def test_preserva_nan(
    dades, metric, dispositiu, seccio
):
    dades["temperatures"][dispositiu][seccio][
        "temp1_input"
    ] = float("nan")

    resultat = extreure_temperatures(dades)

    assert isnan(resultat[metric])


# -------------------------------------------------------------
# AVALUACIÓ COMUNA
# -------------------------------------------------------------


from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    Evaluator,
    Severity,
    build_service_evaluation,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    construir_regles_pc_asterix,
)

from lgt_tic_supervisor.evaluators.pc_asterix_temperatures import (
    avaluar_temperatures_comu,
)


@pytest.fixture
def config_pc():
    return {
        "servei": "pc-asterix",
        "temperatura": {
            "enabled": True,
            "cpu": {
                "enabled": True,
                "low": 80,
                "medium": 90,
                "high": 100,
                "critical": 105,
            },
            "nvme": {
                "enabled": True,
                "low": 60,
                "medium": 65,
                "high": 70,
                "critical": 80,
            },
            "acpi": {
                "enabled": True,
                "low": 50,
                "medium": 55,
                "high": 60,
                "critical": 70,
            },
        },
        "kopia": {
            "enabled": True,
            "freshness": {
                "low_hours": 6,
                "medium_hours": 7,
                "high_hours": 8,
                "critical_hours": 12,
            },
        },
        "eines": {
            "enabled": True,
            "freshness": {
                "low_hours": 30,
                "medium_hours": 36,
                "high_hours": 48,
                "critical_hours": 72,
            },
        },
    }


def avaluar(dades, config):
    motor = Evaluator(
        construir_regles_pc_asterix(config)
    )

    return avaluar_temperatures_comu(
        dades,
        config["temperatura"],
        motor,
    )


def indexar(resultats):
    return {
        resultat.metric: resultat
        for resultat in resultats
    }


def resumir(resultats):
    return build_service_evaluation(
        service="pc-asterix",
        results=resultats,
        available=True,
    )


def assignar_temperatura(
    dades, metric, valor
):
    for _, identificador, _, ruta in SENSORS_TEMPERATURA:

        if identificador == metric:
            dispositiu, seccio, camp = ruta

            dades["temperatures"][dispositiu][seccio][
                camp
            ] = valor

            return

    raise AssertionError(
        f"Mètrica desconeguda: {metric}"
    )


LLINDARS = (
    (METRIC_CPU, 80, 90, 100, 105),
    (METRIC_NVME, 60, 65, 70, 80),
    (METRIC_ACPI, 50, 55, 60, 70),
)


# -------------------------------------------------------------
# AVALUACIÓ NORMAL
# -------------------------------------------------------------


def test_avaluacio_temperatures_correcta(
    dades, config_pc
):
    resultats = avaluar(dades, config_pc)

    assert len(resultats) == 3

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in resultats
    )

    assert all(
        r.severity is Severity.NORMAL
        for r in resultats
    )

    assert all(
        r.unit == "°C"
        for r in resultats
    )

    assert all(
        r.instance is None
        for r in resultats
    )

    resum = resumir(resultats)

    assert resum.severity is Severity.NORMAL
    assert resum.quality is EvaluationQuality.GOOD
    assert not resum.incidents


def test_ordre_resultats(dades, config_pc):
    assert tuple(
        r.metric
        for r in avaluar(dades, config_pc)
    ) == (
        METRIC_CPU,
        METRIC_NVME,
        METRIC_ACPI,
    )


def test_preserva_temperatures(dades, config_pc):
    resultats = indexar(
        avaluar(dades, config_pc)
    )

    assert resultats[METRIC_CPU].value == 42.5
    assert resultats[METRIC_NVME].value == 38.2
    assert resultats[METRIC_ACPI].value == 31.0


# -------------------------------------------------------------
# LLINDARS I SEVERITATS
# -------------------------------------------------------------


CASOS_LLINDARS = []

for metric, low, medium, high, critical in LLINDARS:

    for valor, severitat in (
        (-10, Severity.NORMAL),
        (0, Severity.NORMAL),
        (low - 0.001, Severity.NORMAL),
        (low, Severity.LOW),
        (medium - 0.001, Severity.LOW),
        (medium, Severity.MEDIUM),
        (high - 0.001, Severity.MEDIUM),
        (high, Severity.HIGH),
        (critical - 0.001, Severity.HIGH),
        (critical, Severity.CRITICAL),
        (critical + 10, Severity.CRITICAL),
    ):
        CASOS_LLINDARS.append((
            metric,
            valor,
            severitat,
        ))


@pytest.mark.parametrize(
    "metric,valor,severitat",
    CASOS_LLINDARS,
)
def test_llindars_temperatura(
    dades, config_pc, metric, valor, severitat
):
    assignar_temperatura(
        dades, metric, valor
    )

    resultats = avaluar(dades, config_pc)
    resultat = indexar(resultats)[metric]

    assert resultat.value == valor

    assert resultat.status is (
        EvaluationStatus.EVALUATED
    )

    assert resultat.severity is severitat

    assert resumir(resultats).severity is severitat

    assert all(
        r.severity is Severity.NORMAL
        for r in resultats
        if r.metric != metric
    )


# -------------------------------------------------------------
# DADES INVALIDES
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        False,
        "42.5",
        "",
        "invalid",
        [],
        {},
        (),
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
@pytest.mark.parametrize(
    "metric",
    [METRIC_CPU, METRIC_NVME, METRIC_ACPI],
)
def test_temperatura_invalida(
    dades, config_pc, metric, valor
):
    assignar_temperatura(
        dades, metric, valor
    )

    resultats = avaluar(dades, config_pc)

    resultat = indexar(resultats)[metric]

    assert resultat.status is (
        EvaluationStatus.INVALID_DATA
    )

    assert resultat.severity is None
    assert resultat.message

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in resultats
        if r.metric != metric
    )

    resum = resumir(resultats)

    assert resum.quality is EvaluationQuality.PARTIAL
    assert resum.severity is Severity.NORMAL
    assert not resum.incidents


@pytest.mark.parametrize(
    "dades",
    [None, {}, [], "invalid", {"temperatures": None}],
)
def test_totes_temperatures_invalides(
    dades, config_pc
):
    resultats = avaluar(dades, config_pc)

    assert len(resultats) == 3

    assert all(
        r.status is EvaluationStatus.INVALID_DATA
        for r in resultats
    )

    assert all(
        r.severity is None
        for r in resultats
    )

    resum = resumir(resultats)

    assert resum.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert resum.severity is None
    assert not resum.incidents


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "clau,metric",
    [
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [None, 42, 150, "invalid"],
)
def test_sensor_deshabilitat(
    dades, config_pc, clau, metric, valor
):
    config_pc["temperatura"][clau][
        "enabled"
    ] = False

    assignar_temperatura(
        dades, metric, valor
    )

    resultats = avaluar(dades, config_pc)

    resultat = indexar(resultats)[metric]

    assert resultat.status is (
        EvaluationStatus.NOT_APPLICABLE
    )

    assert resultat.severity is None
    assert resultat.value == valor

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in resultats
        if r.metric != metric
    )

    assert resumir(resultats).quality is (
        EvaluationQuality.GOOD
    )

    assert not resumir(resultats).incidents


@pytest.mark.parametrize(
    "dades",
    [None, {}, crear_dades()],
)
def test_temperatures_deshabilitades(
    dades, config_pc
):
    config_pc["temperatura"][
        "enabled"
    ] = False

    resultats = avaluar(dades, config_pc)

    assert all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in resultats
    )

    assert all(
        r.severity is None
        for r in resultats
    )

    assert not resumir(resultats).incidents


def test_tots_sensors_deshabilitats(
    dades, config_pc
):
    for clau in ("cpu", "nvme", "acpi"):
        config_pc["temperatura"][clau][
            "enabled"
        ] = False

    resultats = avaluar(dades, config_pc)

    assert all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in resultats
    )


# -------------------------------------------------------------
# VALIDACIÓ DE CONFIGURACIÓ
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "config",
    [None, [], "", {}, 42, True],
)
def test_configuracio_temperatures_invalida(
    dades, config_pc, config
):
    motor = Evaluator(
        construir_regles_pc_asterix(config_pc)
    )

    with pytest.raises(ErrorConfiguracio):
        avaluar_temperatures_comu(
            dades, config, motor
        )


@pytest.mark.parametrize(
    "clau",
    ["cpu", "nvme", "acpi"],
)
@pytest.mark.parametrize(
    "valor",
    [None, [], "", 42, True, {}],
)
def test_configuracio_sensor_invalida(
    dades, config_pc, clau, valor
):
    motor = Evaluator(
        construir_regles_pc_asterix(config_pc)
    )

    config = deepcopy(
        config_pc["temperatura"]
    )

    config[clau] = valor

    with pytest.raises(ErrorConfiguracio):
        avaluar_temperatures_comu(
            dades, config, motor
        )


@pytest.mark.parametrize(
    "clau",
    [None, "cpu", "nvme", "acpi"],
)
@pytest.mark.parametrize(
    "valor",
    [None, 0, 1, "true", [], {}],
)
def test_enabled_invalid(
    dades, config_pc, clau, valor
):
    motor = Evaluator(
        construir_regles_pc_asterix(config_pc)
    )

    config = deepcopy(
        config_pc["temperatura"]
    )

    seccio = (
        config
        if clau is None
        else config[clau]
    )

    seccio["enabled"] = valor

    with pytest.raises(ErrorConfiguracio):
        avaluar_temperatures_comu(
            dades, config, motor
        )


# -------------------------------------------------------------
# AGREGACIÓ I INTEGRITAT
# -------------------------------------------------------------


def test_agregacio_severitats(
    dades, config_pc
):
    assignar_temperatura(dades, METRIC_CPU, 85)
    assignar_temperatura(dades, METRIC_NVME, 68)
    assignar_temperatura(dades, METRIC_ACPI, 75)

    resum = resumir(
        avaluar(dades, config_pc)
    )

    assert resum.severity is Severity.CRITICAL
    assert resum.quality is EvaluationQuality.GOOD
    assert len(resum.incidents) == 3


def test_anomalia_i_dada_invalida(
    dades, config_pc
):
    assignar_temperatura(dades, METRIC_CPU, None)
    assignar_temperatura(dades, METRIC_NVME, 85)

    resum = resumir(
        avaluar(dades, config_pc)
    )

    assert resum.severity is Severity.CRITICAL
    assert resum.quality is EvaluationQuality.PARTIAL
    assert len(resum.incidents) == 1

    assert resum.incidents[0].metric == METRIC_NVME


@pytest.mark.parametrize(
    "metric,nom",
    [
        (METRIC_CPU, "CPU"),
        (METRIC_NVME, "NVMe"),
        (METRIC_ACPI, "ACPI"),
    ],
)
def test_missatge_identifica_sensor(
    dades, config_pc, metric, nom
):
    assignar_temperatura(
        dades, metric, 150
    )

    resum = resumir(
        avaluar(dades, config_pc)
    )

    assert len(resum.incidents) == 1

    incidencia = resum.incidents[0]

    assert incidencia.metric == metric
    assert incidencia.severity is Severity.CRITICAL
    assert nom in incidencia.message
    assert "150.0 °C" in incidencia.message


def test_avaluacio_no_modifica_dades(
    dades, config_pc
):
    dades_originals = deepcopy(dades)
    config_original = deepcopy(config_pc)

    avaluar(dades, config_pc)

    assert dades == dades_originals
    assert config_pc == config_original


# -------------------------------------------------------------
# COMPATIBILITAT LEGACY
# -------------------------------------------------------------


from lgt_tic_supervisor.evaluators.pc_asterix_temperatures import (
    convertir_temperatures_legacy,
)


def convertir(resultats):
    incidencies = []

    def marcar(nivell, missatge):
        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    metriques, informacio = (
        convertir_temperatures_legacy(
            resultats,
            marcar,
        )
    )

    return metriques, informacio, incidencies


def avaluar_legacy(dades, config):
    return convertir(
        avaluar(dades, config)
    )


CLAUS_LEGACY = {
    METRIC_CPU: "cpu_package",
    METRIC_NVME: "nvme",
    METRIC_ACPI: "acpi",
}


NOMS_LEGACY = {
    METRIC_CPU: "CPU",
    METRIC_NVME: "NVMe",
    METRIC_ACPI: "ACPI",
}


COLORS_LEGACY = {
    Severity.NORMAL: "verd",
    Severity.LOW: "groc",
    Severity.MEDIUM: "groc",
    Severity.HIGH: "vermell",
    Severity.CRITICAL: "vermell",
}


# -------------------------------------------------------------
# CONTRACTE LEGACY
# -------------------------------------------------------------


def test_contracte_legacy_correcte(
    dades, config_pc
):
    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    assert metriques == {
        "cpu_package": {
            "valor": 42.5,
            "estat": "verd",
        },
        "nvme": {
            "valor": 38.2,
            "estat": "verd",
        },
        "acpi": {
            "valor": 31.0,
            "estat": "verd",
        },
    }

    assert informacio == {
        "cpu_package_c": 42.5,
        "nvme_c": 38.2,
        "acpi_c": 31.0,
    }

    assert not incidencies


@pytest.mark.parametrize(
    "metric,valor,severitat",
    CASOS_LLINDARS,
)
def test_colors_legacy_temperatures(
    dades, config_pc, metric, valor, severitat
):
    assignar_temperatura(
        dades, metric, valor
    )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    clau = CLAUS_LEGACY[metric]
    estat = COLORS_LEGACY[severitat]

    assert metriques[clau] == {
        "valor": valor,
        "estat": estat,
    }

    assert informacio[f"{clau}_c"] == valor

    if severitat is Severity.NORMAL:
        assert not incidencies

    else:
        assert len(incidencies) == 1

        assert incidencies[0]["nivell"] == estat

        descripcio = (
            "crítica"
            if estat == "vermell"
            else "elevada"
        )

        assert incidencies[0]["missatge"] == (
            f"Temperatura {NOMS_LEGACY[metric]} "
            f"{descripcio}: {valor:.1f} °C"
        )


# -------------------------------------------------------------
# DADES INVALIDES
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "metric",
    [METRIC_CPU, METRIC_NVME, METRIC_ACPI],
)
@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        False,
        "42.5",
        "",
        "invalid",
        [],
        {},
        (),
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_dada_invalida_legacy(
    dades, config_pc, metric, valor
):
    assignar_temperatura(
        dades, metric, valor
    )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    clau = CLAUS_LEGACY[metric]

    assert metriques[clau] == {
        "valor": None,
        "estat": "vermell",
    }

    assert informacio[f"{clau}_c"] is None

    assert len(incidencies) == 1

    assert incidencies[0]["nivell"] == "vermell"

    nom = NOMS_LEGACY[metric]

    esperat = (
        f"No s'ha pogut obtenir la temperatura {nom}"
        if valor is None
        else f"Temperatura {nom}: valor invàlid"
    )

    assert incidencies[0]["missatge"] == esperat


def test_totes_temperatures_absents_legacy(
    config_pc
):
    metriques, informacio, incidencies = (
        avaluar_legacy({}, config_pc)
    )

    assert all(
        m == {
            "valor": None,
            "estat": "vermell",
        }
        for m in metriques.values()
    )

    assert all(
        valor is None
        for valor in informacio.values()
    )

    assert len(incidencies) == 3


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "clau,metric",
    [
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [None, 42, 150],
)
def test_sensor_deshabilitat_legacy(
    dades, config_pc, clau, metric, valor
):
    config_pc["temperatura"][clau][
        "enabled"
    ] = False

    assignar_temperatura(
        dades, metric, valor
    )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    clau_legacy = CLAUS_LEGACY[metric]

    assert metriques[clau_legacy] == {
        "valor": valor,
        "estat": "none",
    }

    assert informacio[
        f"{clau_legacy}_c"
    ] == valor

    assert not incidencies


def test_temperatures_deshabilitades_legacy(
    dades, config_pc
):
    config_pc["temperatura"][
        "enabled"
    ] = False

    for metric in CLAUS_LEGACY:
        assignar_temperatura(
            dades, metric, 150
        )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    assert all(
        m == {
            "valor": 150,
            "estat": "none",
        }
        for m in metriques.values()
    )

    assert all(
        valor == 150
        for valor in informacio.values()
    )

    assert not incidencies


# -------------------------------------------------------------
# INCIDÈNCIES I INTEGRITAT
# -------------------------------------------------------------


def test_ordre_i_text_incidencies_legacy(
    dades, config_pc
):
    assignar_temperatura(
        dades, METRIC_CPU, 95
    )

    assignar_temperatura(
        dades, METRIC_NVME, 85
    )

    assignar_temperatura(
        dades, METRIC_ACPI, None
    )

    _, _, incidencies = avaluar_legacy(
        dades, config_pc
    )

    assert incidencies == [
        {
            "nivell": "groc",
            "missatge": (
                "Temperatura CPU elevada: 95.0 °C"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                "Temperatura NVMe crítica: 85.0 °C"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                "No s'ha pogut obtenir "
                "la temperatura ACPI"
            ),
        },
    ]


def test_conversio_independent_ordre_resultats(
    dades, config_pc
):
    assignar_temperatura(
        dades, METRIC_CPU, 95
    )

    assignar_temperatura(
        dades, METRIC_NVME, 85
    )

    resultats = avaluar(
        dades, config_pc
    )

    assert convertir(resultats) == convertir(
        tuple(reversed(resultats))
    )


def test_conversio_reutilitzable(
    dades, config_pc
):
    resultats = avaluar(
        dades, config_pc
    )

    primera = convertir(resultats)
    segona = convertir(resultats)

    assert primera == segona

    assert primera[0] is not segona[0]
    assert primera[1] is not segona[1]
    assert primera[2] is not segona[2]

    assert primera[0]["cpu_package"] is not (
        segona[0]["cpu_package"]
    )


def test_conversio_no_modifica_resultats(
    dades, config_pc
):
    resultats = avaluar(
        dades, config_pc
    )

    originals = deepcopy(resultats)

    convertir(resultats)

    assert resultats == originals


# -------------------------------------------------------------
# VALIDACIÓ FINAL I CONTRACTE DE PUBLICACIÓ
# -------------------------------------------------------------


import json
from itertools import product


@pytest.mark.parametrize(
    "clau,metric",
    [
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        False,
        "42.5",
        "",
        "invalid",
        [],
        {},
        (),
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_normalitzacio_sensor_deshabilitat(
    dades, config_pc, clau, metric, valor
):
    config_pc["temperatura"][clau][
        "enabled"
    ] = False

    assignar_temperatura(
        dades, metric, valor
    )

    resultats = avaluar(dades, config_pc)

    resultat = indexar(resultats)[metric]

    assert resultat.status is (
        EvaluationStatus.NOT_APPLICABLE
    )

    # El model comú preserva la dada original.
    assert resultat.value is valor

    metriques, informacio, incidencies = (
        convertir(resultats)
    )

    clau_legacy = CLAUS_LEGACY[metric]

    assert metriques[clau_legacy] == {
        "valor": None,
        "estat": "none",
    }

    assert informacio[
        f"{clau_legacy}_c"
    ] is None

    assert not incidencies


@pytest.mark.parametrize(
    "clau,metric",
    [
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [-10, 0, 42, 42.56789, 150],
)
def test_preserva_numeric_deshabilitat(
    dades, config_pc, clau, metric, valor
):
    config_pc["temperatura"][clau][
        "enabled"
    ] = False

    assignar_temperatura(
        dades, metric, valor
    )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    clau_legacy = CLAUS_LEGACY[metric]

    assert metriques[clau_legacy] == {
        "valor": valor,
        "estat": "none",
    }

    assert informacio[
        f"{clau_legacy}_c"
    ] == valor

    assert not incidencies


# -------------------------------------------------------------
# SERIALITZACIÓ JSON ESTRICTA
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "enabled",
    [True, False],
)
@pytest.mark.parametrize(
    "valor",
    [
        None,
        True,
        "invalid",
        [],
        {},
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_sortida_json_estricta(
    dades, config_pc, enabled, valor
):
    config_pc["temperatura"][
        "enabled"
    ] = enabled

    for metric in CLAUS_LEGACY:
        assignar_temperatura(
            dades, metric, valor
        )

    metriques, informacio, incidencies = (
        avaluar_legacy(dades, config_pc)
    )

    payload = {
        "metriques": metriques,
        "informacio": informacio,
        "incidencies": incidencies,
    }

    serialitzat = json.dumps(
        payload,
        allow_nan=False,
    )

    assert json.loads(serialitzat) == payload


# -------------------------------------------------------------
# COMBINACIONS D'APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "global_enabled,cpu,nvme,acpi",
    list(product(
        (True, False),
        repeat=4,
    )),
)
def test_combinacions_aplicabilitat(
    dades, config_pc,
    global_enabled, cpu, nvme, acpi,
):
    config = config_pc["temperatura"]

    config["enabled"] = global_enabled

    sensors = (
        ("cpu", METRIC_CPU, cpu),
        ("nvme", METRIC_NVME, nvme),
        ("acpi", METRIC_ACPI, acpi),
    )

    for clau, metric, enabled in sensors:

        config[clau]["enabled"] = enabled

        assignar_temperatura(
            dades, metric, 150
        )

    resultats = avaluar(dades, config_pc)

    index = indexar(resultats)

    metriques, _, incidencies = (
        convertir(resultats)
    )

    esperades = 0

    for _, metric, enabled in sensors:

        aplicable = (
            global_enabled and enabled
        )

        resultat = index[metric]

        clau_legacy = CLAUS_LEGACY[metric]

        if aplicable:

            esperades += 1

            assert resultat.status is (
                EvaluationStatus.EVALUATED
            )

            assert resultat.severity is (
                Severity.CRITICAL
            )

            assert metriques[clau_legacy][
                "estat"
            ] == "vermell"

        else:

            assert resultat.status is (
                EvaluationStatus.NOT_APPLICABLE
            )

            assert resultat.severity is None

            assert metriques[clau_legacy][
                "estat"
            ] == "none"

    assert len(incidencies) == esperades


# -------------------------------------------------------------
# LLINDARS PERSONALITZATS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "clau,metric",
    [
        ("cpu", METRIC_CPU),
        ("nvme", METRIC_NVME),
        ("acpi", METRIC_ACPI),
    ],
)
@pytest.mark.parametrize(
    "valor,severitat,estat",
    [
        (9.999, Severity.NORMAL, "verd"),
        (10, Severity.LOW, "groc"),
        (19.999, Severity.LOW, "groc"),
        (20, Severity.MEDIUM, "groc"),
        (29.999, Severity.MEDIUM, "groc"),
        (30, Severity.HIGH, "vermell"),
        (39.999, Severity.HIGH, "vermell"),
        (40, Severity.CRITICAL, "vermell"),
        (100, Severity.CRITICAL, "vermell"),
    ],
)
def test_llindars_personalitzats(
    dades, config_pc, clau, metric,
    valor, severitat, estat,
):
    config_pc["temperatura"][clau].update({
        "low": 10,
        "medium": 20,
        "high": 30,
        "critical": 40,
    })

    assignar_temperatura(
        dades, metric, valor
    )

    resultats = avaluar(dades, config_pc)

    assert indexar(resultats)[
        metric
    ].severity is severitat

    metriques, _, incidencies = (
        convertir(resultats)
    )

    assert metriques[
        CLAUS_LEGACY[metric]
    ]["estat"] == estat

    assert len(incidencies) == (
        0 if severitat is Severity.NORMAL
        else 1
    )
