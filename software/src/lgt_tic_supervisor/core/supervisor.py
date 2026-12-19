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
    agregar_avaluacions,
    calcular_estat_global,
)

from lgt_tic_supervisor.evaluation.models import (
    EvaluationSummary,
    ServiceEvaluation,
)
from lgt_tic_supervisor.evaluation.summary import build_service_evaluation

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


def serialitzar_resum(resum: EvaluationSummary) -> Payload:
    """Serialitza les tres dimensions comunes de la supervisió."""

    return {
        "severitat": resum.severity.value if resum.severity is not None else None,
        "qualitat": resum.quality.name,
        "disponible": resum.available,
    }


def avaluacio_no_disponible(servei: Servei) -> ServiceEvaluation:
    """Representa una supervisió que no s'ha pogut executar."""

    return build_service_evaluation(
        service=servei.id,
        results=(),
        available=False,
    )


def executar_servei(
    servei: Servei,
    config: Configuracio,
) -> tuple[ServiceEvaluation, str]:
    """Executa les fases de supervisió d'un servei."""

    # Fase 1: adquisició.

    try:
        dades = servei.collector()

    except ErrorConfiguracio:
        logger.exception(
            "%s: error de configuració de l'adquisició",
            servei.nom,
        )

        return avaluacio_no_disponible(servei), "vermell"

    except Exception:
        logger.exception(
            "%s: error d'adquisició",
            servei.nom,
        )

        return avaluacio_no_disponible(servei), "vermell"

    # Fase 2: avaluació.

    try:
        evaluation, avaluacio = servei.avaluador(dades, config)

        if not isinstance(evaluation, ServiceEvaluation):
            raise TypeError("Resultat comú d'avaluació no vàlid")

        if evaluation.service != servei.id:
            raise ValueError("Identificador de servei no vàlid")

        estat = avaluacio["estat"]

        if estat not in ("verd", "groc", "vermell"):
            raise ValueError("Estat d'avaluació no vàlid")

    except Exception:
        logger.exception(
            "%s: error d'avaluació",
            servei.nom,
        )

        return avaluacio_no_disponible(servei), "vermell"

    # Fase 3: construcció del payload.

    try:
        constructor = servei.constructor_payload or construir_payload

        payload = {
            **constructor(dades, avaluacio),
            **serialitzar_resum(evaluation.summary),
            "incidencies_comunes": [
                incidencia.to_dict()
                for incidencia in evaluation.incidents
            ],
        }

    except Exception:
        logger.exception(
            "%s: error de construcció del payload",
            servei.nom,
        )

        return evaluation, estat

    # Fase 4: publicació.

    try:
        publicar_mqtt(servei.id, payload)

    except Exception:
        logger.exception(
            "%s: error de publicació MQTT",
            servei.nom,
        )

        return evaluation, estat

    logger.info(
        "%s publicat: %s",
        servei.nom,
        estat,
    )

    return evaluation, estat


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
) -> EvaluationSummary:
    """Executa un cicle complet de supervisió."""

    avaluacions: list[ServiceEvaluation] = []
    estats: list[str] = []

    for servei in serveis:
        if servei.id not in configuracions:
            avaluacions.append(avaluacio_no_disponible(servei))
            estats.append("vermell")

            logger.error(
                "%s: supervisió no disponible per error de configuració",
                servei.nom,
            )

            continue

        try:
            evaluation, estat = executar_servei(
                servei,
                configuracions[servei.id],
            )

            avaluacions.append(evaluation)
            estats.append(estat)

        except Exception:
            avaluacions.append(avaluacio_no_disponible(servei))
            estats.append("vermell")

            logger.exception(
                "Error executant supervisió de %s",
                servei.nom,
            )

    resum = agregar_avaluacions(avaluacions)
    estat_global = calcular_estat_global(estats)

    publicar_global(
        "estat",
        {
            "estat": estat_global,
            **serialitzar_resum(resum),
            "incidencies": [
                {"servei": avaluacio.service, **incidencia.to_dict()}
                for avaluacio in avaluacions
                for incidencia in avaluacio.incidents
            ],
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
        "LGT-TIC-Supervisor: %s | severitat: %s | qualitat: %s | "
        "disponible: %s | uptime: %ss",
        estat_global,
        resum.severity.name if resum.severity is not None else "INDETERMINADA",
        resum.quality.name,
        resum.available,
        uptime_s,
    )

    return resum
