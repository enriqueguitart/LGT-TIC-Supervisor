"""Configuració de l'entorn del Supervisor LagaliaTIC."""

import logging
import os

from pathlib import Path

from dotenv import load_dotenv

from lgt_tic_supervisor.configuration.paths import (
    DEFAULT_ENV_FILE,
)


logger = logging.getLogger(__name__)


def carregar_entorn() -> Path:
    """Carrega les variables d'entorn del Supervisor."""

    env_configurat = os.getenv("LGT_TIC_SUPERVISOR_ENV_FILE")

    env_file = (
        Path(env_configurat if env_configurat is not None else DEFAULT_ENV_FILE)
        .expanduser()
        .resolve()
    )

    if not env_file.is_file():
        if env_configurat is not None:
            logger.warning(
                "Fitxer d'entorn configurat no disponible: %s",
                env_file,
            )

        return env_file

    load_dotenv(env_file, override=False)

    return env_file
