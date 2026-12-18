"""Proves del model comú d'avaluació de les eines."""

from copy import deepcopy

import pytest

from lgt_tic_supervisor.evaluators.eines import (
    ErrorDadesEines,
    ErrorDisponibilitatEines,
    validar_dades_eines,
)


def crear_eina(resultat="ok"):
    return {
        "nom": "Antigravity IDE",
        "versio": "2.8.0",
        "resultat": resultat,
        "darrera_copia_correcta": "2026-12-18T08:00:00Z",
        "canvis": True,
        "errors": [],
    }


def crear_recollida():
    return {
        "disponible": True,
        "error": None,
        "dades": {
            "schema_version": 1,
            "equip": "asterix",
            "resultat": "ok",
            "darrera_execucio": "2026-12-18T08:00:00Z",
            "resum": {
                "total": 1,
                "correctes": 1,
                "errors": 0,
            },
            "eines": {
                "antigravity": crear_eina(),
            },
        },
    }


@pytest.fixture
def recollida():
    return crear_recollida()


def test_document_valid(recollida):
    assert validar_dades_eines(recollida) == recollida["dades"]


def test_document_no_modificat(recollida):
    original = deepcopy(recollida)

    validar_dades_eines(recollida)

    assert recollida == original


@pytest.mark.parametrize(
    "valor",
    [None, [], "", 0, True],
)
def test_recollida_invalida(valor):
    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(valor)


def test_recollida_no_disponible():
    with pytest.raises(ErrorDisponibilitatEines):
        validar_dades_eines({
            "disponible": False,
            "error": "Error SSH",
        })


@pytest.mark.parametrize(
    "valor",
    [None, 0, 1, "true", [], {}],
)
def test_disponibilitat_invalida(recollida, valor):
    recollida["disponible"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, [], "", 0, True],
)
def test_document_invalid(recollida, valor):
    recollida["dades"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, True, False, 0, 2, "1", 1.0],
)
def test_versio_invalida(recollida, valor):
    recollida["dades"]["schema_version"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, "", "unknown", "OK", 0, True, [], {}],
)
def test_resultat_global_invalid(recollida, valor):
    recollida["dades"]["resultat"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, "", " ", 0, True, [], {}],
)
def test_execucio_invalida(recollida, valor):
    recollida["dades"]["darrera_execucio"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, {}, [], "", 0, True],
)
def test_inventari_invalid(recollida, valor):
    recollida["dades"]["eines"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, "", " ", 0, True],
)
def test_identificador_invalid(recollida, valor):
    recollida["dades"]["eines"] = {
        valor: crear_eina(),
    }

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, [], "", 0, True],
)
def test_estructura_eina_invalida(recollida, valor):
    recollida["dades"]["eines"]["antigravity"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, "", " ", 0, True, [], {}],
)
def test_nom_eina_invalid(recollida, valor):
    eina = recollida["dades"]["eines"]["antigravity"]
    eina["nom"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, "", "parcial", "unknown", 0, True],
)
def test_resultat_eina_invalid(recollida, valor):
    eina = recollida["dades"]["eines"]["antigravity"]
    eina["resultat"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    ["", " ", 0, True, [], {}],
)
def test_copia_invalida(recollida, valor):
    eina = recollida["dades"]["eines"]["antigravity"]
    eina["darrera_copia_correcta"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


def test_eina_sense_copia(recollida):
    eina = recollida["dades"]["eines"]["antigravity"]
    eina["darrera_copia_correcta"] = None

    validar_dades_eines(recollida)


def test_resultat_global_inconsistent(recollida):
    recollida["dades"]["resultat"] = "error"

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


def test_resultat_parcial_valid(recollida):
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina("error")
    dades["resultat"] = "parcial"
    dades["resum"] = {
        "total": 2,
        "correctes": 1,
        "errors": 1,
    }

    validar_dades_eines(recollida)


def test_resultat_error_valid(recollida):
    dades = recollida["dades"]

    dades["eines"]["antigravity"]["resultat"] = "error"
    dades["resultat"] = "error"
    dades["resum"] = {
        "total": 1,
        "correctes": 0,
        "errors": 1,
    }

    validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "valor",
    [None, [], "", 0, True],
)
def test_resum_invalid(recollida, valor):
    recollida["dades"]["resum"] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "camp",
    ["total", "correctes", "errors"],
)
@pytest.mark.parametrize(
    "valor",
    [None, True, False, -1, "1", 1.0, [], {}],
)
def test_comptador_invalid(recollida, camp, valor):
    recollida["dades"]["resum"][camp] = valor

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


@pytest.mark.parametrize(
    "camp",
    ["total", "correctes", "errors"],
)
def test_comptador_inconsistent(recollida, camp):
    recollida["dades"]["resum"][camp] += 1

    with pytest.raises(ErrorDadesEines):
        validar_dades_eines(recollida)


# -------------------------------------------------------------
# TRACTAMENT TEMPORAL
# -------------------------------------------------------------


from datetime import datetime, timezone, timedelta
from dataclasses import FrozenInstanceError

from lgt_tic_supervisor.evaluators.eines import (
    AntiguitatsEines,
    calcular_antiguitats_eines,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)


def timestamp(hores):
    return (
        NOW - timedelta(hours=hores)
    ).isoformat()


def calcular(recollida, *, now=NOW):
    dades = validar_dades_eines(recollida)

    return calcular_antiguitats_eines(
        dades,
        now=now,
    )


def test_antiguitats_correctes(recollida):
    resultat = calcular(recollida)

    assert isinstance(
        resultat, AntiguitatsEines
    )

    assert resultat.execution_age_hours == 4.0

    assert resultat.copy_ages == (
        ("antigravity", 4.0),
    )


@pytest.mark.parametrize(
    "hores",
    [
        0,
        0.1,
        1,
        29.999,
        30,
        35.999,
        36,
        47.999,
        48,
        71.999,
        72,
        100,
    ],
)
def test_antiguitat_sense_arrodoniment(
    recollida, hores
):
    dades = recollida["dades"]

    dades["darrera_execucio"] = timestamp(hores)

    dades["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(hores)

    resultat = calcular(recollida)

    assert resultat.execution_age_hours == (
        pytest.approx(hores)
    )

    assert dict(resultat.copy_ages)[
        "antigravity"
    ] == pytest.approx(hores)


def test_antiguitats_independents(recollida):
    dades = recollida["dades"]

    dades["darrera_execucio"] = timestamp(1)

    dades["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(40)

    resultat = calcular(recollida)

    assert resultat.execution_age_hours == 1

    assert dict(resultat.copy_ages)[
        "antigravity"
    ] == 40


def test_antiguitats_diverses_eines(recollida):
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina()
    dades["eines"]["freecad"][
        "darrera_copia_correcta"
    ] = timestamp(20)

    dades["resum"]["total"] = 2
    dades["resum"]["correctes"] = 2

    resultat = calcular(recollida)

    assert dict(resultat.copy_ages) == {
        "antigravity": 4.0,
        "freecad": 20.0,
    }


def test_eina_sense_antiguitat(recollida):
    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = None

    resultat = calcular(recollida)

    assert resultat.copy_ages == (
        ("antigravity", None),
    )


@pytest.mark.parametrize(
    "valor",
    [
        "2026-12-18T08:00:00Z",
        "2026-12-18T08:00:00+00:00",
        "2026-12-18T09:00:00+01:00",
        "2026-12-18T03:00:00-05:00",
    ],
)
def test_normalitzacio_zones_horaries(
    recollida, valor
):
    recollida["dades"][
        "darrera_execucio"
    ] = valor

    resultat = calcular(recollida)

    assert resultat.execution_age_hours == 4


@pytest.mark.parametrize(
    "hores",
    [-0.001, -0.05, -0.099, -0.1],
)
def test_data_futura_dins_tolerancia(
    recollida, hores
):
    dades = recollida["dades"]

    dades["darrera_execucio"] = timestamp(hores)

    dades["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(hores)

    resultat = calcular(recollida)

    assert resultat.execution_age_hours == 0

    assert resultat.copy_ages == (
        ("antigravity", 0.0),
    )


@pytest.mark.parametrize(
    "hores",
    [-0.1001, -0.2, -1, -24],
)
def test_execucio_futura_invalida(
    recollida, hores
):
    recollida["dades"][
        "darrera_execucio"
    ] = timestamp(hores)

    with pytest.raises(
        ErrorDadesEines,
        match="darrera_execucio",
    ):
        calcular(recollida)


@pytest.mark.parametrize(
    "hores",
    [-0.1001, -0.2, -1, -24],
)
def test_copia_futura_invalida(
    recollida, hores
):
    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(hores)

    with pytest.raises(
        ErrorDadesEines,
        match="antigravity.darrera_copia_correcta",
    ):
        calcular(recollida)


@pytest.mark.parametrize(
    "valor",
    [
        "invalid",
        "2026-13-18T08:00:00Z",
        "2026-02-30T08:00:00Z",
        "2026-12-18T08:00:00",
        "2026-12-18",
    ],
)
def test_timestamp_execucio_invalid(
    recollida, valor
):
    recollida["dades"][
        "darrera_execucio"
    ] = valor

    with pytest.raises(
        ErrorDadesEines,
        match="darrera_execucio",
    ):
        calcular(recollida)


@pytest.mark.parametrize(
    "valor",
    [
        "invalid",
        "2026-13-18T08:00:00Z",
        "2026-02-30T08:00:00Z",
        "2026-12-18T08:00:00",
        "2026-12-18",
    ],
)
def test_timestamp_copia_invalid(
    recollida, valor
):
    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = valor

    with pytest.raises(
        ErrorDadesEines,
        match="antigravity.darrera_copia_correcta",
    ):
        calcular(recollida)


def test_referencia_temporal_injectable(
    recollida
):
    primer = calcular(
        recollida,
        now=NOW,
    )

    segon = calcular(
        recollida,
        now=NOW + timedelta(hours=10),
    )

    assert segon.execution_age_hours == (
        primer.execution_age_hours + 10
    )

    assert dict(segon.copy_ages)[
        "antigravity"
    ] == 14


def test_referencia_sense_zona_horaria(
    recollida
):
    with pytest.raises(ValueError):
        calcular(
            recollida,
            now=NOW.replace(tzinfo=None),
        )


def test_resultat_temporal_immutable(recollida):
    resultat = calcular(recollida)

    with pytest.raises(FrozenInstanceError):
        resultat.execution_age_hours = 100


def test_calcul_temporal_no_modifica_dades(
    recollida
):
    original = deepcopy(recollida)

    calcular(recollida)

    assert recollida == original


def test_document_temporal_parcialment_invalid(
    recollida
):
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina()

    dades["eines"]["freecad"][
        "darrera_copia_correcta"
    ] = "invalid"

    dades["resum"]["total"] = 2
    dades["resum"]["correctes"] = 2

    with pytest.raises(
        ErrorDadesEines,
        match="freecad.darrera_copia_correcta",
    ):
        calcular(recollida)


# -------------------------------------------------------------
# AVALUACIÓ COMUNA
# -------------------------------------------------------------


from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    Evaluator,
    Severity,
    build_service_evaluation,
)

from lgt_tic_supervisor.evaluators.eines import (
    ResultatEines,
    avaluar_eines_comu,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_EINES_STATUS,
    METRIC_EINES_AGE,
    METRIC_TOOL_STATUS,
    METRIC_TOOL_COPY_STATUS,
    METRIC_TOOL_COPY_AGE,
    construir_regles_pc_asterix,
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


@pytest.fixture
def motor(config_pc):
    return Evaluator(
        construir_regles_pc_asterix(config_pc)
    )


def avaluar(recollida, motor, *, enabled=True):
    return avaluar_eines_comu(
        recollida,
        motor,
        enabled=enabled,
        now=NOW,
    )


def indexar(resultat):
    return {
        (r.metric, r.instance): r
        for r in resultat.results
    }


def resumir(resultat):
    return build_service_evaluation(
        service="pc-asterix",
        results=resultat.results,
        available=resultat.disponible,
    )


def test_avaluacio_comuna_correcta(
    recollida, motor
):
    resultat = avaluar(recollida, motor)

    assert isinstance(resultat, ResultatEines)
    assert resultat.disponible
    assert resultat.error is None
    assert len(resultat.results) == 5

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in resultat.results
    )

    assert all(
        r.severity is Severity.NORMAL
        for r in resultat.results
    )

    resum = resumir(resultat)

    assert resum.severity is Severity.NORMAL
    assert resum.quality is EvaluationQuality.GOOD
    assert not resum.incidents


def test_identificadors_metriques(
    recollida, motor
):
    resultats = indexar(
        avaluar(recollida, motor)
    )

    assert set(resultats) == {
        (METRIC_EINES_STATUS, None),
        (METRIC_EINES_AGE, None),
        (METRIC_TOOL_STATUS, "antigravity"),
        (METRIC_TOOL_COPY_STATUS, "antigravity"),
        (METRIC_TOOL_COPY_AGE, "antigravity"),
    }


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (0, Severity.NORMAL),
        (29.999, Severity.NORMAL),
        (30, Severity.LOW),
        (35.999, Severity.LOW),
        (36, Severity.MEDIUM),
        (47.999, Severity.MEDIUM),
        (48, Severity.HIGH),
        (71.999, Severity.HIGH),
        (72, Severity.CRITICAL),
        (100, Severity.CRITICAL),
    ],
)
@pytest.mark.parametrize(
    "metric",
    [
        METRIC_EINES_AGE,
        METRIC_TOOL_COPY_AGE,
    ],
)
def test_avaluacio_frescor(
    recollida, motor, hores, severitat, metric
):
    dades = recollida["dades"]

    if metric == METRIC_EINES_AGE:
        dades["darrera_execucio"] = timestamp(hores)
        instancia = None

    else:
        dades["eines"]["antigravity"][
            "darrera_copia_correcta"
        ] = timestamp(hores)

        instancia = "antigravity"

    resultat = avaluar(recollida, motor)

    metrica = indexar(resultat)[
        (metric, instancia)
    ]

    assert metrica.severity is severitat
    assert metrica.value == pytest.approx(hores)
    assert metrica.unit == "h"

    assert resumir(resultat).severity is severitat


def test_error_global(recollida, motor):
    dades = recollida["dades"]

    dades["resultat"] = "error"

    dades["eines"]["antigravity"][
        "resultat"
    ] = "error"

    dades["resum"] = {
        "total": 1,
        "correctes": 0,
        "errors": 1,
    }

    resultat = avaluar(recollida, motor)
    resultats = indexar(resultat)

    assert resultats[
        (METRIC_EINES_STATUS, None)
    ].severity is Severity.HIGH

    assert resultats[
        (METRIC_TOOL_STATUS, "antigravity")
    ].severity is Severity.MEDIUM

    assert resumir(resultat).severity is Severity.HIGH


def test_resultat_parcial(recollida, motor):
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina("error")

    dades["resultat"] = "parcial"

    dades["resum"] = {
        "total": 2,
        "correctes": 1,
        "errors": 1,
    }

    resultat = avaluar(recollida, motor)
    resultats = indexar(resultat)

    assert len(resultat.results) == 8

    assert resultats[
        (METRIC_EINES_STATUS, None)
    ].severity is Severity.MEDIUM

    assert resultats[
        (METRIC_TOOL_STATUS, "freecad")
    ].severity is Severity.MEDIUM

    assert resultats[
        (METRIC_TOOL_STATUS, "antigravity")
    ].severity is Severity.NORMAL


def test_sense_copia_correcta(recollida, motor):
    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = None

    resultat = avaluar(recollida, motor)
    resultats = indexar(resultat)

    copia = resultats[
        (METRIC_TOOL_COPY_STATUS, "antigravity")
    ]

    frescor = resultats[
        (METRIC_TOOL_COPY_AGE, "antigravity")
    ]

    assert copia.value is False
    assert copia.severity is Severity.HIGH

    assert frescor.value is None
    assert frescor.severity is None
    assert frescor.status is (
        EvaluationStatus.NOT_APPLICABLE
    )

    resum = resumir(resultat)

    assert resum.severity is Severity.HIGH
    assert resum.quality is EvaluationQuality.GOOD
    assert len(resum.incidents) == 1


def test_copia_antiga_execucio_recent(
    recollida, motor
):
    dades = recollida["dades"]

    dades["darrera_execucio"] = timestamp(1)

    dades["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(73)

    resultat = avaluar(recollida, motor)
    resultats = indexar(resultat)

    assert resultats[
        (METRIC_EINES_AGE, None)
    ].severity is Severity.NORMAL

    assert resultats[
        (METRIC_TOOL_COPY_AGE, "antigravity")
    ].severity is Severity.CRITICAL

    assert resumir(resultat).severity is (
        Severity.CRITICAL
    )


def test_document_no_disponible(motor):
    resultat = avaluar(
        {
            "disponible": False,
            "error": "Error SSH",
        },
        motor,
    )

    assert not resultat.disponible
    assert resultat.error
    assert resultat.dades is None
    assert resultat.antiguitats is None

    assert len(resultat.results) == 1

    metrica = resultat.results[0]

    assert metrica.metric == METRIC_EINES_STATUS
    assert metrica.status is EvaluationStatus.INVALID_DATA
    assert metrica.severity is None

    resum = resumir(resultat)

    assert resum.severity is None
    assert resum.quality is EvaluationQuality.INSUFFICIENT
    assert not resum.incidents


def test_document_inconsistent(recollida, motor):
    recollida["dades"]["resum"]["total"] = 2

    resultat = avaluar(recollida, motor)

    assert not resultat.disponible
    assert resultat.error

    assert len(resultat.results) == 1

    assert resultat.results[0].status is (
        EvaluationStatus.INVALID_DATA
    )

    assert not resumir(resultat).incidents


def test_document_temporal_invalid_sense_incidencies(
    recollida, motor
):
    dades = recollida["dades"]

    dades["darrera_execucio"] = timestamp(100)

    dades["eines"]["freecad"] = crear_eina()

    dades["eines"]["freecad"][
        "darrera_copia_correcta"
    ] = "invalid"

    dades["resum"]["total"] = 2
    dades["resum"]["correctes"] = 2

    resultat = avaluar(recollida, motor)

    assert not resultat.disponible
    assert len(resultat.results) == 1

    assert resultat.results[0].status is (
        EvaluationStatus.INVALID_DATA
    )

    assert not resumir(resultat).incidents


def test_avaluacio_deshabilitada(config_pc):
    config_pc["eines"]["enabled"] = False

    motor = Evaluator(
        construir_regles_pc_asterix(config_pc)
    )

    resultat = avaluar(
        None,
        motor,
        enabled=False,
    )

    assert len(resultat.results) == 2
    assert resultat.error is None

    assert all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in resultat.results
    )

    assert not resumir(resultat).incidents


@pytest.mark.parametrize(
    "valor",
    [None, 0, 1, "true", [], {}],
)
def test_avaluacio_enabled_invalid(
    recollida, motor, valor
):
    with pytest.raises(TypeError):
        avaluar(
            recollida,
            motor,
            enabled=valor,
        )


def test_avaluacio_no_modifica_dades(
    recollida, motor
):
    original = deepcopy(recollida)

    avaluar(recollida, motor)

    assert recollida == original


def test_informacio_complementaria(
    recollida, motor
):
    resultat = avaluar(recollida, motor)

    assert resultat.dades == recollida["dades"]

    assert resultat.antiguitats.execution_age_hours == 4

    assert resultat.antiguitats.copy_ages == (
        ("antigravity", 4.0),
    )


def test_incidencia_identifica_eina(
    recollida, motor
):
    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = timestamp(80)

    resultat = avaluar(recollida, motor)

    incidencies = resumir(resultat).incidents

    assert len(incidencies) == 1

    incidencia = incidencies[0]

    assert incidencia.metric == METRIC_TOOL_COPY_AGE
    assert incidencia.instance == "antigravity"
    assert incidencia.severity is Severity.CRITICAL
    assert "Antigravity IDE" in incidencia.message
