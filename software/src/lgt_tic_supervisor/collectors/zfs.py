"""Adquisició de dades de supervisió de ZFS."""

import json

from lgt_tic_supervisor.acquisition.ssh import (
    executar_ssh,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_proxmox_ssh,
)


def executar_remot(comanda: str) -> str:
    """Executa una comanda al servidor Proxmox."""

    return executar_ssh(
        config=obtenir_proxmox_ssh(),
        comanda=comanda,
    )


def recollir_zpool_list():
    """Recull informació bàsica dels pools."""
    dades = {}

    sortida = executar_remot("zpool list -Hp")

    for linia in sortida.strip().splitlines():
        camps = linia.split("\t")

        if len(camps) < 10:
            continue

        nom = camps[0]

        total = int(camps[1])
        usats = int(camps[2])
        disponibles = int(camps[3])

        dades[nom] = {
            "capacitat": {
                "total_bytes": total,
                "usats_bytes": usats,
                "disponibles_bytes": disponibles,
                "us_pct": round((usats / total) * 100, 1) if total > 0 else None,
            },
            "estat": camps[9],
        }

    return dades


def recollir_zpool_status():
    """Recull estat, errors, scrub i vdevs dels pools."""
    sortida = executar_remot("zpool status -j --json-int")

    return json.loads(sortida)


def recollir_datasets():
    """Recull els datasets ZFS."""
    dades = {}

    sortida = executar_remot("zfs list -Hp")

    for linia in sortida.strip().splitlines():
        camps = linia.split("\t")

        if len(camps) < 5:
            continue

        nom = camps[0]

        dades[nom] = {
            "usats_bytes": int(camps[1]),
            "disponibles_bytes": int(camps[2]),
            "refer_bytes": int(camps[3]),
            "mountpoint": camps[4],
        }

    return dades


def recollir_zfs():
    """Recull l'estat complet de ZFS."""
    pools = recollir_zpool_list()
    status = recollir_zpool_status()
    datasets = recollir_datasets()

    for nom, pool in pools.items():
        status_pool = status.get("pools", {}).get(nom, {})

        vdev_root = status_pool.get("vdevs", {}).get(nom, {})

        pool["estat"] = status_pool.get(
            "state",
            pool["estat"],
        )

        pool["errors"] = {
            "read": vdev_root.get("read_errors"),
            "write": vdev_root.get("write_errors"),
            "checksum": vdev_root.get("checksum_errors"),
        }

        pool["status_disponible"] = bool(status_pool)

        scan = status_pool.get("scan_stats") or {}

        pool["scrub"] = {
            "funcio": scan.get("function"),
            "estat": scan.get("state"),
            "inici": scan.get("start_time"),
            "final": scan.get("end_time"),
            "errors": scan.get("errors"),
            "bytes_examinats": scan.get(
                "examined",
            ),
            "bytes_reparats": scan.get(
                "processed",
            ),
        }

        pool["vdevs"] = vdev_root.get("vdevs")

    return {
        "pools": pools,
        "datasets": datasets,
    }


if __name__ == "__main__":
    import pprint

    pprint.pp(recollir_zfs())
