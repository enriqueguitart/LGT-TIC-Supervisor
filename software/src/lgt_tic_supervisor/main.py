"""Punt d'entrada del Supervisor LagaliaTIC."""

import logging
import time

from pathlib import Path

from lgt_tic_supervisor.configuration.environment import (
    carregar_entorn,
)
from lgt_tic_supervisor.configuration.paths import (
    obtenir_directori_config,
)
from lgt_tic_supervisor.configuration.mqtt import (
    discovery_habilitat,
    obtenir_client_id,
    obtenir_topic_base,
)

from lgt_tic_supervisor.core.services import obtenir_serveis
from lgt_tic_supervisor.core.supervisor import executar_cicle

from lgt_tic_supervisor.publishers.supervisor_discovery import (
    publicar_discovery_supervisor,
)

from lgt_tic_supervisor.configuration.loader import (
    carregar_config,
)

from lgt_tic_supervisor.configuration.supervisor import (
    obtenir_interval,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
    carregar_config,
)

from lgt_tic_supervisor.core.models import (
    Configuracio,
    Servei,
)


logger = logging.getLogger(__name__)


def carregar_configuracions(
    serveis: tuple[Servei, ...],
    serveis_dir: Path,
) -> dict[str, Configuracio]:
    """Carrega i valida les configuracions dels serveis."""

    if not serveis_dir.is_dir():
        raise ErrorConfiguracio(f"Directori de serveis no disponible: {serveis_dir}")

    configuracions: dict[str, Configuracio] = {}

    for servei in serveis:
        try:
            configuracions[servei.id] = carregar_config(
                serveis_dir / servei.fitxer_config
            )

        except ErrorConfiguracio as exc:
            logger.error(
                "Configuració incorrecta de %s: %s",
                servei.nom,
                exc,
            )

    return configuracions


def main() -> None:
    """Inicialitza i executa el Supervisor LagaliaTIC."""

    inici = time.monotonic()

    logging.basicConfig(
        level=logging.INFO,
        format=("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"),
    )

    env_file = carregar_entorn()

    logger.info("Fitxer d'entorn: %s", env_file)

    interval = obtenir_interval()

    logger.info(
        "Interval de supervisió: %s s",
        interval,
    )

    topic_base = obtenir_topic_base()
    client_id = obtenir_client_id()
    discovery = discovery_habilitat()

    logger.info("MQTT topic base: %s", topic_base)
    logger.info("MQTT client ID: %s", client_id)
    logger.info("MQTT Discovery: %s", discovery)

    config_dir = obtenir_directori_config()
    serveis_dir = config_dir / "serveis"

    logger.info(
        "Directori de configuració: %s",
        config_dir,
    )

    serveis = obtenir_serveis()

    configuracions = carregar_configuracions(
        serveis,
        serveis_dir,
    )

    logger.info(
        "Serveis registrats: %s",
        len(serveis),
    )

    logger.info(
        "Serveis amb configuració vàlida: %s",
        len(configuracions),
    )

    logger.info(
        "Serveis amb errors de configuració: %s",
        len(serveis) - len(configuracions),
    )

    logger.info("LGT-TIC-Supervisor iniciat")

    if discovery:
        publicar_discovery_supervisor()

        for servei in serveis:
            servei.discovery()

    else:
        logger.info("MQTT Discovery desactivat")

    while True:
        executar_cicle(
            serveis=serveis,
            configuracions=configuracions,
            inici=inici,
        )

        time.sleep(interval)


if __name__ == "__main__":
    main()
