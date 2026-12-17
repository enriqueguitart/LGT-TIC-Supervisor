"""Configuració general del Supervisor LagaliaTIC."""

import os

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


DEFAULT_INTERVAL = 60


def obtenir_interval() -> int:
    """Retorna l'interval de supervisió en segons."""

    valor = os.getenv(
        "SUPERVISOR_INTERVAL",
        str(DEFAULT_INTERVAL),
    ).strip()

    try:
        interval = int(valor)

    except ValueError as exc:
        raise ErrorConfiguracio(
            "SUPERVISOR_INTERVAL ha de ser un nombre enter"
        ) from exc

    if interval <= 0:
        raise ErrorConfiguracio("SUPERVISOR_INTERVAL ha de ser superior a zero")

    return interval
