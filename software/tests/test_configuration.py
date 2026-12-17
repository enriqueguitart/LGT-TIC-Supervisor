"""Proves de configuració del Supervisor LagaliaTIC."""

import pytest

from pathlib import Path

from lgt_tic_supervisor.configuration.paths import (
    SOFTWARE_DIR,
    DEFAULT_CONFIG_DIR,
    DEFAULT_ENV_FILE,
    obtenir_directori_config,
)

from lgt_tic_supervisor.configuration.environment import (
    carregar_entorn,
)

from lgt_tic_supervisor.configuration.loader import (
    carregar_config,
)

BASE_DIR = Path(__file__).resolve().parents[1]


def test_directori_software():
    assert SOFTWARE_DIR == BASE_DIR
    assert SOFTWARE_DIR.is_dir()


def test_directori_config_per_defecte(monkeypatch):
    monkeypatch.delenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        raising=False,
    )

    assert DEFAULT_CONFIG_DIR == BASE_DIR / "conf"
    assert obtenir_directori_config() == DEFAULT_CONFIG_DIR
    assert DEFAULT_CONFIG_DIR.is_dir()


def test_directori_config_alternatiu(
    monkeypatch,
    tmp_path,
):
    config_dir = tmp_path / "config"
    config_dir.mkdir()

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        str(config_dir),
    )

    assert obtenir_directori_config() == config_dir


def test_fitxer_entorn_per_defecte():
    assert DEFAULT_ENV_FILE == BASE_DIR / ".env"


def test_carrega_entorn_alternatiu(
    monkeypatch,
    tmp_path,
):
    variable = "LGT_TEST_CONFIG_VALUE"

    monkeypatch.delenv(variable, raising=False)

    env_file = tmp_path / ".env.test"

    env_file.write_text(
        f"{variable}=valor_fitxer\n",
        encoding="utf-8",
    )

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_ENV_FILE",
        str(env_file),
    )

    assert carregar_entorn() == env_file

    import os

    assert os.getenv(variable) == "valor_fitxer"


def test_prioritat_variable_entorn(
    monkeypatch,
    tmp_path,
):
    variable = "LGT_TEST_CONFIG_VALUE"

    monkeypatch.setenv(variable, "valor_entorn")

    env_file = tmp_path / ".env.test"

    env_file.write_text(
        f"{variable}=valor_fitxer\n",
        encoding="utf-8",
    )

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_ENV_FILE",
        str(env_file),
    )

    assert carregar_entorn() == env_file

    import os

    assert os.getenv(variable) == "valor_entorn"


def test_fitxer_entorn_inexistent(
    monkeypatch,
    tmp_path,
):
    env_file = tmp_path / ".env.inexistent"

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_ENV_FILE",
        str(env_file),
    )

    assert not env_file.exists()
    assert carregar_entorn() == env_file
    assert not env_file.exists()


@pytest.mark.parametrize(
    "servei",
    (
        "proxmox",
        "docker",
        "zfs",
        "rre",
        "vpn",
        "pc-asterix",
    ),
)
def test_configuracio_servei(servei):
    path = DEFAULT_CONFIG_DIR / "serveis" / f"{servei}.yaml"

    assert path.is_file()

    config = carregar_config(path)

    assert isinstance(config, dict)
    assert config


def test_entorn_explicit_inexistent_avisa(
    monkeypatch,
    tmp_path,
    caplog,
):
    env_file = tmp_path / ".env.inexistent"

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_ENV_FILE",
        str(env_file),
    )

    assert carregar_entorn() == env_file

    assert "Fitxer d'entorn configurat no disponible" in caplog.text


def test_entorn_per_defecte_inexistent(
    monkeypatch,
    tmp_path,
    caplog,
):
    from lgt_tic_supervisor.configuration import environment

    env_file = tmp_path / ".env"

    monkeypatch.delenv(
        "LGT_TIC_SUPERVISOR_ENV_FILE",
        raising=False,
    )

    monkeypatch.setattr(
        environment,
        "DEFAULT_ENV_FILE",
        env_file,
    )

    assert carregar_entorn() == env_file

    assert "Fitxer d'entorn configurat no disponible" not in caplog.text
