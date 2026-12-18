"""Proves de l'avaluador del servei PC Asterix."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    ServiceEvaluation,
    Severity,
)

from lgt_tic_supervisor.evaluators import pc_asterix

from lgt_tic_supervisor.evaluators.pc_asterix import (
    ResultatPCAsterix,
    _avaluar_pc_complet,
    avaluar_servei_pc,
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
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)

PERSONAL = "/home/enric/Personal"
PROJECTES = "/home/enric/Projectes"


def timestamp(hores):
    return (
        NOW - timedelta(hours=hores)
    ).isoformat()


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
        "low_hours": low,
        "medium_hours": medium,
        "high_hours": high,
        "critical_hours": critical,
    }


@pytest.fixture
def config():
    return {
        "servei": "pc-asterix",
        "host": "asterix",
        "usuari": "enric",
        "temperatura": {
            "enabled": True,
            "cpu": temperatura(80, 90, 100, 105),
            "nvme": temperatura(60, 65, 70, 80),
            "acpi": temperatura(50, 55, 60, 70),
        },
        "kopia": {
            "enabled": True,
            "freshness": freshness(6, 7, 8, 12),
        },
        "eines": {
            "enabled": True,
            "freshness": freshness(30, 36, 48, 72),
        },
    }


@pytest.fixture
def dades():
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
        "kopia": {
            "snapshots": [
                {
                    "id": "personal-01",
                    "source": {"path": PERSONAL},
                    "startTime": timestamp(4),
                },
                {
                    "id": "projectes-01",
                    "source": {"path": PROJECTES},
                    "startTime": timestamp(5),
                },
            ],
        },
        "eines": {
            "disponible": True,
            "error": None,
            "dades": {
                "schema_version": 1,
                "equip": "asterix",
                "resultat": "ok",
                "darrera_execucio": timestamp(4),
                "resum": {
                    "total": 1,
                    "correctes": 1,
                    "errors": 0,
                },
                "eines": {
                    "antigravity": {
                        "nom": "Antigravity IDE",
                        "versio": "2.8.0",
                        "resultat": "ok",
                        "darrera_copia_correcta": timestamp(5),
                        "canvis": True,
                        "errors": [],
                    },
                },
            },
        },
    }


def avaluar(dades, config):
    return avaluar_servei_pc(
        dades,
        config,
        now=NOW,
    )


def indexar(evaluation):
    return {
        (r.metric, r.instance): r
        for r in evaluation.results
    }


# -------------------------------------------------------------
# CONTRACTE COMÚ
# -------------------------------------------------------------


def test_resultat_comu_correcte(dades, config):
    evaluation = avaluar(dades, config)

    assert isinstance(evaluation, ServiceEvaluation)
    assert evaluation.service == "pc-asterix"
    assert evaluation.available is True
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.severity is Severity.NORMAL
    assert not evaluation.incidents
    assert len(evaluation.results) == 11

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in evaluation.results
    )


def test_resultat_complet(dades, config):
    resultat = _avaluar_pc_complet(
        dades,
        config,
        now=NOW,
    )

    assert isinstance(resultat, ResultatPCAsterix)
    assert len(resultat.temperatures) == 3
    assert len(resultat.kopia.results) == 3
    assert len(resultat.eines.results) == 5

    assert resultat.kopia.disponible
    assert resultat.eines.disponible

    assert resultat.evaluation.results == (
        *resultat.temperatures,
        *resultat.kopia.results,
        *resultat.eines.results,
    )


def test_interficies_equivalents(dades, config):
    complet = _avaluar_pc_complet(
        dades,
        config,
        now=NOW,
    )

    assert avaluar(dades, config) == complet.evaluation


def test_identificadors_metriques(dades, config):
    evaluation = avaluar(dades, config)

    assert set(indexar(evaluation)) == {
        (METRIC_CPU, None),
        (METRIC_NVME, None),
        (METRIC_ACPI, None),
        (METRIC_KOPIA_STATUS, None),
        (METRIC_KOPIA_AGE, PERSONAL),
        (METRIC_KOPIA_AGE, PROJECTES),
        (METRIC_EINES_STATUS, None),
        (METRIC_EINES_AGE, None),
        (METRIC_TOOL_STATUS, "antigravity"),
        (METRIC_TOOL_COPY_STATUS, "antigravity"),
        (METRIC_TOOL_COPY_AGE, "antigravity"),
    }


def test_sense_metriques_duplicades(dades, config):
    evaluation = avaluar(dades, config)

    assert len(indexar(evaluation)) == len(
        evaluation.results
    )


# -------------------------------------------------------------
# VALORS I REFERÈNCIA TEMPORAL
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "metric,instance,valor",
    [
        (METRIC_CPU, None, 42.5),
        (METRIC_NVME, None, 38.2),
        (METRIC_ACPI, None, 31.0),
        (METRIC_KOPIA_AGE, PERSONAL, 4),
        (METRIC_KOPIA_AGE, PROJECTES, 5),
        (METRIC_EINES_AGE, None, 4),
        (METRIC_TOOL_COPY_AGE, "antigravity", 5),
    ],
)
def test_valors_resultants(
    dades, config, metric, instance, valor,
):
    resultats = indexar(avaluar(dades, config))

    assert resultats[
        (metric, instance)
    ].value == pytest.approx(valor)


def test_referencia_temporal_compartida(dades, config):
    evaluation = avaluar_servei_pc(
        dades,
        config,
        now=NOW + timedelta(hours=2),
    )

    resultats = indexar(evaluation)

    assert resultats[
        (METRIC_KOPIA_AGE, PERSONAL)
    ].value == pytest.approx(6)

    assert resultats[
        (METRIC_EINES_AGE, None)
    ].value == pytest.approx(6)

    assert resultats[
        (METRIC_TOOL_COPY_AGE, "antigravity")
    ].value == pytest.approx(7)


def test_referencia_temporal_offset(dades, config):
    referencia = NOW.astimezone(
        timezone(timedelta(hours=2))
    )

    assert avaluar_servei_pc(
        dades,
        config,
        now=referencia,
    ) == avaluar(dades, config)


def test_referencia_temporal_sense_zona(dades, config):
    with pytest.raises(ValueError):
        avaluar_servei_pc(
            dades,
            config,
            now=NOW.replace(tzinfo=None),
        )


# -------------------------------------------------------------
# DISPONIBILITAT I QUALITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "entrada",
    [None, {}, [], (), "", 42, True],
)
def test_servei_no_disponible(entrada, config):
    evaluation = avaluar(entrada, config)

    assert evaluation.available is False

    assert evaluation.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert evaluation.severity is None
    assert not evaluation.incidents


@pytest.mark.parametrize(
    "component",
    ["temperatures", "kopia", "eines"],
)
def test_component_absent(dades, config, component):
    dades.pop(component)

    evaluation = avaluar(dades, config)

    assert evaluation.available is True

    assert evaluation.quality is (
        EvaluationQuality.PARTIAL
    )

    assert evaluation.severity is Severity.NORMAL
    assert not evaluation.incidents


def test_tots_components_absents(config):
    evaluation = avaluar(
        {"host": "asterix"},
        config,
    )

    assert evaluation.available is True

    assert evaluation.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert evaluation.severity is None
    assert not evaluation.incidents


# -------------------------------------------------------------
# AGREGACIÓ DE SEVERITATS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor,severitat",
    [
        (42, Severity.NORMAL),
        (80, Severity.LOW),
        (90, Severity.MEDIUM),
        (100, Severity.HIGH),
        (105, Severity.CRITICAL),
    ],
)
def test_severitat_global(
    dades, config, valor, severitat,
):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = valor

    evaluation = avaluar(dades, config)

    assert evaluation.severity is severitat
    assert evaluation.quality is EvaluationQuality.GOOD

    assert len(evaluation.incidents) == (
        0 if severitat is Severity.NORMAL else 1
    )


def test_severitats_components_combinades(dades, config):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = 85

    dades["kopia"]["snapshots"][0][
        "startTime"
    ] = timestamp(9)

    dades["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(72)

    evaluation = avaluar(dades, config)

    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.GOOD

    assert {
        incident.severity
        for incident in evaluation.incidents
    } == {
        Severity.LOW,
        Severity.HIGH,
        Severity.CRITICAL,
    }


def test_anomalia_i_dades_invalides(dades, config):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = 85

    dades["kopia"] = None

    evaluation = avaluar(dades, config)

    assert evaluation.severity is Severity.LOW
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert len(evaluation.incidents) == 1


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "component,metrics",
    [
        (
            "temperatura",
            {METRIC_CPU, METRIC_NVME, METRIC_ACPI},
        ),
        (
            "kopia",
            {METRIC_KOPIA_STATUS, METRIC_KOPIA_AGE},
        ),
        (
            "eines",
            {METRIC_EINES_STATUS, METRIC_EINES_AGE},
        ),
    ],
)
def test_component_deshabilitat(
    dades, config, component, metrics,
):
    config[component]["enabled"] = False

    evaluation = avaluar(dades, config)

    resultats = [
        r for r in evaluation.results
        if r.metric in metrics
    ]

    assert resultats

    assert all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in resultats
    )

    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.severity is Severity.NORMAL
    assert not evaluation.incidents


def test_tots_components_deshabilitats(dades, config):
    for component in ("temperatura", "kopia", "eines"):
        config[component]["enabled"] = False

    evaluation = avaluar(dades, config)

    assert evaluation.available is True
    assert evaluation.severity is None

    assert evaluation.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in evaluation.results
    )

    assert not evaluation.incidents


# -------------------------------------------------------------
# CONFIGURACIÓ I INTEGRITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "entrada",
    [None, {}, [], "", 42, True],
)
def test_configuracio_invalida(dades, entrada):
    with pytest.raises(ErrorConfiguracio):
        avaluar(dades, entrada)


def test_no_modifica_dades_ni_configuracio(dades, config):
    dades_originals = deepcopy(dades)
    config_original = deepcopy(config)

    avaluar(dades, config)

    assert dades == dades_originals
    assert config == config_original


def test_avaluacio_repetible(dades, config):
    assert avaluar(dades, config) == avaluar(
        dades, config
    )


# -------------------------------------------------------------
# ORQUESTRACIÓ DELS COMPONENTS
# -------------------------------------------------------------


def test_motor_compartit_i_execucio_unica(
    dades, config, monkeypatch,
):
    motors = []
    referencies = []
    crides = []

    temperatures_original = (
        pc_asterix.avaluar_temperatures_comu
    )

    kopia_original = pc_asterix.avaluar_kopia_comu
    eines_original = pc_asterix.avaluar_eines_comu

    def temperatures(dades, config, motor):
        crides.append("temperatures")
        motors.append(motor)

        return temperatures_original(
            dades, config, motor
        )

    def kopia(dades, motor, *, enabled, now):
        crides.append("kopia")
        motors.append(motor)
        referencies.append(now)

        return kopia_original(
            dades,
            motor,
            enabled=enabled,
            now=now,
        )

    def eines(dades, motor, *, enabled, now):
        crides.append("eines")
        motors.append(motor)
        referencies.append(now)

        return eines_original(
            dades,
            motor,
            enabled=enabled,
            now=now,
        )

    monkeypatch.setattr(
        pc_asterix,
        "avaluar_temperatures_comu",
        temperatures,
    )

    monkeypatch.setattr(
        pc_asterix,
        "avaluar_kopia_comu",
        kopia,
    )

    monkeypatch.setattr(
        pc_asterix,
        "avaluar_eines_comu",
        eines,
    )

    avaluar(dades, config)

    assert crides == [
        "temperatures",
        "kopia",
        "eines",
    ]

    assert len(motors) == 3
    assert motors[0] is motors[1] is motors[2]

    assert len(referencies) == 2
    assert referencies[0] is referencies[1]
    assert referencies[0] == NOW


def test_construccio_motor_unica(
    dades, config, monkeypatch,
):
    motors = []
    constructor = pc_asterix.Evaluator

    def crear_motor(regles):
        motor = constructor(regles)
        motors.append(motor)
        return motor

    monkeypatch.setattr(
        pc_asterix,
        "Evaluator",
        crear_motor,
    )

    avaluar(dades, config)

    assert len(motors) == 1


# -------------------------------------------------------------
# CONVERSIÓ LEGACY DEL SERVEI
# -------------------------------------------------------------


import json

from lgt_tic_supervisor.evaluators.pc_asterix import (
    convertir_pc_legacy,
)


def avaluar_legacy(dades, config):
    return convertir_pc_legacy(
        _avaluar_pc_complet(
            dades,
            config,
            now=NOW,
        )
    )


COLORS_LEGACY = {
    Severity.NORMAL: "verd",
    Severity.LOW: "groc",
    Severity.MEDIUM: "groc",
    Severity.HIGH: "vermell",
    Severity.CRITICAL: "vermell",
}


def test_contracte_legacy(dades, config):
    resultat = avaluar_legacy(dades, config)

    assert set(resultat) == {
        "estat",
        "incidencies",
        "metriques",
        "informacio",
    }

    assert set(resultat["metriques"]) == {
        "cpu_package",
        "nvme",
        "acpi",
        "eines",
        "incidencies",
    }

    assert set(resultat["informacio"]) == {
        "cpu_package_c",
        "nvme_c",
        "acpi_c",
        "kopia",
        "eines",
    }


def test_resultat_legacy_correcte(dades, config):
    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "verd"
    assert not resultat["incidencies"]

    assert resultat["metriques"] == {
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
        "eines": {
            "valor": 1,
            "estat": "verd",
        },
        "incidencies": {
            "valor": 0,
            "estat": "verd",
        },
    }


def test_informacio_temperatures_legacy(
    dades, config,
):
    informacio = avaluar_legacy(
        dades, config
    )["informacio"]

    assert informacio["cpu_package_c"] == 42.5
    assert informacio["nvme_c"] == 38.2
    assert informacio["acpi_c"] == 31.0


def test_informacio_kopia_legacy(dades, config):
    informacio = avaluar_legacy(
        dades, config
    )["informacio"]

    assert informacio["kopia"] == {
        PERSONAL: {
            "estat": "verd",
            "antiguitat_hores": 4,
            "snapshot_id": "personal-01",
        },
        PROJECTES: {
            "estat": "verd",
            "antiguitat_hores": 5,
            "snapshot_id": "projectes-01",
        },
    }


def test_informacio_eines_legacy(dades, config):
    informacio = avaluar_legacy(
        dades, config
    )["informacio"]["eines"]

    assert informacio["estat"] == "verd"
    assert informacio["disponible"] is True
    assert informacio["resultat"] == "ok"
    assert informacio["total"] == 1
    assert informacio["correctes"] == 1
    assert informacio["errors"] == 0

    assert informacio["eines"][
        "antigravity"
    ]["estat"] == "verd"


# -------------------------------------------------------------
# CONVERSIÓ DE SEVERITATS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor,severitat",
    [
        (42, Severity.NORMAL),
        (80, Severity.LOW),
        (90, Severity.MEDIUM),
        (100, Severity.HIGH),
        (105, Severity.CRITICAL),
    ],
)
def test_severitat_cpu_legacy(
    dades, config, valor, severitat,
):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = valor

    resultat = avaluar_legacy(dades, config)

    estat = COLORS_LEGACY[severitat]

    assert resultat["estat"] == estat

    assert resultat["metriques"][
        "cpu_package"
    ]["estat"] == estat

    assert len(resultat["incidencies"]) == (
        0 if severitat is Severity.NORMAL else 1
    )


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (4, Severity.NORMAL),
        (6, Severity.LOW),
        (7, Severity.MEDIUM),
        (8, Severity.HIGH),
        (12, Severity.CRITICAL),
    ],
)
def test_severitat_kopia_legacy(
    dades, config, hores, severitat,
):
    dades["kopia"]["snapshots"][0][
        "startTime"
    ] = timestamp(hores)

    resultat = avaluar_legacy(dades, config)

    estat = COLORS_LEGACY[severitat]

    assert resultat["estat"] == estat

    assert resultat["informacio"]["kopia"][
        PERSONAL
    ]["estat"] == estat

    assert len(resultat["incidencies"]) == (
        0 if severitat is Severity.NORMAL else 1
    )


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (5, Severity.NORMAL),
        (30, Severity.LOW),
        (36, Severity.MEDIUM),
        (48, Severity.HIGH),
        (72, Severity.CRITICAL),
    ],
)
def test_severitat_eines_legacy(
    dades, config, hores, severitat,
):
    dades["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(hores)

    resultat = avaluar_legacy(dades, config)

    estat = COLORS_LEGACY[severitat]

    assert resultat["estat"] == estat

    assert resultat["metriques"][
        "eines"
    ]["estat"] == estat

    assert len(resultat["incidencies"]) == (
        0 if severitat is Severity.NORMAL else 1
    )


# -------------------------------------------------------------
# QUALITAT I DISPONIBILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "component",
    ["temperatures", "kopia", "eines"],
)
def test_component_absent_legacy(
    dades, config, component,
):
    dades.pop(component)

    comu = avaluar(dades, config)
    legacy = avaluar_legacy(dades, config)

    assert comu.severity is Severity.NORMAL
    assert comu.quality is EvaluationQuality.PARTIAL

    assert legacy["estat"] == "vermell"
    assert legacy["incidencies"]


@pytest.mark.parametrize(
    "entrada",
    [None, {}, [], (), "", 42, True],
)
def test_servei_no_disponible_legacy(
    entrada, config,
):
    resultat = avaluar_legacy(
        entrada, config
    )

    assert resultat["estat"] == "vermell"

    assert resultat["metriques"][
        "incidencies"
    ]["valor"] == len(resultat["incidencies"])

    assert resultat["informacio"]["kopia"] == {}

    assert resultat["informacio"]["eines"][
        "disponible"
    ] is False


def test_qualitat_parcial_kopia_legacy(
    dades, config,
):
    dades["kopia"]["snapshots"].append({
        "id": "invalid",
        "source": {"path": PERSONAL},
        "startTime": "invalid",
    })

    comu = avaluar(dades, config)
    legacy = avaluar_legacy(dades, config)

    assert comu.severity is Severity.NORMAL
    assert comu.quality is EvaluationQuality.PARTIAL

    assert legacy["estat"] == "groc"
    assert len(legacy["incidencies"]) == 1


def test_origen_kopia_invalid_legacy(
    dades, config,
):
    dades["kopia"]["snapshots"][1][
        "startTime"
    ] = "invalid"

    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "vermell"

    assert resultat["informacio"]["kopia"][
        PROJECTES
    ] == {
        "estat": "vermell",
        "antiguitat_hores": None,
        "snapshot_id": None,
    }


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "component",
    ["temperatura", "kopia", "eines"],
)
def test_component_deshabilitat_legacy(
    dades, config, component,
):
    config[component]["enabled"] = False

    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "verd"
    assert not resultat["incidencies"]

    if component == "temperatura":
        for metric in ("cpu_package", "nvme", "acpi"):
            assert resultat["metriques"][
                metric
            ]["estat"] == "none"

    elif component == "kopia":
        assert resultat["informacio"]["kopia"] == {}

    else:
        assert resultat["metriques"][
            "eines"
        ]["estat"] == "none"


def test_tots_components_deshabilitats_legacy(
    dades, config,
):
    for component in ("temperatura", "kopia", "eines"):
        config[component]["enabled"] = False

    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "vermell"
    assert not resultat["incidencies"]

    assert resultat["metriques"]["incidencies"] == {
        "valor": 0,
        "estat": "vermell",
    }


# -------------------------------------------------------------
# AGREGACIÓ I ORDRE D'INCIDÈNCIES
# -------------------------------------------------------------


def test_incidencies_sense_duplicats(
    dades, config,
):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = 85

    dades["kopia"]["snapshots"][0][
        "startTime"
    ] = timestamp(9)

    dades["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(72)

    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "vermell"

    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": (
                "Temperatura CPU elevada: 85.0 °C"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                f"Backup Kopia de {PERSONAL} "
                "fa 9.0 hores"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                "Sincronitzador d'eines: "
                "darrera execucio fa 72.0 hores"
            ),
        },
    ]

    assert resultat["metriques"]["incidencies"] == {
        "valor": 3,
        "estat": "vermell",
    }


def test_estat_global_no_disminueix(dades, config):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = 105

    dades["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(30)

    resultat = avaluar_legacy(dades, config)

    assert resultat["estat"] == "vermell"

    assert [
        i["nivell"]
        for i in resultat["incidencies"]
    ] == ["vermell", "groc"]


# -------------------------------------------------------------
# INTEGRITAT I SERIALITZACIÓ
# -------------------------------------------------------------


def test_conversio_no_modifica_model_comu(
    dades, config,
):
    resultat = _avaluar_pc_complet(
        dades, config, now=NOW
    )

    original = deepcopy(resultat)

    convertir_pc_legacy(resultat)

    assert resultat == original


def test_conversio_reutilitzable(dades, config):
    resultat = _avaluar_pc_complet(
        dades, config, now=NOW
    )

    primera = convertir_pc_legacy(resultat)
    segona = convertir_pc_legacy(resultat)

    assert primera == segona
    assert primera is not segona

    assert primera["metriques"] is not (
        segona["metriques"]
    )

    assert primera["incidencies"] is not (
        segona["incidencies"]
    )


@pytest.mark.parametrize(
    "situacio",
    [
        "correcte",
        "temperatures_invalides",
        "kopia_invalid",
        "eines_invalides",
        "no_disponible",
        "deshabilitat",
    ],
)
def test_serialitzacio_json_legacy(
    dades, config, situacio,
):
    if situacio == "temperatures_invalides":
        dades["temperatures"][
            "coretemp-isa-0000"
        ]["Package id 0"]["temp1_input"] = float("nan")

    elif situacio == "kopia_invalid":
        dades["kopia"] = None

    elif situacio == "eines_invalides":
        dades["eines"] = None

    elif situacio == "no_disponible":
        dades = None

    elif situacio == "deshabilitat":
        for component in ("temperatura", "kopia", "eines"):
            config[component]["enabled"] = False

    resultat = avaluar_legacy(dades, config)

    serialitzat = json.dumps(
        resultat,
        allow_nan=False,
    )

    assert json.loads(serialitzat) == resultat


# -------------------------------------------------------------
# PUNT D'ENTRADA OPERATIU I CONFIGURACIÓ
# -------------------------------------------------------------


from pathlib import Path

import yaml

from lgt_tic_supervisor.evaluators.pc_asterix import (
    avaluar_pc,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    construir_regles_pc_asterix,
)


@pytest.fixture
def config_operativa():
    path = (
        Path(__file__).resolve().parents[1]
        / "conf"
        / "serveis"
        / "pc-asterix.yaml"
    )

    return yaml.safe_load(path.read_text())


def test_configuracio_operativa_valida(
    config_operativa,
):
    regles = construir_regles_pc_asterix(
        config_operativa
    )

    assert len(regles) == 10
    assert all(r.enabled for r in regles)


def test_configuracio_operativa_equivalent(
    config_operativa, config,
):
    assert construir_regles_pc_asterix(
        config_operativa
    ) == construir_regles_pc_asterix(config)


@pytest.mark.parametrize(
    "sensor,llindars",
    [
        ("cpu", (80, 90, 100, 105)),
        ("nvme", (60, 65, 70, 80)),
        ("acpi", (50, 55, 60, 70)),
    ],
)
def test_llindars_temperatura_operatius(
    config_operativa, sensor, llindars,
):
    seccio = config_operativa[
        "temperatura"
    ][sensor]

    assert tuple(
        seccio[clau]
        for clau in (
            "low",
            "medium",
            "high",
            "critical",
        )
    ) == llindars

    assert "warning" not in seccio


@pytest.mark.parametrize(
    "component,llindars",
    [
        ("kopia", (6, 7, 8, 12)),
        ("eines", (30, 36, 48, 72)),
    ],
)
def test_llindars_frescor_operatius(
    config_operativa, component, llindars,
):
    seccio = config_operativa[
        component
    ]["freshness"]

    assert tuple(
        seccio[clau]
        for clau in (
            "low_hours",
            "medium_hours",
            "high_hours",
            "critical_hours",
        )
    ) == llindars

    assert "warning_hours" not in seccio


def test_punt_entrada_public(dades, config):
    assert avaluar_pc(
        dades,
        config,
        now=NOW,
    ) == avaluar_legacy(dades, config)


def test_punt_entrada_configuracio_operativa(
    dades, config_operativa,
):
    resultat = avaluar_pc(
        dades,
        config_operativa,
        now=NOW,
    )

    assert resultat["estat"] == "verd"
    assert not resultat["incidencies"]


def test_model_comu_configuracio_operativa(
    dades, config_operativa,
):
    resultat = avaluar_servei_pc(
        dades,
        config_operativa,
        now=NOW,
    )

    assert resultat.severity is Severity.NORMAL
    assert resultat.quality is EvaluationQuality.GOOD
    assert resultat.available is True
    assert len(resultat.results) == 11


@pytest.mark.parametrize(
    "valor,estat",
    [
        (42, "verd"),
        (80, "groc"),
        (90, "groc"),
        (100, "vermell"),
        (105, "vermell"),
    ],
)
def test_punt_entrada_severitats(
    dades, config_operativa, valor, estat,
):
    dades["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = valor

    resultat = avaluar_pc(
        dades,
        config_operativa,
        now=NOW,
    )

    assert resultat["estat"] == estat


def test_punt_entrada_dos_arguments(
    dades, config, monkeypatch,
):
    class RellotgeFix(datetime):

        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return NOW.replace(tzinfo=None)

            return NOW.astimezone(tz)

    monkeypatch.setattr(
        pc_asterix,
        "datetime",
        RellotgeFix,
    )

    assert avaluar_pc(
        dades, config
    ) == avaluar_legacy(dades, config)


def test_punt_entrada_orquestracio_unica(
    dades, config, monkeypatch,
):
    crides = []

    original = pc_asterix._avaluar_pc_complet

    def executar(dades, config, *, now=None):
        crides.append(now)

        return original(
            dades,
            config,
            now=now,
        )

    monkeypatch.setattr(
        pc_asterix,
        "_avaluar_pc_complet",
        executar,
    )

    avaluar_pc(dades, config, now=NOW)

    assert crides == [NOW]


def test_punt_entrada_conversio_unica(
    dades, config, monkeypatch,
):
    crides = []

    original = pc_asterix.convertir_pc_legacy

    def convertir(resultat):
        crides.append(resultat)

        return original(resultat)

    monkeypatch.setattr(
        pc_asterix,
        "convertir_pc_legacy",
        convertir,
    )

    avaluar_pc(dades, config, now=NOW)

    assert len(crides) == 1


@pytest.mark.parametrize(
    "component",
    ["temperatura", "kopia", "eines"],
)
def test_punt_entrada_configuracio_invalida(
    dades, config, component,
):
    config.pop(component)

    with pytest.raises(ErrorConfiguracio):
        avaluar_pc(
            dades,
            config,
            now=NOW,
        )


def test_rebuig_configuracio_antiga(
    dades, config,
):
    config["kopia"]["freshness"] = {
        "warning_hours": 6,
        "critical_hours": 8,
    }

    with pytest.raises(ErrorConfiguracio):
        avaluar_pc(
            dades,
            config,
            now=NOW,
        )
