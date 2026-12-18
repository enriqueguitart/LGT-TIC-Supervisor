"""Compatibilitat legacy del model comú d'eines."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    Evaluator,
    Severity,
)

from lgt_tic_supervisor.evaluators.eines import (
    _construir_motor_eines_legacy,
    avaluar_eines,
    avaluar_eines_comu,
    convertir_eines_legacy,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_EINES_AGE,
    METRIC_TOOL_COPY_AGE,
    construir_regles_eines,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)

CONFIG_LEGACY = {
    "enabled": True,
    "freshness": {
        "warning_hours": 30,
        "critical_hours": 48,
    },
}

CONFIG_COMU = {
    "enabled": True,
    "freshness": {
        "low_hours": 30,
        "medium_hours": 36,
        "high_hours": 48,
        "critical_hours": 72,
    },
}


def timestamp(hores):
    return (
        NOW - timedelta(hours=hores)
    ).isoformat()


def crear_eina(
    hores=1,
    resultat="ok",
    nom="Antigravity IDE",
):
    return {
        "nom": nom,
        "versio": "2.8.0",
        "resultat": resultat,
        "darrera_copia_correcta": timestamp(hores),
        "canvis": True,
        "errors": [],
    }


def crear_recollida(
    hores_execucio=1,
    hores_copia=1,
):
    return {
        "disponible": True,
        "error": None,
        "dades": {
            "schema_version": 1,
            "equip": "asterix",
            "resultat": "ok",
            "darrera_execucio": timestamp(
                hores_execucio
            ),
            "resum": {
                "total": 1,
                "correctes": 1,
                "errors": 0,
            },
            "eines": {
                "antigravity": crear_eina(
                    hores_copia
                ),
            },
        },
    }


def convertir(resultat):
    incidencies = []

    def marcar(nivell, missatge):
        incidencies.append(
            (nivell, missatge)
        )

    informacio = convertir_eines_legacy(
        resultat,
        marcar,
    )

    return informacio, incidencies


def avaluar(recollida, config=None):
    if config is None:
        config = deepcopy(CONFIG_LEGACY)

    motor = _construir_motor_eines_legacy(
        config
    )

    resultat = avaluar_eines_comu(
        recollida,
        motor,
        enabled=config.get("enabled", True),
        now=NOW,
    )

    return convertir(resultat)


# -------------------------------------------------------------
# CONFIGURACIÓ I LLINDARS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores,estat",
    [
        (0, "verd"),
        (29.999, "verd"),
        (30, "groc"),
        (35.999, "groc"),
        (36, "groc"),
        (47.999, "groc"),
        (48, "vermell"),
        (71.999, "vermell"),
        (72, "vermell"),
        (100, "vermell"),
    ],
)
@pytest.mark.parametrize(
    "config",
    [CONFIG_LEGACY, CONFIG_COMU],
)
def test_equivalencia_colors(
    hores, estat, config
):
    informacio, _ = avaluar(
        crear_recollida(hores, hores),
        deepcopy(config),
    )

    assert informacio["estat"] == estat

    assert informacio["eines"][
        "antigravity"
    ]["estat"] == estat


@pytest.mark.parametrize(
    "hores,estat",
    [
        (0, "verd"),
        (9.999, "verd"),
        (10, "groc"),
        (19.999, "groc"),
        (20, "vermell"),
        (100, "vermell"),
    ],
)
def test_llindars_legacy_personalitzats(
    hores, estat
):
    config = {
        "enabled": True,
        "freshness": {
            "warning_hours": 10,
            "critical_hours": 20,
        },
    }

    informacio, _ = avaluar(
        crear_recollida(hores, hores),
        config,
    )

    assert informacio["estat"] == estat

    assert informacio["eines"][
        "antigravity"
    ]["estat"] == estat


@pytest.mark.parametrize(
    "hores,estat",
    [
        (29, "verd"),
        (30, "groc"),
        (48, "vermell"),
    ],
)
def test_llindars_per_defecte(
    hores, estat
):
    informacio, _ = avaluar(
        crear_recollida(hores, hores),
        {},
    )

    assert informacio["estat"] == estat


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (29, Severity.NORMAL),
        (30, Severity.LOW),
        (36, Severity.MEDIUM),
        (48, Severity.HIGH),
        (72, Severity.CRITICAL),
    ],
)
@pytest.mark.parametrize(
    "metric",
    [
        METRIC_EINES_AGE,
        METRIC_TOOL_COPY_AGE,
    ],
)
def test_format_nou_cinc_severitats(
    hores, severitat, metric
):
    motor = _construir_motor_eines_legacy(
        deepcopy(CONFIG_COMU)
    )

    resultat = motor.evaluate(
        metric,
        hores,
    )

    assert resultat.severity is severitat


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (29, Severity.NORMAL),
        (30, Severity.LOW),
        (36, Severity.LOW),
        (48, Severity.HIGH),
        (72, Severity.HIGH),
    ],
)
@pytest.mark.parametrize(
    "metric",
    [
        METRIC_EINES_AGE,
        METRIC_TOOL_COPY_AGE,
    ],
)
def test_format_antic_dos_llindars(
    hores, severitat, metric
):
    motor = _construir_motor_eines_legacy(
        deepcopy(CONFIG_LEGACY)
    )

    assert motor.evaluate(
        metric, hores
    ).severity is severitat


@pytest.mark.parametrize(
    "config",
    [
        None,
        [],
        "",
        {"enabled": None},
        {"enabled": 1},
        {"enabled": "true"},
        {"freshness": None},
        {"freshness": []},
        {"freshness": {"warning_hours": True}},
        {"freshness": {"warning_hours": 0}},
        {"freshness": {"warning_hours": -1}},
        {"freshness": {"warning_hours": "30"}},
        {"freshness": {"warning_hours": float("nan")}},
        {"freshness": {"warning_hours": float("inf")}},
        {"freshness": {"critical_hours": True}},
        {"freshness": {"critical_hours": 0}},
        {"freshness": {"critical_hours": -1}},
        {"freshness": {"critical_hours": "48"}},
        {"freshness": {"critical_hours": float("nan")}},
        {"freshness": {"critical_hours": float("inf")}},
        {
            "freshness": {
                "warning_hours": 48,
                "critical_hours": 48,
            },
        },
        {
            "freshness": {
                "warning_hours": 50,
                "critical_hours": 48,
            },
        },
        {
            "freshness": {
                "warning_hours": 30,
                "low_hours": 30,
                "medium_hours": 36,
                "high_hours": 48,
                "critical_hours": 72,
            },
        },
        {"freshness": {"low_hours": 30}},
        {"freshness": {"medium_hours": 36}},
        {"freshness": {"high_hours": 48}},
    ],
)
def test_configuracio_invalida(config):
    with pytest.raises(ErrorConfiguracio):
        _construir_motor_eines_legacy(config)


# -------------------------------------------------------------
# CONTRACTE D'INFORMACIÓ LEGACY
# -------------------------------------------------------------


def test_contracte_global():
    informacio, incidencies = avaluar(
        crear_recollida()
    )

    assert set(informacio) == {
        "estat",
        "disponible",
        "resultat",
        "darrera_execucio",
        "antiguitat_hores",
        "total",
        "correctes",
        "errors",
        "eines",
    }

    assert informacio["estat"] == "verd"
    assert informacio["disponible"] is True
    assert informacio["resultat"] == "ok"
    assert informacio["total"] == 1
    assert informacio["correctes"] == 1
    assert informacio["errors"] == 0

    assert not incidencies


def test_contracte_individual():
    informacio, _ = avaluar(
        crear_recollida()
    )

    eina = informacio["eines"]["antigravity"]

    assert eina == {
        "nom": "Antigravity IDE",
        "versio": "2.8.0",
        "resultat": "ok",
        "estat": "verd",
        "darrera_copia_correcta": timestamp(1),
        "antiguitat_hores": 1.0,
        "canvis": True,
    }


def test_camps_opcionals_absents():
    recollida = crear_recollida()

    eina = recollida["dades"]["eines"][
        "antigravity"
    ]

    del eina["versio"]
    del eina["canvis"]

    informacio, _ = avaluar(recollida)

    eina = informacio["eines"]["antigravity"]

    assert eina["versio"] is None
    assert eina["canvis"] is None


def test_arrodoniment_informatiu():
    informacio, _ = avaluar(
        crear_recollida(
            29.999,
            47.999,
        )
    )

    assert informacio["antiguitat_hores"] == 30.0

    eina = informacio["eines"]["antigravity"]

    assert eina["antiguitat_hores"] == 48.0

    # L'arrodoniment no modifica l'avaluació.
    assert eina["estat"] == "groc"
    assert informacio["estat"] == "groc"


def test_preservacio_timestamp_original():
    recollida = crear_recollida()

    valor = "2026-12-18T12:00:00+01:00"

    recollida["dades"][
        "darrera_execucio"
    ] = valor

    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = valor

    informacio, _ = avaluar(recollida)

    assert informacio["darrera_execucio"] == valor

    assert informacio["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] == valor


# -------------------------------------------------------------
# INCIDÈNCIES LEGACY
# -------------------------------------------------------------


def test_ordre_i_text_incidencies():
    recollida = crear_recollida(35, 50)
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

    informacio, incidencies = avaluar(
        recollida
    )

    assert informacio["estat"] == "vermell"

    assert incidencies == [
        (
            "groc",
            "Sincronitzador d'eines: "
            "darrera execucio fa 35.0 hores",
        ),
        (
            "vermell",
            "Antigravity IDE: darrera copia correcta "
            "fa 50.0 hores",
        ),
        (
            "vermell",
            "Antigravity IDE: error de sincronitzacio",
        ),
        (
            "vermell",
            "Error global de sincronitzacio d'eines",
        ),
    ]


def test_incidencies_sense_copia():
    recollida = crear_recollida()

    recollida["dades"]["eines"]["antigravity"][
        "darrera_copia_correcta"
    ] = None

    informacio, incidencies = avaluar(
        recollida
    )

    assert informacio["estat"] == "vermell"

    assert incidencies == [
        (
            "vermell",
            "Antigravity IDE: sense cap copia correcta",
        ),
    ]


def test_incidencies_resultat_parcial():
    recollida = crear_recollida()
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina(
        resultat="error",
        nom="FreeCAD",
    )

    dades["resultat"] = "parcial"

    dades["resum"] = {
        "total": 2,
        "correctes": 1,
        "errors": 1,
    }

    informacio, incidencies = avaluar(
        recollida
    )

    assert informacio["estat"] == "groc"

    assert incidencies == [
        (
            "groc",
            "FreeCAD: error de sincronitzacio",
        ),
        (
            "groc",
            "Sincronitzacio parcial de les eines",
        ),
    ]


def test_incidencia_no_disponible():
    informacio, incidencies = avaluar({
        "disponible": False,
        "error": "Error SSH",
    })

    assert informacio["estat"] == "vermell"
    assert not informacio["disponible"]

    assert incidencies == [
        (
            "vermell",
            "No es pot llegir l'estat de les eines",
        ),
    ]


def test_document_inconsistent_sense_incidencies_parcials():
    recollida = crear_recollida(100, 100)

    recollida["dades"]["resum"]["total"] = 2

    informacio, incidencies = avaluar(
        recollida
    )

    assert informacio["estat"] == "vermell"
    assert not informacio["disponible"]
    assert informacio["total"] == 0
    assert informacio["eines"] == {}

    assert incidencies == [
        (
            "vermell",
            "Fitxer d'estat de les eines invalid",
        ),
    ]


def test_data_invalida_sense_incidencies_parcials():
    recollida = crear_recollida(100, 100)
    dades = recollida["dades"]

    dades["eines"]["freecad"] = crear_eina()

    dades["eines"]["freecad"][
        "darrera_copia_correcta"
    ] = "invalid"

    dades["resum"]["total"] = 2
    dades["resum"]["correctes"] = 2

    informacio, incidencies = avaluar(
        recollida
    )

    assert not informacio["disponible"]

    assert incidencies == [
        (
            "vermell",
            "Fitxer d'estat de les eines invalid",
        ),
    ]


# -------------------------------------------------------------
# APLICABILITAT I INTEGRITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "recollida",
    [
        None,
        {},
        {"disponible": False},
        crear_recollida(100, 100),
    ],
)
def test_deshabilitat_ignora_dades(recollida):
    incidencies = []

    informacio = avaluar_eines(
        recollida,
        {"enabled": False},
        lambda *args: incidencies.append(args),
    )

    assert informacio["estat"] == "none"
    assert not informacio["disponible"]
    assert informacio["total"] == 0
    assert not incidencies


def test_deshabilitat_sense_llindars_valids():
    informacio = avaluar_eines(
        None,
        {
            "enabled": False,
            "freshness": None,
        },
        lambda *args: pytest.fail(
            "Incidència inesperada"
        ),
    )

    assert informacio["estat"] == "none"


def test_no_modifica_dades_ni_configuracio():
    recollida = crear_recollida()
    config = deepcopy(CONFIG_LEGACY)

    original = deepcopy(recollida)
    config_original = deepcopy(config)

    avaluar(recollida, config)

    assert recollida == original
    assert config == config_original


def test_conversio_reutilitzable():
    motor = Evaluator(
        construir_regles_eines(
            deepcopy(CONFIG_COMU)
        )
    )

    resultat = avaluar_eines_comu(
        crear_recollida(35, 80),
        motor,
        enabled=True,
        now=NOW,
    )

    primera = convertir(resultat)
    segona = convertir(resultat)

    assert primera == segona

    assert primera[0] is not segona[0]

    assert primera[0]["eines"] is not (
        segona[0]["eines"]
    )
