"""Proves del mecanisme compartit d'adquisició SSH."""

import subprocess

from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.acquisition import ssh

from lgt_tic_supervisor.acquisition.ssh import (
    CONNECT_TIMEOUT,
    COMMAND_TIMEOUT,
    ErrorSSH,
    executar_ssh,
)

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioSSH,
)


@pytest.fixture
def config(tmp_path):
    return ConfiguracioSSH(
        host="servidor.example",
        port=2222,
        usuari="supervisor",
        clau=tmp_path / "id_ed25519",
    )


@pytest.fixture
def executar_proces(monkeypatch):
    proces = Mock()

    monkeypatch.setattr(
        ssh.subprocess,
        "run",
        proces,
    )

    return proces


def test_execucio_correcta(config, executar_proces):
    executar_proces.return_value = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="resultat\n",
        stderr="",
    )

    assert (
        executar_ssh(
            config,
            "hostname",
        )
        == "resultat\n"
    )

    executar_proces.assert_called_once_with(
        [
            "ssh",
            "-T",
            "-i",
            str(config.clau),
            "-p",
            "2222",
            "-o",
            "BatchMode=yes",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            f"ConnectTimeout={CONNECT_TIMEOUT}",
            "--",
            "supervisor@servidor.example",
            "hostname",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=COMMAND_TIMEOUT,
    )


def test_timeout_personalitzat(
    config,
    executar_proces,
):
    executar_proces.return_value.stdout = "correcte"

    executar_ssh(
        config,
        "zpool status",
        timeout=30,
    )

    assert executar_proces.call_args.kwargs["timeout"] == 30


def test_sortida_buida(config, executar_proces):
    executar_proces.return_value.stdout = ""

    assert executar_ssh(config, "true") == ""


def test_timeout_excedit(config, executar_proces):
    executar_proces.side_effect = subprocess.TimeoutExpired(
        cmd=["ssh"],
        timeout=15,
    )

    with pytest.raises(
        ErrorSSH,
        match="Temps d'execució SSH excedit",
    ):
        executar_ssh(config, "hostname")


@pytest.mark.parametrize("codi", (1, 127, 255))
def test_error_execucio(
    config,
    executar_proces,
    codi,
):
    executar_proces.side_effect = subprocess.CalledProcessError(
        returncode=codi,
        cmd=["ssh"],
        stderr="Error remot",
    )

    with pytest.raises(
        ErrorSSH,
        match=f"codi {codi}",
    ):
        executar_ssh(config, "hostname")


def test_client_ssh_inexistent(
    config,
    executar_proces,
):
    executar_proces.side_effect = FileNotFoundError

    with pytest.raises(
        ErrorSSH,
        match="Client OpenSSH no disponible",
    ):
        executar_ssh(config, "hostname")


def test_error_sistema(config, executar_proces):
    executar_proces.side_effect = OSError("Error simulat")

    with pytest.raises(
        ErrorSSH,
        match="No es pot executar el client SSH",
    ):
        executar_ssh(config, "hostname")


def test_error_no_exposa_informacio(
    config,
    executar_proces,
):
    executar_proces.side_effect = subprocess.CalledProcessError(
        returncode=255,
        cmd=["ssh", "comanda-confidencial"],
        stderr="informacio-confidencial",
    )

    with pytest.raises(ErrorSSH) as error:
        executar_ssh(
            config,
            "comanda-confidencial",
        )

    missatge = str(error.value)

    assert "comanda-confidencial" not in missatge
    assert "informacio-confidencial" not in missatge
    assert str(config.clau) not in missatge
