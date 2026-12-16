"""Motor d'execució del Supervisor LagaliaTIC."""

import logging
import time

from datetime import datetime, timezone

from lgt_tic_supervisor.core.models import (
    Servei,
    Dades,
    Avaluacio,
    Configuracio,
    Payload,
)

from lgt_tic_supervisor.configuration.mqtt import construir_topic

from lgt_tic_supervisor.evaluators.supervisor import (
    calcular_estat_global,
)

from lgt_tic_supervisor.publishers.mqtt import (
    publicar,
    publicar_mqtt,
)


logger = logging.getLogger(__name__)


def construir_payload(
    dades: Dades,
    avaluacio: Avaluacio,
) -> Payload:
    """Construeix el payload estàndard d'un servei."""

    return {
        "estat": avaluacio["estat"],
        "incidencies": avaluacio["incidencies"],
        "metriques": avaluacio["metriques"],
        "dades": dades,
    }


def executar_servei(
    servei: Servei,
    config: Configuracio,
) -> str:
    """Executa l'adquisició, avaluació i publicació."""

    dades = servei.collector()

    avaluacio = servei.avaluador(dades, config)

    constructor = servei.constructor_payload or construir_payload

    payload = constructor(dades, avaluacio)

    publicar_mqtt(servei.id, payload)

    return avaluacio["estat"]


def executar_cicle(
    serveis: tuple[Servei, ...],
    configuracions: dict[str, Configuracio],
    inici: float,
) -> str:
    """Executa un cicle complet de supervisió."""

    estats: list[str] = []

    for servei in serveis:
        try:
            estat = executar_servei(
                servei,
                configuracions[servei.id],
            )

            estats.append(estat)

            logger.info(
                "%s publicat: %s",
                servei.nom,
                estat,
            )

        except Exception:
            estats.append("vermell")

            logger.exception(
                "Error executant supervisió de %s",
                servei.nom,
            )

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

    logger.info(
        "LGT-TIC-Supervisor: %s | uptime: %ss",
        estat_global,
        uptime_s,
    )

    return estat_global
