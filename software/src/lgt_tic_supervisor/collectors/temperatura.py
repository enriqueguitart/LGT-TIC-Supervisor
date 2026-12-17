"""Adquisició remota de la temperatura de Proxmox."""

import logging

from lgt_tic_supervisor.acquisition.ssh import (
    ErrorSSH,
    executar_ssh,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_proxmox_ssh,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


logger = logging.getLogger(__name__)


COMANDA_TEMPERATURA = """
for hwmon in /sys/class/hwmon/hwmon*; do
    [ -r "$hwmon/name" ] || continue
    [ "$(cat "$hwmon/name")" = "coretemp" ] || continue

    for label in "$hwmon"/temp*_label; do
        [ -r "$label" ] || continue
        [ "$(cat "$label")" = "Package id 0" ] || continue

        input="${label%_label}_input"

        [ -r "$input" ] || continue

        cat "$input"
        exit $?
    done
done

exit 0
"""


def recollir_temperatura() -> float | None:
    """Retorna la temperatura remota de la CPU en °C."""

    try:
        sortida = executar_ssh(
            config=obtenir_proxmox_ssh(),
            comanda=COMANDA_TEMPERATURA,
        ).strip()

        if not sortida:
            logger.warning("Sensor de temperatura Proxmox no disponible")
            return None

        return int(sortida) / 1000.0

    except (ErrorConfiguracio, ErrorSSH, ValueError):
        logger.warning("No s'ha pogut obtenir la temperatura de Proxmox")
        return None
