"""Proves del tractament de dades absents en ZFS."""

import pytest

from lgt_tic_supervisor.collectors import zfs


@pytest.mark.parametrize(
    "total,usats,esperat",
    [(100, 25, 25.0), (0, 0, None)],
)
def test_capacitat(monkeypatch, total, usats, esperat):
    sortida = "\t".join([
        "hddpool",
        str(total),
        str(usats),
        str(total - usats),
        "-", "-", "-", "-", "-",
        "ONLINE",
    ])

    monkeypatch.setattr(
        zfs, "executar_remot", lambda _: sortida
    )

    pools = zfs.recollir_zpool_list()

    assert pools["hddpool"]["capacitat"]["us_pct"] == esperat


@pytest.fixture
def adquisicio(monkeypatch):
    monkeypatch.setattr(
        zfs,
        "recollir_zpool_list",
        lambda: {
            "hddpool": {
                "estat": "ONLINE",
                "capacitat": {"us_pct": 9.0},
            },
        },
    )

    monkeypatch.setattr(
        zfs, "recollir_datasets", lambda: {}
    )


def test_status_absent(monkeypatch, adquisicio):
    monkeypatch.setattr(
        zfs, "recollir_zpool_status", lambda: {}
    )

    pool = zfs.recollir_zfs()["pools"]["hddpool"]

    assert pool["status_disponible"] is False
    assert pool["estat"] == "ONLINE"

    assert pool["errors"] == {
        "read": None,
        "write": None,
        "checksum": None,
    }

    assert pool["scrub"]["errors"] is None
    assert pool["vdevs"] is None


def test_comptadors_absents(monkeypatch, adquisicio):
    status = {
        "pools": {
            "hddpool": {
                "state": "ONLINE",
                "vdevs": {
                    "hddpool": {
                        "read_errors": 0,
                    },
                },
                "scan_stats": {
                    "state": "FINISHED",
                },
            },
        },
    }

    monkeypatch.setattr(
        zfs, "recollir_zpool_status", lambda: status
    )

    pool = zfs.recollir_zfs()["pools"]["hddpool"]

    assert pool["status_disponible"] is True

    assert pool["errors"] == {
        "read": 0,
        "write": None,
        "checksum": None,
    }

    assert pool["scrub"]["estat"] == "FINISHED"
    assert pool["scrub"]["errors"] is None


def test_vdevs_jerarquics(monkeypatch, adquisicio):
    vdevs = {
        "raidz1-0": {
            "state": "ONLINE",
            "vdevs": {
                "disc1": {"state": "ONLINE"},
                "disc2": {"state": "ONLINE"},
            },
        },
    }

    status = {
        "pools": {
            "hddpool": {
                "state": "ONLINE",
                "vdevs": {
                    "hddpool": {
                        "vdevs": vdevs,
                    },
                },
            },
        },
    }

    monkeypatch.setattr(
        zfs, "recollir_zpool_status", lambda: status
    )

    pool = zfs.recollir_zfs()["pools"]["hddpool"]

    assert pool["vdevs"] == vdevs
