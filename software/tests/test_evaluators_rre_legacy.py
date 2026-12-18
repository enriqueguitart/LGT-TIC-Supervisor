"""Proves de compatibilitat legacy del servei RRE."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from lgt_tic_supervisor.configuration.loader import carregar_config

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    Severity,
)

from lgt_tic_supervisor.evaluators.rre import (
    avaluar_rre,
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


def validar_estat_global(resultat, esperat):
    assert resultat["estat"] == esperat

    assert resultat["metriques"]["estat"] == {
        "valor": esperat,
        "unitat": None,
        "estat": esperat,
    }


# ============================================================
# RESULTAT TÈCNIC DEL BACKUP
# ============================================================


@pytest.mark.parametrize(
    "codi, estat",
    (
        (0, "verd"),
        (70, "groc"),
        (130, "groc"),
        (1, "vermell"),
        (2, "vermell"),
        (255, "vermell"),
        (-1, "vermell"),
    ),
)
def test_resultat_backup(config, codi, estat):
    resultat = avaluar_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, estat)

    assert resultat["metriques"]["backup"] == {
        "valor": codi,
        "unitat": None,
        "estat": estat,
        "motiu": "Backup completat",
    }

    assert len(resultat["incidencies"]) == (
        0 if estat == "verd" else 1
    )


@pytest.mark.parametrize(
    "codi",
    (
        None,
        True,
        False,
        0.0,
        70.0,
        "0",
        "70",
        "",
        [],
        {},
    ),
)
def test_codi_invalid(config, codi):
    resultat = avaluar_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    backup = resultat["metriques"]["backup"]

    assert backup["valor"] == codi
    assert type(backup["valor"]) is type(codi)
    assert backup["estat"] == "vermell"

    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": (
                "Codi de sortida RRE invàlid o absent"
            ),
        },
    ]


@pytest.mark.parametrize(
    "codi, nivell, missatge",
    (
        (
            70,
            "groc",
            "Backup RRE no completat (exit_code 70)",
        ),
        (
            130,
            "groc",
            "Backup RRE no completat (exit_code 130)",
        ),
        (
            1,
            "vermell",
            "Error en backup RRE (exit_code 1)",
        ),
    ),
)
def test_missatge_backup(
    config,
    codi,
    nivell,
    missatge,
):
    resultat = avaluar_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    assert resultat["incidencies"] == [
        {
            "nivell": nivell,
            "missatge": missatge,
        },
    ]


# ============================================================
# FRESCOR DEL RESULTAT
# ============================================================


@pytest.mark.parametrize(
    "hores, estat",
    (
        (0, "verd"),
        (24, "verd"),
        (25.999, "verd"),
        (26, "groc"),
        (37.999, "groc"),
        (38, "groc"),
        (49.999, "groc"),
        (50, "vermell"),
        (73.999, "vermell"),
        (74, "vermell"),
        (100, "vermell"),
    ),
)
def test_frescor(config, hores, estat):
    dades = dades_rre(hores=hores)

    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    validar_estat_global(resultat, estat)

    assert resultat["metriques"]["frescor"] == {
        "valor": round(hores, 1),
        "valor_formatat": f"{hores:.1f} h",
        "unitat": "h",
        "estat": estat,
        "timestamp": dades["timestamp"],
    }

    if estat == "verd":
        assert resultat["incidencies"] == []

    else:
        assert resultat["incidencies"] == [
            {
                "nivell": estat,
                "missatge": (
                    f"Últim backup RRE fa "
                    f"{hores:.1f} hores"
                ),
            },
        ]


@pytest.mark.parametrize(
    "timestamp",
    (
        None,
        "",
        " ",
        "timestamp-invalid",
        "2026-02-30T12:00:00Z",
        "2026-12-17T12:00:00",
        "2026-12-18T12:00:01Z",
        "2026-12-19T12:00:00Z",
        0,
        True,
        False,
        [],
        {},
    ),
)
def test_timestamp_invalid(config, timestamp):
    dades = dades_rre()
    dades["timestamp"] = timestamp

    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert resultat["metriques"]["frescor"] == {
        "valor": None,
        "valor_formatat": None,
        "unitat": "h",
        "estat": "vermell",
        "timestamp": timestamp if timestamp else None,
    }

    assert len(resultat["incidencies"]) == 1

    incidencia = resultat["incidencies"][0]

    assert incidencia["nivell"] == "vermell"
    assert incidencia["missatge"]


def test_timestamp_absent(config):
    dades = dades_rre()
    del dades["timestamp"]

    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": (
                "El resultat RRE no conté timestamp"
            ),
        },
    ]


def test_arrodoniment_no_altera_estat(config):
    resultat = avaluar_rre(
        dades_rre(hores=25.999),
        config,
        now=NOW,
    )

    frescor = resultat["metriques"]["frescor"]

    assert frescor["valor"] == 26.0
    assert frescor["valor_formatat"] == "26.0 h"
    assert frescor["estat"] == "verd"

    validar_estat_global(resultat, "verd")


# ============================================================
# AGREGACIÓ LEGACY
# ============================================================


@pytest.mark.parametrize(
    "codi, estat_backup",
    (
        (0, "verd"),
        (70, "groc"),
        (1, "vermell"),
    ),
)
@pytest.mark.parametrize(
    "hores, estat_frescor",
    (
        (24, "verd"),
        (26, "groc"),
        (38, "groc"),
        (50, "vermell"),
        (74, "vermell"),
    ),
)
def test_agregacio(
    config,
    codi,
    estat_backup,
    hores,
    estat_frescor,
):
    resultat = avaluar_rre(
        dades_rre(exit_code=codi, hores=hores),
        config,
        now=NOW,
    )

    prioritats = {
        "verd": 0,
        "groc": 1,
        "vermell": 2,
    }

    esperat = max(
        (estat_backup, estat_frescor),
        key=prioritats.get,
    )

    validar_estat_global(resultat, esperat)

    assert resultat["metriques"]["backup"]["estat"] == (
        estat_backup
    )

    assert resultat["metriques"]["frescor"]["estat"] == (
        estat_frescor
    )

    assert len(resultat["incidencies"]) == sum(
        estat != "verd"
        for estat in (estat_backup, estat_frescor)
    )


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
def test_qualitat_parcial_legacy_vermell(
    config,
    codi,
    hores,
    severitat,
):
    dades = dades_rre(
        exit_code=codi,
        hores=hores,
    )

    evaluation = avaluar_servei_rre(
        dades,
        config,
        now=NOW,
    )

    assert evaluation.severity is severitat
    assert evaluation.quality is EvaluationQuality.PARTIAL

    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert len(resultat["incidencies"]) == (
        len(evaluation.incidents) + 1
    )


def test_dues_anomalies_operatives(config):
    resultat = avaluar_rre(
        dades_rre(exit_code=70, hores=74),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": (
                "Backup RRE no completat (exit_code 70)"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                "Últim backup RRE fa 74.0 hores"
            ),
        },
    ]


def test_anomalia_operativa_i_dada_invalida(config):
    resultat = avaluar_rre(
        dades_rre(exit_code=70, hores=None),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": (
                "Backup RRE no completat (exit_code 70)"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                "El resultat RRE no conté timestamp"
            ),
        },
    ]


# ============================================================
# DISPONIBILITAT
# ============================================================


@pytest.mark.parametrize(
    "dades",
    (None, {}, [], "", 0, True),
)
def test_servei_no_disponible(config, dades):
    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert len(resultat["incidencies"]) == 2

    assert resultat["metriques"]["backup"]["valor"] is None
    assert resultat["metriques"]["frescor"]["valor"] is None

    assert resultat["metriques"]["backup"]["estat"] == (
        "vermell"
    )

    assert resultat["metriques"]["frescor"]["estat"] == (
        "vermell"
    )


def test_qualitat_insuficient(config):
    resultat = avaluar_rre(
        dades_rre(exit_code=None, hores=None),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "vermell")

    assert len(resultat["incidencies"]) == 2


# ============================================================
# MÈTRIQUES DESHABILITADES
# ============================================================


@pytest.mark.parametrize(
    "codi",
    (0, 70, 1, None, True),
)
def test_backup_deshabilitat(config, codi):
    config["metriques"]["backup"]["enabled"] = False

    resultat = avaluar_rre(
        dades_rre(exit_code=codi),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "verd")

    assert "backup" not in resultat["metriques"]
    assert "frescor" in resultat["metriques"]
    assert resultat["incidencies"] == []


@pytest.mark.parametrize(
    "hores",
    (24, 26, 50, 74, None, -1),
)
def test_frescor_deshabilitada(config, hores):
    config["freshness"]["enabled"] = False

    resultat = avaluar_rre(
        dades_rre(hores=hores),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "verd")

    assert "frescor" not in resultat["metriques"]
    assert "backup" in resultat["metriques"]
    assert resultat["incidencies"] == []


def test_totes_metriques_deshabilitades(config):
    config["metriques"]["backup"]["enabled"] = False
    config["freshness"]["enabled"] = False

    resultat = avaluar_rre(
        dades_rre(exit_code=1, hores=100),
        config,
        now=NOW,
    )

    assert resultat == {
        "estat": "vermell",
        "incidencies": [],
        "metriques": {
            "estat": {
                "valor": "vermell",
                "unitat": None,
                "estat": "vermell",
            },
        },
    }


# ============================================================
# CONTRACTE DE SORTIDA
# ============================================================


def test_contracte_sortida(config):
    resultat = avaluar_rre(
        dades_rre(),
        config,
        now=NOW,
    )

    assert resultat == {
        "estat": "verd",
        "incidencies": [],
        "metriques": {
            "backup": {
                "valor": 0,
                "unitat": None,
                "estat": "verd",
                "motiu": "Backup completat",
            },
            "frescor": {
                "valor": 24.0,
                "valor_formatat": "24.0 h",
                "unitat": "h",
                "estat": "verd",
                "timestamp": (
                    "2026-12-17T12:00:00+00:00"
                ),
            },
            "estat": {
                "valor": "verd",
                "unitat": None,
                "estat": "verd",
            },
        },
    }


@pytest.mark.parametrize(
    "motiu",
    (None, "", "Backup completat", 123, [], {}),
)
def test_conservacio_motiu(config, motiu):
    resultat = avaluar_rre(
        dades_rre(exit_motiu=motiu),
        config,
        now=NOW,
    )

    assert resultat["metriques"]["backup"]["motiu"] == motiu


def test_conservacio_timestamp_original(config):
    dades = dades_rre()
    dades["timestamp"] = "2026-12-17T13:00:00+01:00"

    resultat = avaluar_rre(
        dades,
        config,
        now=NOW,
    )

    frescor = resultat["metriques"]["frescor"]

    assert frescor["valor"] == 24.0
    assert frescor["timestamp"] == dades["timestamp"]


def test_configuracio_real():
    path = (
        Path(__file__).resolve().parents[1]
        / "conf"
        / "serveis"
        / "rre.yaml"
    )

    config = carregar_config(path)

    resultat = avaluar_rre(
        dades_rre(),
        config,
        now=NOW,
    )

    validar_estat_global(resultat, "verd")


def test_no_modifica_dades_ni_config(config):
    dades = dades_rre(exit_code=70, hores=74)

    dades_originals = deepcopy(dades)
    config_original = deepcopy(config)

    avaluar_rre(dades, config, now=NOW)

    assert dades == dades_originals
    assert config == config_original
