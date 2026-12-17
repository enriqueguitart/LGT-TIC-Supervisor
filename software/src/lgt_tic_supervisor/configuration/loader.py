"""Càrrega i validació de la configuració YAML."""

from pathlib import Path

import yaml

from lgt_tic_supervisor.core.models import Configuracio


class ErrorConfiguracio(RuntimeError):
    """Error de càrrega o validació de la configuració."""


def carregar_config(path: Path) -> Configuracio:
    """Carrega i valida la configuració YAML d'un servei."""

    try:
        with path.open(encoding="utf-8") as fitxer:
            config = yaml.safe_load(fitxer)

    except FileNotFoundError as exc:
        raise ErrorConfiguracio(f"Fitxer de configuració inexistent: {path}") from exc

    except (OSError, UnicodeError) as exc:
        raise ErrorConfiguracio(
            f"No es pot llegir el fitxer de configuració: {path}"
        ) from exc

    except yaml.YAMLError as exc:
        raise ErrorConfiguracio(f"Sintaxi YAML incorrecta: {path}") from exc

    if config is None:
        raise ErrorConfiguracio(f"Configuració buida: {path}")

    if not isinstance(config, dict):
        raise ErrorConfiguracio(f"La configuració ha de ser un diccionari: {path}")

    if not config:
        raise ErrorConfiguracio(f"Configuració buida: {path}")

    if not all(isinstance(clau, str) for clau in config):
        raise ErrorConfiguracio(f"Claus de configuració no vàlides: {path}")

    return config
