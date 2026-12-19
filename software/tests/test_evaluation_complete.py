"""Validació del contracte complet dels avaluadors."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from lgt_tic_supervisor.evaluation import ServiceEvaluation
from lgt_tic_supervisor.evaluators import (
    docker,
    pc_asterix,
    proxmox,
    rre,
    vpn,
    zfs,
)


NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)

CONF = Path(__file__).resolve().parents[1] / "conf" / "serveis"


SERVEIS = (
    (
        "proxmox",
        proxmox,
        "proxmox",
        "construir_regles_proxmox",
    ),
    (
        "docker",
        docker,
        "docker",
        "avaluar_servei_docker",
    ),
    (
        "zfs",
        zfs,
        "zfs",
        "construir_regles_zfs",
    ),
    (
        "rre",
        rre,
        "rre",
        "avaluar_servei_rre",
    ),
    (
        "vpn",
        vpn,
        "vpn",
        "avaluar_servei_vpn",
    ),
    (
        "pc-asterix",
        pc_asterix,
        "pc",
        "_avaluar_pc_complet",
    ),
)


DADES = {
    "proxmox": {
        "nodes": {
            "pve01": {
                "estat": "online",
                "cpu_pct": 15,
                "memoria_pct": 40,
                "temperatura": 45,
                "uptime_s": 86400,
                "vms": [],
                "cts": [],
                "storages": [],
            },
        },
    },
    "docker": {
        "recursos": {
            "cpu_pct": 15,
            "memoria_pct": 40,
        },
        "contenidors": {},
    },
    "zfs": {
        "pools": {
            "rpool": {
                "estat": "ONLINE",
                "capacitat": {"us_pct": 35},
                "errors": {
                    "read": 0,
                    "write": 0,
                    "checksum": 0,
                },
                "scrub": {
                    "estat": "FINISHED",
                    "funcio": "SCRUB",
                    "errors": 0,
                },
                "vdevs": {
                    "disc": {"state": "ONLINE"},
                },
            },
        },
        "datasets": {},
    },
    "rre": {
        "exit_code": 0,
        "exit_motiu": "Correcte",
        "timestamp": (
            NOW - timedelta(hours=12)
        ).isoformat(),
    },
    "vpn": {
        "headscale": {
            "health": "pass",
            "versio": "test",
        },
        "nodes": {
            "actius": 3,
            "no_actius": 1,
        },
    },
    "pc-asterix": {},
}


@pytest.fixture(params=SERVEIS, ids=[s[0] for s in SERVEIS])
def servei(request):
    """Proporciona un servei i la configuració operativa."""

    nom, modul, sufix, funcio_interna = request.param

    config = yaml.safe_load(
        (CONF / f"{nom}.yaml").read_text()
    )

    kwargs = (
        {"now": NOW}
        if nom in ("rre", "pc-asterix")
        else {}
    )

    return (
        modul,
        sufix,
        funcio_interna,
        DADES[nom],
        config,
        kwargs,
    )


def test_contracte_complet(servei):
    """El contracte complet preserva les interfícies existents."""

    modul, sufix, _, dades, config, kwargs = servei

    complet = getattr(modul, f"avaluar_complet_{sufix}")
    comu = getattr(modul, f"avaluar_servei_{sufix}")
    antic = getattr(modul, f"avaluar_{sufix}")

    resultat = complet(dades, config, **kwargs)

    assert isinstance(resultat, tuple)
    assert len(resultat) == 2

    evaluation, legacy = resultat

    assert isinstance(evaluation, ServiceEvaluation)
    assert isinstance(legacy, dict)

    assert evaluation == comu(dades, config, **kwargs)
    assert legacy == antic(dades, config, **kwargs)

    assert {"estat", "incidencies", "metriques"} <= legacy.keys()

    assert legacy["estat"] in ("verd", "groc", "vermell")


def test_execucio_unica(servei):
    """El contracte complet executa una sola avaluació."""

    modul, sufix, funcio_interna, dades, config, kwargs = servei

    complet = getattr(modul, f"avaluar_complet_{sufix}")
    original = getattr(modul, funcio_interna)

    with patch.object(
        modul,
        funcio_interna,
        wraps=original,
    ) as funcio:
        complet(dades, config, **kwargs)

        assert funcio.call_count == 1

        if kwargs:
            assert funcio.call_args.kwargs["now"] is NOW
