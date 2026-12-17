"""Proves d'integració dels collectors SSH."""

from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.collectors import (
    zfs,
    pc_asterix,
)

from lgt_tic_supervisor.acquisition.ssh import (
    ErrorSSH,
)

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioSSH,
    obtenir_pc_asterix_eines_path,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


@pytest.fixture
def config(tmp_path):
    return ConfiguracioSSH(
        host="servidor.example",
        port=22,
        usuari="supervisor",
        clau=tmp_path / "id_ed25519",
    )


@pytest.fixture(
    params=[
        (zfs, "obtenir_proxmox_ssh"),
        (pc_asterix, "obtenir_pc_asterix_ssh"),
    ],
    ids=["zfs", "pc-asterix"],
)
def collector(request, monkeypatch, config):
    modul, funcio = request.param

    obtenir_config = Mock(return_value=config)
    executar = Mock(return_value="resultat\n")

    monkeypatch.setattr(
        modul,
        funcio,
        obtenir_config,
    )

    monkeypatch.setattr(
        modul,
        "executar_ssh",
        executar,
    )

    return modul, obtenir_config, executar


def test_execucio_remota(collector, config):
    modul, obtenir_config, executar = collector

    resultat = modul.executar_remot("hostname")

    if modul is zfs:
        assert resultat == "resultat\n"
    else:
        assert resultat == "resultat"

    obtenir_config.assert_called_once()

    executar.assert_called_once_with(
        config=config,
        comanda="hostname",
    )


def test_error_configuracio(collector):
    modul, obtenir_config, executar = collector

    obtenir_config.side_effect = ErrorConfiguracio("Configuració SSH incorrecta")

    with pytest.raises(ErrorConfiguracio):
        modul.executar_remot("hostname")

    executar.assert_not_called()


def test_error_ssh(collector):
    modul, _, executar = collector

    executar.side_effect = ErrorSSH("Servidor no disponible")

    with pytest.raises(ErrorSSH):
        modul.executar_remot("hostname")


def test_eines_ruta_per_defecte(monkeypatch):
    monkeypatch.delenv(
        "PC_ASTERIX_EINES_PATH",
        raising=False,
    )

    assert obtenir_pc_asterix_eines_path() == (
        "~/Projectes/LagaliaTIC/lleida/Eines/estat.json"
    )


def test_eines_ruta_buida(monkeypatch):
    monkeypatch.setenv(
        "PC_ASTERIX_EINES_PATH",
        "",
    )

    assert obtenir_pc_asterix_eines_path().startswith("~/")


def test_eines_ruta_personalitzada(monkeypatch):
    monkeypatch.setenv(
        "PC_ASTERIX_EINES_PATH",
        "/opt/eines/estat.json",
    )

    assert obtenir_pc_asterix_eines_path() == ("/opt/eines/estat.json")


@pytest.mark.parametrize(
    "path",
    (
        "estat.json",
        "eines/estat.json",
        "/opt/eines/\n",
        "/opt/eines/\x00estat.json",
    ),
)
def test_eines_ruta_invalida(monkeypatch, path):
    if "\x00" in path:
        monkeypatch.setattr(
            "lgt_tic_supervisor.configuration.connections.os.getenv",
            lambda *args: path,
        )
    else:
        monkeypatch.setenv(
            "PC_ASTERIX_EINES_PATH",
            path,
        )

    with pytest.raises(ErrorConfiguracio):
        obtenir_pc_asterix_eines_path()


@pytest.mark.parametrize(
    "path, comanda",
    (
        (
            "~/eines/estat.json",
            'cat -- "$HOME"/eines/estat.json',
        ),
        (
            "/opt/les eines/estat.json",
            "cat -- '/opt/les eines/estat.json'",
        ),
    ),
)
def test_eines_adquisicio(
    monkeypatch,
    path,
    comanda,
):
    monkeypatch.setenv(
        "PC_ASTERIX_EINES_PATH",
        path,
    )

    executar = Mock(return_value='{"schema_version": 1}')

    monkeypatch.setattr(
        pc_asterix,
        "executar_remot",
        executar,
    )

    assert pc_asterix.recollir_eines() == {
        "disponible": True,
        "dades": {"schema_version": 1},
        "error": None,
    }

    executar.assert_called_once_with(comanda)


def test_eines_error_ssh(monkeypatch):
    monkeypatch.delenv(
        "PC_ASTERIX_EINES_PATH",
        raising=False,
    )

    monkeypatch.setattr(
        pc_asterix,
        "executar_remot",
        Mock(side_effect=ErrorSSH("Error simulat")),
    )

    resultat = pc_asterix.recollir_eines()

    assert resultat["disponible"] is False
    assert resultat["dades"] == {}
    assert resultat["error"] == "Error simulat"
