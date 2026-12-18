"""Proves unitàries de l'avaluador comú del servei RRE."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
    carregar_config,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    Evaluator,
    RuleType,
    Severity,
)

from lgt_tic_supervisor.evaluators.rre import (
    METRIC_EXIT_CODE,
    METRIC_AGE,
    METRIC_EXIT_REASON,
    construir_regles_rre,
    avaluar_servei_rre,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)


@pytest.fixture
def config():
    return {
        "servei": "rre",
        "metriques": {
            "backup": {
                "enabled": True,
            },
        },
        "freshness": {
            "enabled": True,
            "low_hours": 26,
            "medium_hours": 38,
            "high_hours": 50,
            "critical_hours": 74,
        },
    }


# ============================================================
# CONFIGURACIÓ I CONSTRUCCIÓ DE REGLES
# ============================================================


def test_construccio_regles(config):
    regles = construir_regles_rre(config)

    assert isinstance(regles, tuple)
    assert len(regles) == 2

    backup, frescor = regles

    assert backup.rule_id == METRIC_EXIT_CODE
    assert backup.metric == METRIC_EXIT_CODE
    assert backup.rule_type is RuleType.DISCRETE
    assert backup.enabled is True

    assert {
        item.value: item.severity
        for item in backup.discrete_values
    } == {
        "success": Severity.NORMAL,
        "incomplete": Severity.MEDIUM,
        "error": Severity.HIGH,
    }

    assert frescor.rule_id == METRIC_AGE
    assert frescor.metric == METRIC_AGE
    assert frescor.rule_type is RuleType.UPPER
    assert frescor.enabled is True

    assert tuple(
        (item.severity, item.value)
        for item in frescor.thresholds
    ) == (
        (Severity.LOW, 26),
        (Severity.MEDIUM, 38),
        (Severity.HIGH, 50),
        (Severity.CRITICAL, 74),
    )


def test_configuracio_real():
    path = (
        Path(__file__).resolve().parents[1]
        / "conf"
        / "serveis"
        / "rre.yaml"
    )

    config = carregar_config(path)

    regles = construir_regles_rre(config)

    assert len(regles) == 2
    assert all(regla.enabled for regla in regles)


def test_configuracio_no_modificada(config):
    original = deepcopy(config)

    construir_regles_rre(config)

    assert config == original


@pytest.mark.parametrize(
    "valor",
    (None, [], "", 1, True),
)
def test_configuracio_invalida(valor):
    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(valor)


@pytest.mark.parametrize(
    "seccio",
    ("metriques", "freshness"),
)
def test_seccio_absent(config, seccio):
    del config[seccio]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "seccio",
    ("metriques", "freshness"),
)
@pytest.mark.parametrize(
    "valor",
    (None, [], "", 1, True),
)
def test_seccio_invalida(config, seccio, valor):
    config[seccio] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


def test_backup_absent(config):
    del config["metriques"]["backup"]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "valor",
    (None, [], "", 1, True),
)
def test_backup_invalid(config, valor):
    config["metriques"]["backup"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "seccio",
    ("backup", "freshness"),
)
@pytest.mark.parametrize(
    "valor",
    (None, 0, 1, "true", "false", [], {}),
)
def test_enabled_invalid(config, seccio, valor):
    cfg = (
        config["metriques"]["backup"]
        if seccio == "backup"
        else config["freshness"]
    )

    cfg["enabled"] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "seccio",
    ("backup", "freshness"),
)
def test_enabled_absent(config, seccio):
    cfg = (
        config["metriques"]["backup"]
        if seccio == "backup"
        else config["freshness"]
    )

    del cfg["enabled"]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


CAMPS_LLINDARS = (
    "low_hours",
    "medium_hours",
    "high_hours",
    "critical_hours",
)


@pytest.mark.parametrize("camp", CAMPS_LLINDARS)
def test_llindar_absent(config, camp):
    del config["freshness"][camp]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize("camp", CAMPS_LLINDARS)
@pytest.mark.parametrize(
    "valor",
    (
        None,
        True,
        False,
        0,
        -1,
        -0.5,
        "26",
        "",
        [],
        {},
        float("nan"),
        float("inf"),
        float("-inf"),
    ),
)
def test_llindar_invalid(config, camp, valor):
    config["freshness"][camp] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "valors",
    (
        (26, 26, 50, 74),
        (26, 38, 38, 74),
        (26, 38, 50, 50),
        (38, 26, 50, 74),
        (26, 50, 38, 74),
        (26, 38, 74, 50),
        (74, 50, 38, 26),
        (26, 26, 26, 26),
    ),
)
def test_llindars_no_creixents(config, valors):
    config["freshness"].update(
        dict(zip(CAMPS_LLINDARS, valors))
    )

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


def test_llindars_decimals(config):
    valors = (26.5, 38.5, 50.5, 74.5)

    config["freshness"].update(
        dict(zip(CAMPS_LLINDARS, valors))
    )

    _, frescor = construir_regles_rre(config)

    assert tuple(
        item.value
        for item in frescor.thresholds
    ) == valors


@pytest.mark.parametrize(
    "backup_enabled",
    (True, False),
)
@pytest.mark.parametrize(
    "freshness_enabled",
    (True, False),
)
def test_regles_habilitades(
    config,
    backup_enabled,
    freshness_enabled,
):
    config["metriques"]["backup"]["enabled"] = (
        backup_enabled
    )

    config["freshness"]["enabled"] = (
        freshness_enabled
    )

    backup, frescor = construir_regles_rre(config)

    assert backup.enabled is backup_enabled
    assert frescor.enabled is freshness_enabled


def test_llindars_invalids_amb_regla_deshabilitada(config):
    config["freshness"]["enabled"] = False
    config["freshness"]["low_hours"] = -1

    with pytest.raises(ErrorConfiguracio):
        construir_regles_rre(config)


@pytest.mark.parametrize(
    "valor, severitat",
    (
        ("success", Severity.NORMAL),
        ("incomplete", Severity.MEDIUM),
        ("error", Severity.HIGH),
    ),
)
def test_regla_discreta(config, valor, severitat):
    motor = Evaluator(construir_regles_rre(config))

    resultat = motor.evaluate(
        METRIC_EXIT_CODE,
        valor,
    )

    assert resultat.status is EvaluationStatus.EVALUATED
    assert resultat.severity is severitat


@pytest.mark.parametrize(
    "hores, severitat",
    (
        (0, Severity.NORMAL),
        (24, Severity.NORMAL),
        (25.999, Severity.NORMAL),
        (26, Severity.LOW),
        (37.999, Severity.LOW),
        (38, Severity.MEDIUM),
        (49.999, Severity.MEDIUM),
        (50, Severity.HIGH),
        (73.999, Severity.HIGH),
        (74, Severity.CRITICAL),
        (100, Severity.CRITICAL),
    ),
)
def test_regla_temporal(config, hores, severitat):
    motor = Evaluator(construir_regles_rre(config))

    resultat = motor.evaluate(
        METRIC_AGE,
        hores,
        unit="h",
    )

    assert resultat.status is EvaluationStatus.EVALUATED
    assert resultat.severity is severitat


def test_metrica_informativa_sense_regla(config):
    motor = Evaluator(construir_regles_rre(config))

    resultat = motor.evaluate(
        METRIC_EXIT_REASON,
        "Backup completat",
    )

    assert resultat.status is EvaluationStatus.NO_RULE
    assert resultat.severity is None
    assert resultat.value == "Backup completat"


# ============================================================
# AVALUACIÓ COMUNA DEL SERVEI RRE
# ============================================================


def dades_rre(
    exit_code=0,
    hores=24,
    exit_motiu="Backup completat",
):
    return {
        "exit_code": exit_code,
        "exit_motiu": exit_motiu,
        "timestamp": (
            (NOW - timedelta(hours=hores)).isoformat()
            if hores is not None
            else None
        ),
    }


def resultats_per_metrica(evaluation):
    return {
        result.metric: result
        for result in evaluation.results
    }


# ============================================================
# RESULTAT TÈCNIC DEL BACKUP
# ============================================================


@pytest.mark.parametrize(
    "codi, severitat",
    (
        (0, Severity.NORMAL),
        (70, Severity.MEDIUM),
        (130, Severity.MEDIUM),
        (1, Severity.HIGH),
        (2, Severity.HIGH),
        (69, Severity.HIGH),
        (71, Severity.HIGH),
        (129, Severity.HIGH),
        (131, Severity.HIGH),
        (255, Severity.HIGH),
        (-1, Severity.HIGH),
    ),
)
def test_resultat_backup(config, codi, severitat):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    resultats = resultats_per_metrica(evaluation)
    backup = resultats[METRIC_EXIT_CODE]

    assert backup.value == codi
    assert type(backup.value) is int
    assert backup.status is EvaluationStatus.EVALUATED
    assert backup.severity is severitat
    assert backup.unit is None

    assert evaluation.severity is severitat
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.available is True


@pytest.mark.parametrize(
    "codi",
    (
        None,
        True,
        False,
        0.0,
        70.0,
        130.0,
        "0",
        "70",
        "",
        [],
        {},
    ),
)
def test_codi_sortida_invalid(config, codi):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    backup = resultats_per_metrica(
        evaluation
    )[METRIC_EXIT_CODE]

    assert backup.value == codi
    assert type(backup.value) is type(codi)
    assert backup.status is EvaluationStatus.INVALID_DATA
    assert backup.severity is None
    assert backup.message

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert not evaluation.incidents


def test_codi_sortida_absent(config):
    dades = dades_rre()
    del dades["exit_code"]

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    backup = resultats_per_metrica(
        evaluation
    )[METRIC_EXIT_CODE]

    assert backup.value is None
    assert backup.status is EvaluationStatus.INVALID_DATA
    assert evaluation.quality is EvaluationQuality.PARTIAL


@pytest.mark.parametrize(
    "codi, severitat, missatge",
    (
        (
            70,
            Severity.MEDIUM,
            "Backup RRE no completat (exit_code 70)",
        ),
        (
            130,
            Severity.MEDIUM,
            "Backup RRE no completat (exit_code 130)",
        ),
        (
            1,
            Severity.HIGH,
            "Error en backup RRE (exit_code 1)",
        ),
    ),
)
def test_incidencia_backup(
    config,
    codi,
    severitat,
    missatge,
):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    assert len(evaluation.incidents) == 1

    incidencia = evaluation.incidents[0]

    assert incidencia.metric == METRIC_EXIT_CODE
    assert incidencia.severity is severitat
    assert incidencia.message == missatge


# ============================================================
# FRESCOR DEL RESULTAT
# ============================================================


@pytest.mark.parametrize(
    "hores, severitat",
    (
        (0, Severity.NORMAL),
        (12, Severity.NORMAL),
        (24, Severity.NORMAL),
        (25.999, Severity.NORMAL),
        (26, Severity.LOW),
        (37.999, Severity.LOW),
        (38, Severity.MEDIUM),
        (49.999, Severity.MEDIUM),
        (50, Severity.HIGH),
        (73.999, Severity.HIGH),
        (74, Severity.CRITICAL),
        (100, Severity.CRITICAL),
        (168, Severity.CRITICAL),
    ),
)
def test_frescor_resultat(config, hores, severitat):
    evaluation = avaluar_servei_rre(
        dades_rre(hores=hores),
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.value == pytest.approx(hores)
    assert frescor.unit == "h"
    assert frescor.status is EvaluationStatus.EVALUATED
    assert frescor.severity is severitat

    assert evaluation.severity is severitat
    assert evaluation.quality is EvaluationQuality.GOOD

    if severitat is Severity.NORMAL:
        assert not evaluation.incidents
    else:
        assert len(evaluation.incidents) == 1

        incidencia = evaluation.incidents[0]

        assert incidencia.metric == METRIC_AGE
        assert incidencia.severity is severitat
        assert incidencia.message == (
            f"Últim backup RRE fa {hores:.1f} hores"
        )


@pytest.mark.parametrize(
    "timestamp",
    (
        "2026-12-17T12:00:00Z",
        "2026-12-17T12:00:00+00:00",
        "2026-12-17T13:00:00+01:00",
        "2026-12-17T07:00:00-05:00",
        "2026-12-17T13:00:00+0100",
        datetime(
            2026, 12, 17, 12, 0,
            tzinfo=timezone.utc,
        ),
    ),
)
def test_timestamp_zona_horaria(config, timestamp):
    dades = dades_rre()
    dades["timestamp"] = timestamp

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.value == 24.0
    assert frescor.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD


@pytest.mark.parametrize(
    "timestamp",
    (
        None,
        "",
        " ",
        "timestamp-invalid",
        "2026-02-30T12:00:00Z",
        "2026-12-17",
        "2026-12-17T12:00:00",
        "2026-12-18T12:00:01Z",
        "2026-12-19T12:00:00Z",
        datetime(2026, 12, 17, 12, 0),
        0,
        123456789,
        True,
        False,
        [],
        {},
    ),
)
def test_timestamp_invalid(config, timestamp):
    dades = dades_rre()
    dades["timestamp"] = timestamp

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.value is None
    assert frescor.unit == "h"
    assert frescor.status is EvaluationStatus.INVALID_DATA
    assert frescor.severity is None
    assert frescor.message

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert not evaluation.incidents


def test_timestamp_absent(config):
    dades = dades_rre()
    del dades["timestamp"]

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.status is EvaluationStatus.INVALID_DATA
    assert frescor.message == (
        "El resultat RRE no conté timestamp"
    )


def test_frescor_sense_arrodoniment(config):
    evaluation = avaluar_servei_rre(
        dades_rre(hores=25.999),
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.value == pytest.approx(25.999)
    assert frescor.severity is Severity.NORMAL
    assert round(frescor.value, 1) == 26.0


def test_rellotge_determinista(config):
    dades = dades_rre(hores=24)

    primer = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    segon = avaluar_servei_rre(
        dades,
        config,
        now=NOW + timedelta(hours=2),
    )

    assert primer.severity is Severity.NORMAL
    assert segon.severity is Severity.LOW


# ============================================================
# MÈTRICA INFORMATIVA
# ============================================================


@pytest.mark.parametrize(
    "motiu",
    (
        None,
        "",
        "Backup completat",
        "Temps de còpia excedit",
        123,
        {},
        [],
    ),
)
def test_motiu_informatiu(config, motiu):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_motiu=motiu),
        config,
        now=NOW,
    )

    resultat = resultats_per_metrica(
        evaluation
    )[METRIC_EXIT_REASON]

    assert resultat.value == motiu
    assert resultat.status is EvaluationStatus.NO_RULE
    assert resultat.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert not evaluation.incidents


def test_motiu_absent(config):
    dades = dades_rre()
    del dades["exit_motiu"]

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    resultat = resultats_per_metrica(
        evaluation
    )[METRIC_EXIT_REASON]

    assert resultat.value is None
    assert resultat.status is EvaluationStatus.NO_RULE
    assert evaluation.quality is EvaluationQuality.GOOD


# ============================================================
# AGREGACIÓ DE SEVERITAT I QUALITAT
# ============================================================


@pytest.mark.parametrize(
    "codi, severitat_backup",
    (
        (0, Severity.NORMAL),
        (70, Severity.MEDIUM),
        (1, Severity.HIGH),
    ),
)
@pytest.mark.parametrize(
    "hores, severitat_frescor",
    (
        (24, Severity.NORMAL),
        (26, Severity.LOW),
        (38, Severity.MEDIUM),
        (50, Severity.HIGH),
        (74, Severity.CRITICAL),
    ),
)
def test_agregacio_severitat(
    config,
    codi,
    severitat_backup,
    hores,
    severitat_frescor,
):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi, hores=hores),
        config,
        now=NOW,
    )

    assert evaluation.severity is max(
        severitat_backup,
        severitat_frescor,
    )

    assert evaluation.quality is EvaluationQuality.GOOD

    esperades = sum(
        severitat is not Severity.NORMAL
        for severitat in (
            severitat_backup,
            severitat_frescor,
        )
    )

    assert len(evaluation.incidents) == esperades


@pytest.mark.parametrize(
    "codi, hores, severitat",
    (
        (None, 24, Severity.NORMAL),
        (None, 26, Severity.LOW),
        (None, 38, Severity.MEDIUM),
        (None, 50, Severity.HIGH),
        (None, 74, Severity.CRITICAL),
        (0, None, Severity.NORMAL),
        (70, None, Severity.MEDIUM),
        (1, None, Severity.HIGH),
    ),
)
def test_agregacio_qualitat_parcial(
    config,
    codi,
    hores,
    severitat,
):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi, hores=hores),
        config,
        now=NOW,
    )

    assert evaluation.severity is severitat
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.available is True

    assert len(evaluation.incidents) == (
        0 if severitat is Severity.NORMAL else 1
    )


def test_qualitat_insuficient(config):
    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=None, hores=None),
        config,
        now=NOW,
    )

    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.available is True
    assert not evaluation.incidents


# ============================================================
# DISPONIBILITAT
# ============================================================


@pytest.mark.parametrize(
    "dades",
    (None, {}, [], "", 0, True),
)
def test_servei_no_disponible(config, dades):
    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert not evaluation.incidents


def test_servei_disponible_sense_dades_avaluables(config):
    evaluation = avaluar_servei_rre(
        {"exit_motiu": "Sense resultat"},
        config,
        now=NOW,
    )

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT


# ============================================================
# MÈTRIQUES DESHABILITADES
# ============================================================


@pytest.mark.parametrize("codi", (0, 70, 1, None, True))
def test_backup_deshabilitat(config, codi):
    config["metriques"]["backup"]["enabled"] = False

    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    backup = resultats_per_metrica(
        evaluation
    )[METRIC_EXIT_CODE]

    assert backup.value == codi
    assert backup.status is EvaluationStatus.NO_RULE
    assert backup.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert not evaluation.incidents


@pytest.mark.parametrize(
    "hores",
    (24, 26, 50, 74, None, -1),
)
def test_frescor_deshabilitada(config, hores):
    config["freshness"]["enabled"] = False

    evaluation = avaluar_servei_rre(
        dades_rre(hores=hores),
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.status is EvaluationStatus.NO_RULE
    assert frescor.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert not evaluation.incidents


def test_totes_regles_deshabilitades(config):
    config["metriques"]["backup"]["enabled"] = False
    config["freshness"]["enabled"] = False

    evaluation = avaluar_servei_rre(
        dades_rre(exit_code=1, hores=100),
        config,
        now=NOW,
    )

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert not evaluation.incidents

    assert all(
        resultat.status is EvaluationStatus.NO_RULE
        for resultat in evaluation.results
    )


# ============================================================
# CONTRACTE I IMMUTABILITAT
# ============================================================


def test_contracte_avaluacio_comuna(config):
    evaluation = avaluar_servei_rre(
        dades_rre(),
        config,
        now=NOW,
    )

    assert evaluation.service == "rre"

    assert isinstance(evaluation.results, tuple)

    assert tuple(
        resultat.metric
        for resultat in evaluation.results
    ) == (
        METRIC_EXIT_CODE,
        METRIC_AGE,
        METRIC_EXIT_REASON,
    )


def test_avaluacio_no_modifica_dades_ni_config(config):
    dades = dades_rre(exit_code=70, hores=74)

    dades_originals = deepcopy(dades)
    config_original = deepcopy(config)

    avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    assert dades == dades_originals
    assert config == config_original


@pytest.mark.parametrize(
    "timestamp",
    (
        "0001-01-01T00:00:00+01:00",
        "9999-12-31T23:59:59-01:00",
    ),
)
def test_timestamp_fora_rang_utc(config, timestamp):
    dades = dades_rre()
    dades["timestamp"] = timestamp

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    frescor = resultats_per_metrica(
        evaluation
    )[METRIC_AGE]

    assert frescor.status is EvaluationStatus.INVALID_DATA
    assert frescor.severity is None
    assert frescor.value is None
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.severity is Severity.NORMAL
