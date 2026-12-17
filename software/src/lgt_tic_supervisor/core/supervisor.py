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

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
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
    """Executa les fases de supervisió d'un servei."""

    # Fase 1: adquisició.

    try:
        dades = servei.collector()

    except ErrorConfiguracio:
        logger.exception(
            "%s: error de configuració de l'adquisició",
            servei.nom,
        )

        return "vermell"

    except Exception:
        logger.exception(
            "%s: error d'adquisició",
            servei.nom,
        )

        return "vermell"

    # Fase 2: avaluació.

    try:
        avaluacio = servei.avaluador(dades, config)

        estat = avaluacio["estat"]

        if estat not in ("verd", "groc", "vermell"):
            raise ValueError("Estat d'avaluació no vàlid")

    except Exception:
        logger.exception(
            "%s: error d'avaluació",
            servei.nom,
        )

        return "vermell"

    # Fase 3: construcció del payload.

    try:
        constructor = servei.constructor_payload or construir_payload

        payload = constructor(dades, avaluacio)

    except Exception:
        logger.exception(
            "%s: error de construcció del payload",
            servei.nom,
        )

        return estat

    # Fase 4: publicació.

    try:
        publicar_mqtt(servei.id, payload)

    except Exception:
        logger.exception(
            "%s: error de publicació MQTT",
            servei.nom,
        )

        return estat

    logger.info(
        "%s publicat: %s",
        servei.nom,
        estat,
    )

    return estat


def publicar_global(
    sufix: str,
    payload: Payload,
) -> bool:
    """Publica informació global sense interrompre la supervisió."""

    try:
        publicar(
            construir_topic(sufix),
            payload,
        )

    except Exception:
        logger.exception(
            "Error de publicació MQTT global: %s",
            sufix,
        )

        return False

    return True


def executar_cicle(
    serveis: tuple[Servei, ...],
    configuracions: dict[str, Configuracio],
    inici: float,
) -> str:
    """Executa un cicle complet de supervisió."""

    estats: list[str] = []

    for servei in serveis:
        if servei.id not in configuracions:
            estats.append("vermell")

            logger.error(
                "%s: supervisió no disponible per error de configuració",
                servei.nom,
            )

            continue

        try:
            estat = executar_servei(
                servei,
                configuracions[servei.id],
            )

            estats.append(estat)

        except Exception:
            estats.append("vermell")

            logger.exception(
                "Error executant supervisió de %s",
                servei.nom,
            )

    estat_global = calcular_estat_global(estats)

    publicar_global(
        "estat",
        {
            "estat": estat_global,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    uptime_s = int(time.monotonic() - inici)

    publicar_global(
        "uptime",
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
