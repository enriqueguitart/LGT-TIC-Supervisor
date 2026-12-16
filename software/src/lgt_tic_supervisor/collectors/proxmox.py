from lgt_tic_supervisor.collectors.temperatura import recollir_temperatura
import os

from proxmoxer import ProxmoxAPI




def connectar_proxmox():
    """Crea la connexió amb l'API de Proxmox."""

    return ProxmoxAPI(
        os.getenv("PROXMOX_HOST"),
        user=os.getenv("PROXMOX_USER"),
        token_name=os.getenv("PROXMOX_TOKEN_ID"),
        token_value=os.getenv("PROXMOX_TOKEN_SECRET"),
        verify_ssl=False,
    )


def calcular_memoria_pct(mem, maxmem):
    """Calcula el percentatge de memòria utilitzada."""
    if not maxmem:
        return 0.0

    pct = round((mem / maxmem) * 100, 1)

    return min(pct, 100.0)


def calcular_memoria_guest_pct(vm):
    """Calcula l'ús real de memòria d'una VM mitjançant el Guest Agent."""

    try:
        import time

        exec_result = vm.agent("exec").post(
            command="awk '/MemTotal:|MemAvailable:/{print}' /proc/meminfo"
        )

        pid = exec_result["pid"]

        resultat = None

        for _ in range(20):
            estat = vm.agent("exec-status").get(pid=pid)

            if estat.get("exited"):
                resultat = estat
                break

            time.sleep(0.1)

        if not resultat or resultat.get("exitcode") != 0:
            return None

        dades = {}

        for linia in resultat.get("out-data", "").splitlines():
            parts = linia.split()

            if len(parts) >= 2:
                dades[parts[0].rstrip(":")] = int(parts[1]) * 1024

        mem_total = dades.get("MemTotal")
        mem_available = dades.get("MemAvailable")

        if not mem_total or mem_available is None:
            return None

        mem_used = mem_total - mem_available

        return calcular_memoria_pct(
            mem_used,
            mem_total,
        )

    except Exception:
        return None


def recollir_memoria_vm(proxmox, node_name, vm):
    """Obté la memòria de la VM prioritzant el Guest Agent."""

    if vm.get("status") != "running":
        return 0

    qemu_vm = proxmox.nodes(node_name).qemu(vm["vmid"])

    memoria_guest = calcular_memoria_guest_pct(qemu_vm)

    if memoria_guest is not None:
        return memoria_guest

    current = qemu_vm.status.current.get()

    return calcular_memoria_pct(
        current.get("mem", 0),
        current.get("maxmem", vm.get("maxmem", 0)),
    )


def recollir_proxmox():
    """Recull l'estat de Proxmox i retorna dades estructurades."""
    proxmox = connectar_proxmox()

    resultat = {
        "nodes": {}
    }

    for node in proxmox.nodes.get():
        node_name = node["node"]
        status = proxmox.nodes(node_name).status.get()

        mem_used = status.get("memory", {}).get("used", 0)
        mem_total = status.get("memory", {}).get("total", 0)

        memoria_pct = (
            round((mem_used / mem_total) * 100, 1)
            if mem_total
            else 0
        )

        temperatura = recollir_temperatura()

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
                        storage.get("used", 0)
                        / storage.get("total", 1)
                        * 100,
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

