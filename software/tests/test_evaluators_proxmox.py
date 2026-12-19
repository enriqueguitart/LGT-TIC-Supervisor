"""Proves de l'avaluador de Proxmox."""

from pathlib import Path

import pytest

from lgt_tic_supervisor.configuration.loader import (
    carregar_config,
)
from lgt_tic_supervisor.evaluators.proxmox import (
    avaluar_proxmox,
)


@pytest.fixture
def config():
    fitxer = Path(__file__).resolve().parents[1] / "conf" / "serveis" / "proxmox.yaml"

    return carregar_config(fitxer)


@pytest.fixture
def dades():
    return {
        "nodes": {
            "pve01": {
                "estat": "online",
                "cpu_pct": 10.0,
                "memoria_pct": 30.0,
                "temperatura": 40.0,
                "uptime_s": 3600,
                "vms": [],
                "cts": [],
                "storages": [],
            },
        },
    }


@pytest.mark.parametrize(
    "memoria",
    (0.0, 50.0, 80.0, 89.4, 95.0, 100.0),
)
def test_memoria_vm_informativa(config, dades, memoria):
    dades["nodes"]["pve01"]["vms"] = [
        {
            "vmid": 200,
            "nom": "Docker",
            "estat": "running",
            "memoria_pct": memoria,
        },
    ]

    resultat = avaluar_proxmox(dades, config)
    vm = resultat["metriques"]["pve01"]["vm"]["200"]

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert vm["estat"] == "verd"
    assert vm["memoria_pct"] == memoria


@pytest.mark.parametrize(
    "estat, esperat, global_esperat",
    [
        ("running", "verd", "verd"),
        ("stopped", "none", "verd"),
        ("unknown", "vermell", "vermell"),
        ("paused", "vermell", "vermell"),
        (None, "vermell", "vermell"),
    ],
)
def test_estat_vm(config, dades, estat, esperat, global_esperat):
    dades["nodes"]["pve01"]["vms"] = [
        {
            "vmid": 200,
            "nom": "Docker",
            "estat": estat,
            "memoria_pct": 0.0,
        },
    ]

    resultat = avaluar_proxmox(dades, config)
    vm = resultat["metriques"]["pve01"]["vm"]["200"]

    assert vm["estat"] == esperat
    assert resultat["estat"] == global_esperat
    assert len(resultat["incidencies"]) == (1 if esperat == "vermell" else 0)


@pytest.mark.parametrize(
    "memoria, esperat",
    [
        (50.0, "verd"),
        (80.0, "groc"),
        (95.0, "vermell"),
    ],
)
def test_memoria_ct_avaluada(config, dades, memoria, esperat):
    dades["nodes"]["pve01"]["cts"] = [
        {
            "vmid": 120,
            "nom": "HN-Supervisor",
            "estat": "running",
            "memoria_pct": memoria,
        },
    ]

    resultat = avaluar_proxmox(dades, config)
    ct = resultat["metriques"]["pve01"]["ct"]["120"]

    assert ct["estat"] == esperat
    assert ct["memoria_pct"] == memoria
    assert resultat["estat"] == esperat


@pytest.mark.parametrize(
    "memoria, esperat",
    [
        (50.0, "verd"),
        (80.0, "groc"),
        (95.0, "vermell"),
    ],
)
def test_memoria_node_avaluada(config, dades, memoria, esperat):
    dades["nodes"]["pve01"]["memoria_pct"] = memoria

    resultat = avaluar_proxmox(dades, config)
    metrica = resultat["metriques"]["pve01"]["memoria"]

    assert metrica["estat"] == esperat
    assert metrica["valor"] == memoria
    assert resultat["estat"] == esperat


from lgt_tic_supervisor.evaluators.proxmox import (
    avaluar_servei_proxmox,
)
from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    Severity,
)


@pytest.mark.parametrize(
    "cpu, severitat",
    [
        (50, Severity.NORMAL),
        (80, Severity.LOW),
        (90, Severity.MEDIUM),
        (95, Severity.HIGH),
        (99, Severity.CRITICAL),
    ],
)
def test_model_comu_cinc_nivells(config, dades, cpu, severitat):
    dades["nodes"]["pve01"]["cpu_pct"] = cpu

    resultat = avaluar_servei_proxmox(dades, config)

    assert resultat.severity is severitat
    assert resultat.quality is EvaluationQuality.GOOD


def test_storage_deshabilitat(config, dades):
    dades["nodes"]["pve01"]["storages"] = [
        {
            "nom": "local",
            "enabled": False,
            "active": False,
            "us_pct": 100,
        },
    ]

    resultat = avaluar_proxmox(dades, config)

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert (
        resultat["metriques"]["pve01"]["disc"]["local"]["estat"]
        == "none"
    )


def test_qualitat_dada_invalida(config, dades):
    dades["nodes"]["pve01"]["cpu_pct"] = None

    resultat = avaluar_servei_proxmox(dades, config)

    assert resultat.quality is EvaluationQuality.PARTIAL
    assert resultat.severity is Severity.NORMAL
    assert avaluar_proxmox(dades, config)["estat"] == "vermell"


def test_absencia_nodes(config):
    dades = {"nodes": {}}

    resultat = avaluar_servei_proxmox(dades, config)

    assert not resultat.available
    assert resultat.severity is None
    assert resultat.quality is EvaluationQuality.INSUFFICIENT
    assert avaluar_proxmox(dades, config)["estat"] == "vermell"
