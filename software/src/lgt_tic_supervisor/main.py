import time
import traceback

from datetime import datetime, timezone
import yaml

from lgt_tic_supervisor.configuration.environment import carregar_entorn
from lgt_tic_supervisor.configuration.paths import obtenir_directori_config
from lgt_tic_supervisor.configuration.mqtt import (
    construir_topic,
    discovery_habilitat,
    obtenir_client_id,
    obtenir_topic_base,
)

from lgt_tic_supervisor.collectors.proxmox import recollir_proxmox
from lgt_tic_supervisor.collectors.zfs import recollir_zfs
from lgt_tic_supervisor.collectors.docker import recollir_docker
from lgt_tic_supervisor.collectors.rre import recollir_rre
from lgt_tic_supervisor.collectors.vpn import recollir_vpn
from lgt_tic_supervisor.collectors.pc_asterix import recollir_pc

from lgt_tic_supervisor.evaluators.proxmox import avaluar_proxmox
from lgt_tic_supervisor.evaluators.zfs import avaluar_zfs
from lgt_tic_supervisor.evaluators.docker import avaluar_docker
from lgt_tic_supervisor.evaluators.rre import avaluar_rre
from lgt_tic_supervisor.evaluators.vpn import avaluar_vpn
from lgt_tic_supervisor.evaluators.pc_asterix import avaluar_pc
from lgt_tic_supervisor.evaluators.supervisor import calcular_estat_global

from lgt_tic_supervisor.publishers.mqtt import publicar, publicar_mqtt
from lgt_tic_supervisor.publishers.proxmox_discovery import publicar_discovery_proxmox
from lgt_tic_supervisor.publishers.zfs_discovery import publicar_discovery_zfs
from lgt_tic_supervisor.publishers.docker_discovery import publicar_discovery_docker
from lgt_tic_supervisor.publishers.rre_discovery import publicar_discovery_rre
from lgt_tic_supervisor.publishers.vpn_discovery import publicar_discovery_vpn
from lgt_tic_supervisor.publishers.pc_asterix_discovery import (
    publicar_discovery_pc_asterix,
)
from lgt_tic_supervisor.publishers.supervisor_discovery import (
    publicar_discovery_supervisor,
)


INTERVAL = 60


def carregar_config(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def executar_proxmox(config):
    dades = recollir_proxmox()
    avaluacio = avaluar_proxmox(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }

    publicar_mqtt("proxmox", payload)

    return avaluacio["estat"]


def executar_zfs(config):
    dades = recollir_zfs()
    avaluacio = avaluar_zfs(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }

    publicar_mqtt("zfs", payload)

    return avaluacio["estat"]


def executar_docker(config):
    dades = recollir_docker()
    avaluacio = avaluar_docker(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }

    publicar_mqtt("docker", payload)

    return avaluacio["estat"]


def executar_rre(config):
    dades = recollir_rre()
    avaluacio = avaluar_rre(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }

    publicar_mqtt("rre", payload)

    return avaluacio["estat"]


def executar_vpn(config):
    dades = recollir_vpn()
    avaluacio = avaluar_vpn(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }

    publicar_mqtt("vpn", payload)

    return avaluacio["estat"]


def executar_pc_asterix(config):
    dades = recollir_pc()
    avaluacio = avaluar_pc(dades, config)

    payload = {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "informacio": avaluacio["informacio"],
        "kopia": dades["kopia"],
    }

    publicar_mqtt("pc-asterix", payload)

    return avaluacio["estat"]


def main():
    inici = time.monotonic()

    env_file = carregar_entorn()
    print(f"Fitxer d'entorn: {env_file}")

    topic_base = obtenir_topic_base()
    client_id = obtenir_client_id()
    discovery = discovery_habilitat()

    print(f"MQTT topic base: {topic_base}")
    print(f"MQTT client ID: {client_id}")
    print(f"MQTT Discovery: {discovery}")

    config_dir = obtenir_directori_config()
    serveis_dir = config_dir / "serveis"

    print(f"Directori de configuració: {config_dir}")

    config_proxmox = carregar_config(serveis_dir / "proxmox.yaml")
    config_docker = carregar_config(serveis_dir / "docker.yaml")
    config_zfs = carregar_config(serveis_dir / "zfs.yaml")
    config_rre = carregar_config(serveis_dir / "rre.yaml")
    config_vpn = carregar_config(serveis_dir / "vpn.yaml")
    config_pc_asterix = carregar_config(serveis_dir / "pc-asterix.yaml")

    print("LGT-TIC-Supervisor iniciat")

    if discovery:
        publicar_discovery_supervisor()
        publicar_discovery_proxmox()
        publicar_discovery_docker()
        publicar_discovery_zfs()
        publicar_discovery_rre()
        publicar_discovery_vpn()
        publicar_discovery_pc_asterix()
    else:
        print("MQTT Discovery desactivat")

    while True:
        estats = []

        try:
            estat = executar_proxmox(config_proxmox)
            estats.append(estat)
            print(f"Proxmox publicat: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió Proxmox:")
            traceback.print_exc()

        try:
            estat = executar_docker(config_docker)
            estats.append(estat)
            print(f"Docker publicat: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió Docker:")
            traceback.print_exc()

        try:
            estat = executar_zfs(config_zfs)
            estats.append(estat)
            print(f"ZFS publicat: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió ZFS:")
            traceback.print_exc()

        try:
            estat = executar_rre(config_rre)
            estats.append(estat)
            print(f"RRE publicat: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió RRE:")
            traceback.print_exc()

        try:
            estat = executar_vpn(config_vpn)
            estats.append(estat)
            print(f"VPN publicada: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió VPN:")
            traceback.print_exc()

        try:
            estat = executar_pc_asterix(config_pc_asterix)
            estats.append(estat)
            print(f"PC Asterix publicat: {estat}")

        except Exception:
            estats.append("vermell")
            print("ERROR executant supervisió PC Asterix:")
            traceback.print_exc()

        estat_global = calcular_estat_global(estats)

        publicar(
            construir_topic("estat"),
            {
                "estat": estat_global,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        uptime_s = int(time.monotonic() - inici)

        publicar(
            construir_topic("uptime"),
            {
                "uptime_s": uptime_s,
            },
        )
        print(f"LGT-TIC-Supervisor: {estat_global} | uptime: {uptime_s}s")

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
