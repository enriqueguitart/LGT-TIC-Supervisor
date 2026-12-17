"""Proves d'integració del collector Proxmox."""

from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.collectors import (
    proxmox,
    temperatura,
)

from lgt_tic_supervisor.acquisition.ssh import (
    ErrorSSH,
)

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioProxmox,
    ConfiguracioSSH,
    obtenir_proxmox_node_ssh,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


@pytest.mark.parametrize("verificar_ssl", (True, False))
def test_connexio_proxmox(monkeypatch, verificar_ssl):
    config = ConfiguracioProxmox(
        host="proxmox.example",
        port=8006,
        usuari="supervisor@pve",
        token_id="supervisio",
        token_secret="secret",
        verificar_ssl=verificar_ssl,
    )

    monkeypatch.setattr(
        proxmox,
        "obtenir_proxmox",
        Mock(return_value=config),
    )

    api = Mock()

    monkeypatch.setattr(
        proxmox,
        "ProxmoxAPI",
        api,
    )

    assert proxmox.connectar_proxmox() is api.return_value

    api.assert_called_once_with(
        "proxmox.example",
        port=8006,
        user="supervisor@pve",
        token_name="supervisio",
        token_value="secret",
        verify_ssl=verificar_ssl,
    )


def test_error_configuracio_api(monkeypatch):
    monkeypatch.setattr(
        proxmox,
        "obtenir_proxmox",
        Mock(side_effect=ErrorConfiguracio("Error")),
    )

    api = Mock()

    monkeypatch.setattr(proxmox, "ProxmoxAPI", api)

    with pytest.raises(ErrorConfiguracio):
        proxmox.connectar_proxmox()

    api.assert_not_called()


@pytest.fixture
def ssh_simulat(monkeypatch, tmp_path):
    config = ConfiguracioSSH(
        host="proxmox.example",
        port=22,
        usuari="supervisor",
        clau=tmp_path / "id_ed25519",
    )

    obtenir_config = Mock(return_value=config)
    executar = Mock(return_value="42500\n")

    monkeypatch.setattr(
        temperatura,
        "obtenir_proxmox_ssh",
        obtenir_config,
    )

    monkeypatch.setattr(
        temperatura,
        "executar_ssh",
        executar,
    )

    return config, obtenir_config, executar


def test_temperatura_correcta(ssh_simulat):
    config, obtenir_config, executar = ssh_simulat

    assert temperatura.recollir_temperatura() == 42.5

    obtenir_config.assert_called_once()

    executar.assert_called_once_with(
        config=config,
        comanda=temperatura.COMANDA_TEMPERATURA,
    )


@pytest.mark.parametrize(
    "sortida",
    ("", " ", "incorrecte", "42.5"),
)
def test_temperatura_no_disponible(
    ssh_simulat,
    sortida,
):
    _, _, executar = ssh_simulat

    executar.return_value = sortida

    assert temperatura.recollir_temperatura() is None


def test_temperatura_error_ssh(ssh_simulat):
    _, _, executar = ssh_simulat

    executar.side_effect = ErrorSSH("Error simulat")

    assert temperatura.recollir_temperatura() is None


def test_temperatura_error_configuracio(ssh_simulat):
    _, obtenir_config, executar = ssh_simulat

    obtenir_config.side_effect = ErrorConfiguracio("Error simulat")

    assert temperatura.recollir_temperatura() is None

    executar.assert_not_called()


def test_node_configurat(monkeypatch):
    monkeypatch.setenv(
        "PROXMOX_SSH_NODE",
        "pve01",
    )

    assert obtenir_proxmox_node_ssh() == "pve01"


def test_node_no_configurat(monkeypatch):
    monkeypatch.delenv(
        "PROXMOX_SSH_NODE",
        raising=False,
    )

    with pytest.raises(ErrorConfiguracio):
        obtenir_proxmox_node_ssh()


def test_temperatura_node_correcte(monkeypatch):
    monkeypatch.setenv(
        "PROXMOX_SSH_NODE",
        "pve01",
    )

    recollir = Mock(return_value=42.5)

    monkeypatch.setattr(
        proxmox,
        "recollir_temperatura",
        recollir,
    )

    assert proxmox.recollir_temperatura_node("pve01") == 42.5

    recollir.assert_called_once()


def test_temperatura_altre_node(monkeypatch):
    monkeypatch.setenv(
        "PROXMOX_SSH_NODE",
        "pve01",
    )

    recollir = Mock(return_value=42.5)

    monkeypatch.setattr(
        proxmox,
        "recollir_temperatura",
        recollir,
    )

    assert proxmox.recollir_temperatura_node("pve02") is None

    recollir.assert_not_called()


def test_temperatura_node_no_configurat(monkeypatch):
    monkeypatch.delenv(
        "PROXMOX_SSH_NODE",
        raising=False,
    )

    recollir = Mock(return_value=42.5)

    monkeypatch.setattr(
        proxmox,
        "recollir_temperatura",
        recollir,
    )

    assert proxmox.recollir_temperatura_node("pve01") is None

    recollir.assert_not_called()


@pytest.mark.parametrize(
    "verificar_ssl, amb_ca",
    [
        (True, False),
        (False, False),
        (True, True),
    ],
)
def test_connectar_proxmox_configuracio_tls(
    monkeypatch, tmp_path, verificar_ssl, amb_ca
):
    from unittest.mock import Mock

    import lgt_tic_supervisor.collectors.proxmox as modul
    from lgt_tic_supervisor.configuration.connections import (
        ConfiguracioProxmox,
    )

    ca = tmp_path / "proxmox-ca.pem" if amb_ca else None

    config = ConfiguracioProxmox(
        host="proxmox.example",
        port=8006,
        usuari="supervisor@pve",
        token_id="dev",
        token_secret="secret-prova",
        verificar_ssl=verificar_ssl,
        ca_file=ca,
    )

    api = Mock()

    monkeypatch.setattr(modul, "obtenir_proxmox", lambda: config)
    monkeypatch.setattr(modul, "ProxmoxAPI", api)

    resultat = modul.connectar_proxmox()

    api.assert_called_once_with(
        "proxmox.example",
        port=8006,
        user="supervisor@pve",
        token_name="dev",
        token_value="secret-prova",
        verify_ssl=str(ca) if amb_ca else verificar_ssl,
    )

    assert resultat is api.return_value


@pytest.mark.parametrize(
    "mem, maxmem, esperat",
    [
        (50, 100, 50.0),
        (0, 100, 0.0),
        (100, 100, 100.0),
        (120, 100, 100.0),
        (50, 0, 0.0),
        (1, 3, 33.3),
    ],
)
def test_calcular_memoria_pct(mem, maxmem, esperat):
    assert proxmox.calcular_memoria_pct(mem, maxmem) == esperat


def test_memoria_vm_running():
    api = Mock()
    qemu = api.nodes.return_value.qemu.return_value

    qemu.status.current.get.return_value = {
        "mem": 9601826816,
        "maxmem": 10737418240,
    }

    vm = {
        "vmid": 200,
        "status": "running",
    }

    resultat = proxmox.recollir_memoria_vm(api, "pve01", vm)

    assert resultat == 89.4

    api.nodes.assert_called_once_with("pve01")
    api.nodes.return_value.qemu.assert_called_once_with(200)
    qemu.status.current.get.assert_called_once()
    qemu.agent.assert_not_called()


def test_memoria_vm_stopped():
    api = Mock()

    vm = {
        "vmid": 200,
        "status": "stopped",
    }

    assert proxmox.recollir_memoria_vm(api, "pve01", vm) == 0.0

    api.nodes.assert_not_called()


def test_memoria_vm_maxmem_alternativa():
    api = Mock()
    qemu = api.nodes.return_value.qemu.return_value

    qemu.status.current.get.return_value = {
        "mem": 40,
    }

    vm = {
        "vmid": 200,
        "status": "running",
        "maxmem": 100,
    }

    assert proxmox.recollir_memoria_vm(api, "pve01", vm) == 40.0

    qemu.agent.assert_not_called()


def test_memoria_vm_error_api():
    api = Mock()
    qemu = api.nodes.return_value.qemu.return_value

    qemu.status.current.get.side_effect = RuntimeError("Error API simulat")

    vm = {
        "vmid": 200,
        "status": "running",
    }

    with pytest.raises(RuntimeError):
        proxmox.recollir_memoria_vm(api, "pve01", vm)

    qemu.agent.assert_not_called()
