"""Adquisició de dades de supervisió del PC Asterix."""

import json
import shlex

from lgt_tic_supervisor.acquisition.ssh import (
    executar_ssh,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_pc_asterix_ssh,
    obtenir_pc_asterix_eines_path,
)


def executar_remot(comanda: str) -> str:
    """Executa una comanda al PC Asterix."""

    return executar_ssh(
        config=obtenir_pc_asterix_ssh(),
        comanda=comanda,
    ).strip()


def recollir_temperatures():
    dades = executar_remot("sensors -j")
    return json.loads(dades)


def recollir_kopia():
    snapshots = json.loads(executar_remot("kopia snapshot list --json"))

    return {
        "versio": executar_remot("kopia --version"),
        "snapshots": snapshots,
    }


def recollir_eines():
    try:
        path = obtenir_pc_asterix_eines_path()

        if path.startswith("~/"):
            comanda = 'cat -- "$HOME"/' + shlex.quote(path[2:])
        else:
            comanda = f"cat -- {shlex.quote(path)}"

        dades = json.loads(executar_remot(comanda))

        if not isinstance(dades, dict):
            raise ValueError("Format JSON incorrecte")

        if dades.get("schema_version") != 1:
            raise ValueError("Versio de l'esquema no suportada")

        return {
            "disponible": True,
            "dades": dades,
            "error": None,
        }

    except Exception as exc:
        return {
            "disponible": False,
            "dades": {},
            "error": str(exc),
        }


def recollir_pc():
    return {
        "host": executar_remot("hostname"),
        "temperatures": recollir_temperatures(),
        "kopia": recollir_kopia(),
        "eines": recollir_eines(),
    }
