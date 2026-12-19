"""Catàleg de serveis del Supervisor LagaliaTIC."""

from lgt_tic_supervisor.core.models import (
    Servei,
    Dades,
    Avaluacio,
    Payload,
)

from lgt_tic_supervisor.collectors.proxmox import recollir_proxmox
from lgt_tic_supervisor.collectors.docker import recollir_docker
from lgt_tic_supervisor.collectors.zfs import recollir_zfs
from lgt_tic_supervisor.collectors.rre import recollir_rre
from lgt_tic_supervisor.collectors.vpn import recollir_vpn
from lgt_tic_supervisor.collectors.pc_asterix import recollir_pc

from lgt_tic_supervisor.evaluators.proxmox import avaluar_complet_proxmox
from lgt_tic_supervisor.evaluators.docker import avaluar_complet_docker
from lgt_tic_supervisor.evaluators.zfs import avaluar_complet_zfs
from lgt_tic_supervisor.evaluators.rre import avaluar_complet_rre
from lgt_tic_supervisor.evaluators.vpn import avaluar_complet_vpn
from lgt_tic_supervisor.evaluators.pc_asterix import avaluar_complet_pc

from lgt_tic_supervisor.publishers.proxmox_discovery import (
    publicar_discovery_proxmox,
)
from lgt_tic_supervisor.publishers.docker_discovery import (
    publicar_discovery_docker,
)
from lgt_tic_supervisor.publishers.zfs_discovery import (
    publicar_discovery_zfs,
)
from lgt_tic_supervisor.publishers.rre_discovery import (
    publicar_discovery_rre,
)
from lgt_tic_supervisor.publishers.vpn_discovery import (
    publicar_discovery_vpn,
)
from lgt_tic_supervisor.publishers.pc_asterix_discovery import (
    publicar_discovery_pc_asterix,
)


def construir_payload_pc_asterix(
    dades: Dades,
    avaluacio: Avaluacio,
) -> Payload:
    """Construeix el payload específic de PC Asterix."""

    kopia = dades.get("kopia") if isinstance(dades, dict) else None

    if not isinstance(kopia, dict):
        kopia = {}

    return {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "informacio": avaluacio["informacio"],
        "kopia": kopia,
    }


def obtenir_serveis() -> tuple[Servei, ...]:
    """Retorna els serveis en ordre d'execució."""

    return (
        Servei(
            id="proxmox",
            nom="Proxmox",
            fitxer_config="proxmox.yaml",
            collector=recollir_proxmox,
            avaluador=avaluar_complet_proxmox,
            discovery=publicar_discovery_proxmox,
        ),
        Servei(
            id="docker",
            nom="Docker",
            fitxer_config="docker.yaml",
            collector=recollir_docker,
            avaluador=avaluar_complet_docker,
            discovery=publicar_discovery_docker,
        ),
        Servei(
            id="zfs",
            nom="ZFS",
            fitxer_config="zfs.yaml",
            collector=recollir_zfs,
            avaluador=avaluar_complet_zfs,
            discovery=publicar_discovery_zfs,
        ),
        Servei(
            id="rre",
            nom="RRE",
            fitxer_config="rre.yaml",
            collector=recollir_rre,
            avaluador=avaluar_complet_rre,
            discovery=publicar_discovery_rre,
        ),
        Servei(
            id="vpn",
            nom="VPN",
            fitxer_config="vpn.yaml",
            collector=recollir_vpn,
            avaluador=avaluar_complet_vpn,
            discovery=publicar_discovery_vpn,
        ),
        Servei(
            id="pc-asterix",
            nom="PC Asterix",
            fitxer_config="pc-asterix.yaml",
            collector=recollir_pc,
            avaluador=avaluar_complet_pc,
            discovery=publicar_discovery_pc_asterix,
            constructor_payload=construir_payload_pc_asterix,
        ),
    )
