"""Proves de l'avaluador comú de ZFS."""

from pathlib import Path

import pytest
import yaml

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    Severity,
)
from lgt_tic_supervisor.evaluators.zfs import (
    avaluar_servei_zfs,
    avaluar_zfs,
    construir_regles_zfs,
)


@pytest.fixture
def config():
    return yaml.safe_load(
        Path("conf/serveis/zfs.yaml").read_text()
    )


@pytest.fixture
def dades():
    return {
        "pools": {
            "hddpool": {
                "estat": "ONLINE",
                "status_disponible": True,
                "capacitat": {"us_pct": 9.0},
                "errors": {
                    "read": 0,
                    "write": 0,
                    "checksum": 0,
                },
                "scrub": {
                    "funcio": "SCRUB",
                    "estat": "FINISHED",
                    "errors": 0,
                },
                "vdevs": {
                    "raidz1-0": {
                        "state": "ONLINE",
                        "vdevs": {
                            "disc1": {"state": "ONLINE"},
                            "disc2": {"state": "ONLINE"},
                            "disc3": {"state": "ONLINE"},
                            "disc4": {"state": "ONLINE"},
                        },
                    },
                },
            },
        },
        "datasets": {
            "hddpool/dades": {
                "usats_bytes": 100,
                "disponibles_bytes": 900,
                "refer_bytes": 100,
                "mountpoint": "/dades",
            },
        },
    }


def resultat(avaluacio, metrica, instancia="hddpool"):
    return next(
        r for r in avaluacio.results
        if r.metric == f"zfs.{metrica}"
        and r.instance == instancia
    )


def test_avaluacio_normal(dades, config):
    assert len(construir_regles_zfs(config)) == 8

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.available
    assert avaluacio.severity is Severity.NORMAL
    assert avaluacio.quality is EvaluationQuality.GOOD
    assert not avaluacio.incidents
    assert len(avaluacio.results) == 12

    assert all(
        r.status is EvaluationStatus.EVALUATED
        and r.severity is Severity.NORMAL
        for r in avaluacio.results
    )


@pytest.mark.parametrize(
    "estat,nivell",
    [
        ("ONLINE", Severity.NORMAL),
        ("DEGRADED", Severity.HIGH),
        ("OFFLINE", Severity.CRITICAL),
        ("FAULTED", Severity.CRITICAL),
        ("UNAVAIL", Severity.CRITICAL),
        ("REMOVED", Severity.CRITICAL),
        ("SUSPENDED", Severity.CRITICAL),
    ],
)
def test_estat_pool(dades, config, estat, nivell):
    dades["pools"]["hddpool"]["estat"] = estat

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is nivell
    assert avaluacio.quality is EvaluationQuality.GOOD


@pytest.mark.parametrize("estat", [None, "DESCONEGUT", 1])
def test_estat_pool_invalid(dades, config, estat):
    dades["pools"]["hddpool"]["estat"] = estat

    avaluacio = avaluar_servei_zfs(dades, config)

    assert resultat(avaluacio, "estat").status is (
        EvaluationStatus.INVALID_DATA
    )
    assert avaluacio.quality is EvaluationQuality.PARTIAL
    assert avaluacio.severity is Severity.NORMAL
    assert avaluar_zfs(dades, config)["estat"] == "vermell"


@pytest.mark.parametrize(
    "us,nivell",
    [
        (0, Severity.NORMAL),
        (74.9, Severity.NORMAL),
        (75, Severity.LOW),
        (79.9, Severity.LOW),
        (80, Severity.MEDIUM),
        (84.9, Severity.MEDIUM),
        (85, Severity.HIGH),
        (89.9, Severity.HIGH),
        (90, Severity.CRITICAL),
        (100, Severity.CRITICAL),
    ],
)
def test_capacitat(dades, config, us, nivell):
    dades["pools"]["hddpool"]["capacitat"]["us_pct"] = us

    avaluacio = avaluar_servei_zfs(dades, config)

    assert resultat(avaluacio, "capacitat").severity is nivell
    assert avaluacio.severity is nivell


@pytest.mark.parametrize(
    "us",
    [None, -1, 101, True, "80", float("nan"), float("inf")],
)
def test_capacitat_invalida(dades, config, us):
    dades["pools"]["hddpool"]["capacitat"]["us_pct"] = us

    avaluacio = avaluar_servei_zfs(dades, config)

    assert resultat(avaluacio, "capacitat").status is (
        EvaluationStatus.INVALID_DATA
    )


@pytest.mark.parametrize("tipus", ["read", "write", "checksum"])
def test_errors_pool(dades, config, tipus):
    dades["pools"]["hddpool"]["errors"][tipus] = 1

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is Severity.HIGH
    assert len(avaluacio.incidents) == 1


@pytest.mark.parametrize("valor", [None, -1, True, "1", 1.5])
def test_comptador_invalid(dades, config, valor):
    dades["pools"]["hddpool"]["errors"]["read"] = valor

    avaluacio = avaluar_servei_zfs(dades, config)

    assert resultat(avaluacio, "errors.read").status is (
        EvaluationStatus.INVALID_DATA
    )


@pytest.mark.parametrize(
    "funcio,estat,nivell",
    [
        ("SCRUB", "FINISHED", Severity.NORMAL),
        ("SCRUB", "SCANNING", Severity.NORMAL),
        ("RESILVER", "SCANNING", Severity.NORMAL),
        ("RESILVER", "FINISHED", Severity.NORMAL),
        ("SCRUB", "CANCELED", Severity.LOW),
    ],
)
def test_scrub(dades, config, funcio, estat, nivell):
    dades["pools"]["hddpool"]["scrub"].update(
        funcio=funcio,
        estat=estat,
    )

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is nivell


def test_errors_scrub(dades, config):
    dades["pools"]["hddpool"]["scrub"]["errors"] = 1

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is Severity.CRITICAL

    legacy = avaluar_zfs(dades, config)
    scrub = legacy["metriques"]["pools"]["hddpool"]["scrub"]

    assert scrub["estat"] == "vermell"


def test_scrub_no_aplicable(dades, config):
    dades["pools"]["hddpool"]["scrub"] = {
        "funcio": "NONE",
        "estat": "NONE",
        "errors": 0,
    }

    avaluacio = avaluar_servei_zfs(dades, config)

    for nom in ("scrub", "scrub.errors"):
        assert resultat(avaluacio, nom).status is (
            EvaluationStatus.NOT_APPLICABLE
        )

    assert avaluacio.quality is EvaluationQuality.GOOD
    assert avaluacio.severity is Severity.NORMAL


@pytest.mark.parametrize(
    "scrub",
    [
        None,
        {},
        {"estat": "DESCONEGUT", "errors": 0},
        {"estat": "FINISHED", "errors": None},
    ],
)
def test_scrub_invalid(dades, config, scrub):
    dades["pools"]["hddpool"]["scrub"] = scrub

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.quality is EvaluationQuality.PARTIAL


@pytest.mark.parametrize(
    "estat",
    ["DEGRADED", "OFFLINE", "FAULTED", "UNAVAIL", "REMOVED"],
)
def test_vdev_subordinat(dades, config, estat):
    vdev = dades["pools"]["hddpool"]["vdevs"]["raidz1-0"]
    vdev["vdevs"]["disc1"]["state"] = estat

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is Severity.HIGH

    r = resultat(
        avaluacio,
        "vdev",
        "hddpool/raidz1-0/disc1",
    )

    assert r.severity is Severity.HIGH


def test_vdevs_absents(dades, config):
    dades["pools"]["hddpool"]["vdevs"] = None

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.quality is EvaluationQuality.PARTIAL


def test_metrica_desactivada(dades, config):
    config["metriques"]["capacitat"]["enabled"] = False
    dades["pools"]["hddpool"]["capacitat"]["us_pct"] = 99

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is Severity.NORMAL
    assert len(avaluacio.results) == 11

    legacy = avaluar_zfs(dades, config)

    assert "capacitat" not in (
        legacy["metriques"]["pools"]["hddpool"]
    )


def test_sense_pools(config):
    avaluacio = avaluar_servei_zfs({"pools": {}}, config)

    assert not avaluacio.available
    assert avaluacio.severity is None
    assert avaluacio.quality is EvaluationQuality.INSUFFICIENT
    assert avaluar_zfs({"pools": {}}, config)["estat"] == "vermell"


def test_contracte_legacy(dades, config):
    legacy = avaluar_zfs(dades, config)

    assert set(legacy) == {"estat", "incidencies", "metriques"}
    assert legacy["estat"] == "verd"
    assert legacy["incidencies"] == []

    pool = legacy["metriques"]["pools"]["hddpool"]

    assert set(pool) == {
        "estat", "capacitat", "errors", "scrub", "vdevs",
    }

    assert pool["estat"] == {
        "valor": "ONLINE",
        "unitat": None,
        "estat": "verd",
    }

    assert pool["capacitat"] == {
        "valor": 9.0,
        "unitat": "%",
        "estat": "verd",
    }

    assert set(pool["scrub"]) == {
        "valor", "unitat", "estat", "errors",
        "funcio", "inici", "final",
    }

    assert len(pool["vdevs"]) == 5
    assert "raidz1-0" in pool["vdevs"]

    dataset = legacy["metriques"]["datasets"]["hddpool/dades"]

    assert dataset == {
        "valor": 100,
        "unitat": "bytes",
        "estat": "none",
        "usats_bytes": 100,
        "disponibles_bytes": 900,
        "refer_bytes": 100,
        "mountpoint": "/dades",
    }


@pytest.mark.parametrize(
    "us,color",
    [(74, "verd"), (75, "groc"), (80, "groc"),
     (85, "vermell"), (90, "vermell")],
)
def test_colors_legacy(dades, config, us, color):
    dades["pools"]["hddpool"]["capacitat"]["us_pct"] = us

    legacy = avaluar_zfs(dades, config)

    assert legacy["estat"] == color


def test_recuperacio(dades, config):
    pool = dades["pools"]["hddpool"]

    pool["estat"] = "DEGRADED"

    assert avaluar_servei_zfs(
        dades, config
    ).severity is Severity.HIGH

    pool["estat"] = "ONLINE"

    avaluacio = avaluar_servei_zfs(dades, config)

    assert avaluacio.severity is Severity.NORMAL
    assert not avaluacio.incidents
    assert avaluacio.quality is EvaluationQuality.GOOD
