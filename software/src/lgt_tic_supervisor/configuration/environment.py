"""Configuració de l'entorn del Supervisor LagaliaTIC."""

import os
from pathlib import Path

from dotenv import load_dotenv

from lgt_tic_supervisor.configuration.paths import DEFAULT_ENV_FILE


def carregar_entorn() -> Path:
    """Carrega les variables d'entorn del Supervisor."""

    env_file = (
        Path(
            os.getenv(
                "LGT_TIC_SUPERVISOR_ENV_FILE",
                str(DEFAULT_ENV_FILE),
            )
        )
        .expanduser()
        .resolve()
    )

    load_dotenv(env_file, override=False)

    return env_file
