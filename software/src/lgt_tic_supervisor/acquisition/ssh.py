"""Execució de comandes remotes mitjançant SSH."""

import subprocess

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioSSH,
)


CONNECT_TIMEOUT = 10
COMMAND_TIMEOUT = 15


class ErrorSSH(RuntimeError):
    """Error d'execució d'una comanda remota."""


def executar_ssh(
    config: ConfiguracioSSH,
    comanda: str,
    *,
    timeout: float = COMMAND_TIMEOUT,
) -> str:
    """Executa una comanda remota i retorna stdout."""

    arguments = [
        "ssh",
        "-T",
        "-i",
        str(config.clau),
        "-p",
        str(config.port),
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        f"ConnectTimeout={CONNECT_TIMEOUT}",
        "--",
        f"{config.usuari}@{config.host}",
        comanda,
    ]

    try:
        resultat = subprocess.run(
            arguments,
            capture_output=True,
            text=True,
            check=True,
            timeout=timeout,
        )

    except subprocess.TimeoutExpired:
        raise ErrorSSH(
            f"Temps d'execució SSH excedit: {config.host} ({timeout} s)"
        ) from None

    except subprocess.CalledProcessError as exc:
        raise ErrorSSH(
            f"Error d'execució SSH: {config.host} (codi {exc.returncode})"
        ) from None

    except FileNotFoundError:
        raise ErrorSSH("Client OpenSSH no disponible") from None

    except OSError:
        raise ErrorSSH(f"No es pot executar el client SSH: {config.host}") from None

    return resultat.stdout
