import json
import subprocess


SSH_KEY = "/root/.ssh/id_ed25519_asterix"
REMOTE_USER = "enric"
REMOTE_HOST = "192.168.10.20"


def executar_remot(comanda):
    resultat = subprocess.run(
        [
            "ssh",
            "-i",
            SSH_KEY,
            f"{REMOTE_USER}@{REMOTE_HOST}",
            comanda,
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )

    return resultat.stdout.strip()


def recollir_temperatures():
    dades = executar_remot("sensors -j")
    return json.loads(dades)


def recollir_kopia():
    snapshots = json.loads(
        executar_remot("kopia snapshot list --json")
    )

    return {
        "versio": executar_remot("kopia --version"),
        "snapshots": snapshots,
    }


def recollir_eines():
    try:
        dades = json.loads(
            executar_remot(
                'cat "$HOME/Projectes/LagaliaTIC/lleida/Eines/estat.json"'
            )
        )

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

