"""Punt d'entrada del Supervisor LagaliaTIC."""

import logging
import time

from pathlib import Path

import yaml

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

from lgt_tic_supervisor.core.models import Configuracio
from lgt_tic_supervisor.core.services import obtenir_serveis
from lgt_tic_supervisor.core.supervisor import executar_cicle

from lgt_tic_supervisor.publishers.supervisor_discovery import (
    publicar_discovery_supervisor,
)


INTERVAL = 60

logger = logging.getLogger(__name__)


def carregar_config(path: Path) -> Configuracio:
    """Carrega la configuració YAML d'un servei."""

    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> None:
    """Inicialitza i executa el Supervisor LagaliaTIC."""

    inici = time.monotonic()

    logging.basicConfig(
        level=logging.INFO,
        format=("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"),
    )

    env_file = carregar_entorn()

    logger.info("Fitxer d'entorn: %s", env_file)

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

    configuracions = {
        servei.id: carregar_config(serveis_dir / servei.fitxer_config)
        for servei in serveis
    }

    logger.info(
        "Serveis configurats: %s",
        len(serveis),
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

        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
