"""Gestió de les rutes del Supervisor LagaliaTIC."""

import os
from pathlib import Path


SOFTWARE_DIR = Path(__file__).resolve().parents[3]

DEFAULT_CONFIG_DIR = SOFTWARE_DIR / "conf"
DEFAULT_ENV_FILE = SOFTWARE_DIR / ".env"


def obtenir_directori_config() -> Path:
    """Retorna el directori de configuració del Supervisor."""

    return (
        Path(
            os.getenv(
                "LGT_TIC_SUPERVISOR_CONFIG_DIR",
                str(DEFAULT_CONFIG_DIR),
            )
        )
        .expanduser()
        .resolve()
    )
