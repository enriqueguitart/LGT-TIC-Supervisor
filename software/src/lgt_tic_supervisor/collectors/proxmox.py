"""Adquisició de dades de supervisió de Proxmox."""

import logging

from proxmoxer import ProxmoxAPI

from lgt_tic_supervisor.collectors.temperatura import (
    recollir_temperatura,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_proxmox,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_proxmox_node_ssh,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

logger = logging.getLogger(__name__)


def connectar_proxmox():
    """Estableix la connexió amb l'API de Proxmox."""

    config = obtenir_proxmox()

    return ProxmoxAPI(
        config.host,
        port=config.port,
        user=config.usuari,
        token_name=config.token_id,
        token_value=config.token_secret,
        verify_ssl=config.verify_ssl,
    )


def calcular_memoria_pct(mem, maxmem):
    """Calcula el percentatge de memòria utilitzada."""
    if not maxmem:
        return 0.0

    pct = round((mem / maxmem) * 100, 1)

    return min(pct, 100.0)


def recollir_memoria_vm(proxmox, node_name, vm):
    """Obté la memòria informada per Proxmox.

    Aquesta mètrica és informativa i no representa
    necessàriament la memòria utilitzada internament
    pel sistema operatiu convidat.
    """

    if vm.get("status") != "running":
        return 0.0

    current = proxmox.nodes(node_name).qemu(vm["vmid"]).status.current.get()

    return calcular_memoria_pct(
        current.get("mem", 0),
        current.get("maxmem", vm.get("maxmem", 0)),
    )


def recollir_temperatura_node(
    node_name: str,
) -> float | None:
    """Recull la temperatura del node associat a SSH."""

    try:
        node_ssh = obtenir_proxmox_node_ssh()

    except ErrorConfiguracio:
        logger.warning("Node Proxmox SSH no configurat")
        return None

    if node_name != node_ssh:
        return None

    return recollir_temperatura()


def recollir_proxmox():
    """Recull l'estat de Proxmox i retorna dades estructurades."""
    proxmox = connectar_proxmox()

    resultat = {"nodes": {}}

    for node in proxmox.nodes.get():
        node_name = node["node"]
        status = proxmox.nodes(node_name).status.get()

        mem_used = status.get("memory", {}).get("used", 0)
        mem_total = status.get("memory", {}).get("total", 0)

        memoria_pct = round((mem_used / mem_total) * 100, 1) if mem_total else 0

        temperatura = recollir_temperatura_node(node_name)

        vms = proxmox.nodes(node_name).qemu.get()
        cts = proxmox.nodes(node_name).lxc.get()

        resultat["nodes"][node_name] = {
            "estat": node.get("status", "unknown"),
            "cpu_pct": round(status.get("cpu", 0) * 100, 1),
            "memoria_pct": memoria_pct,
            "temperatura": temperatura,
            "uptime_s": status.get("uptime", 0),
            "vms": [
                {
                    "vmid": vm["vmid"],
                    "nom": vm.get("name", ""),
                    "estat": vm.get("status", "unknown"),
                    "memoria_pct": recollir_memoria_vm(
                        proxmox,
                        node_name,
                        vm,
                    ),
                }
                for vm in vms
            ],
            "cts": [
                {
                    "vmid": ct["vmid"],
                    "nom": ct.get("name", ""),
                    "estat": ct.get("status", "unknown"),
                    "memoria_pct": calcular_memoria_pct(
                        ct.get("mem", 0),
                        ct.get("maxmem", 0),
                    ),
                }
                for ct in cts
            ],
            "storages": [
                {
                    "nom": storage["storage"],
                    "active": bool(storage.get("active", 0)),
                    "enabled": bool(storage.get("enabled", 0)),
                    "us_pct": round(
                        storage.get("used", 0) / storage.get("total", 1) * 100,
                        1,
                    )
                    if storage.get("total", 0)
                    else 0,
                    "disponible_bytes": storage.get("avail", 0),
                }
                for storage in proxmox.nodes(node_name).storage.get()
            ],
        }

    return resultat


if __name__ == "__main__":
    import pprint

    pprint.pp(recollir_proxmox())
