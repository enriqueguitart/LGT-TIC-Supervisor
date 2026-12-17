"""Proves de configuració de les connexions."""

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.configuration.connections import (
    obtenir_mqtt_publicacio,
    obtenir_mqtt_adquisicio,
    obtenir_proxmox,
    obtenir_proxmox_ssh,
    obtenir_pc_asterix_ssh,
    obtenir_headscale,
)


@pytest.fixture
def entorn(monkeypatch, tmp_path):
    clau = tmp_path / "id_ed25519"
    clau.write_text("clau simulada", encoding="utf-8")
    clau.chmod(0o600)

    variables = {
        "MQTT_HOST": "broker-publicacio",
        "MQTT_PORT": "1883",
        "MQTT_USER": "supervisor",
        "MQTT_PASSWORD": "secret-publicacio",
        "MQTT_SOURCE_HOST": "broker-adquisicio",
        "MQTT_SOURCE_PORT": "1884",
        "MQTT_SOURCE_USER": "collector",
        "MQTT_SOURCE_PASSWORD": "secret-adquisicio",
        "PROXMOX_HOST": "proxmox",
        "PROXMOX_PORT": "8006",
        "PROXMOX_USER": "supervisor@pve",
        "PROXMOX_TOKEN_ID": "supervisio",
        "PROXMOX_TOKEN_SECRET": "secret-proxmox",
        "PROXMOX_VERIFY_SSL": "true",
        "PROXMOX_SSH_HOST": "",
        "PROXMOX_SSH_PORT": "22",
        "PROXMOX_SSH_USER": "supervisor",
        "PROXMOX_SSH_KEY": str(clau),
        "PC_ASTERIX_SSH_HOST": "asterix",
        "PC_ASTERIX_SSH_PORT": "22",
        "PC_ASTERIX_SSH_USER": "usuari",
        "PC_ASTERIX_SSH_KEY": str(clau),
        "HEADSCALE_URL": "https://headscale.example/",
        "HEADSCALE_API_KEY": "secret-headscale",
    }

    for nom, valor in variables.items():
        monkeypatch.setenv(nom, valor)

    return clau


def test_mqtt_publicacio(entorn):
    config = obtenir_mqtt_publicacio()

    assert config.host == "broker-publicacio"
    assert config.port == 1883
    assert config.usuari == "supervisor"
    assert config.contrasenya == "secret-publicacio"
    assert config.contrasenya not in repr(config)


def test_mqtt_adquisicio(entorn):
    config = obtenir_mqtt_adquisicio()

    assert config.host == "broker-adquisicio"
    assert config.port == 1884
    assert config.usuari == "collector"
    assert config.contrasenya == "secret-adquisicio"
    assert config.contrasenya not in repr(config)


def test_proxmox(entorn):
    config = obtenir_proxmox()

    assert config.host == "proxmox"
    assert config.port == 8006
    assert config.usuari == "supervisor@pve"
    assert config.token_id == "supervisio"
    assert config.verificar_ssl is True
    assert config.token_secret not in repr(config)


def test_proxmox_ssh(entorn):
    config = obtenir_proxmox_ssh()

    assert config.host == "proxmox"
    assert config.port == 22
    assert config.usuari == "supervisor"
    assert config.clau == entorn


def test_proxmox_ssh_host_independent(
    entorn,
    monkeypatch,
):
    monkeypatch.setenv(
        "PROXMOX_SSH_HOST",
        "proxmox-ssh",
    )

    assert obtenir_proxmox_ssh().host == "proxmox-ssh"


def test_pc_asterix_ssh(entorn):
    config = obtenir_pc_asterix_ssh()

    assert config.host == "asterix"
    assert config.port == 22
    assert config.usuari == "usuari"
    assert config.clau == entorn


def test_headscale(entorn):
    config = obtenir_headscale()

    assert config.url == "https://headscale.example"
    assert config.api_key == "secret-headscale"
    assert config.api_key not in repr(config)


@pytest.mark.parametrize(
    "valor",
    ("0", "-1", "65536", "abc", ""),
)
def test_port_invalid(entorn, monkeypatch, valor):
    monkeypatch.setenv("MQTT_PORT", valor)

    with pytest.raises(
        ErrorConfiguracio,
        match="MQTT_PORT",
    ):
        obtenir_mqtt_publicacio()


def test_port_per_defecte(entorn, monkeypatch):
    monkeypatch.delenv("MQTT_PORT")

    assert obtenir_mqtt_publicacio().port == 1883


@pytest.mark.parametrize(
    "variable, funcio",
    (
        ("MQTT_HOST", obtenir_mqtt_publicacio),
        ("MQTT_PASSWORD", obtenir_mqtt_publicacio),
        ("MQTT_SOURCE_HOST", obtenir_mqtt_adquisicio),
        ("MQTT_SOURCE_PASSWORD", obtenir_mqtt_adquisicio),
        ("PROXMOX_TOKEN_SECRET", obtenir_proxmox),
        ("PROXMOX_SSH_USER", obtenir_proxmox_ssh),
        ("PC_ASTERIX_SSH_KEY", obtenir_pc_asterix_ssh),
        ("HEADSCALE_API_KEY", obtenir_headscale),
    ),
)
def test_variable_obligatoria(
    entorn,
    monkeypatch,
    variable,
    funcio,
):
    monkeypatch.delenv(variable)

    with pytest.raises(
        ErrorConfiguracio,
        match=variable,
    ):
        funcio()


def test_clau_ssh_inexistent(entorn, monkeypatch):
    monkeypatch.setenv(
        "PC_ASTERIX_SSH_KEY",
        str(entorn.parent / "inexistent"),
    )

    with pytest.raises(
        ErrorConfiguracio,
        match="Clau SSH no disponible",
    ):
        obtenir_pc_asterix_ssh()


def test_ssl_desactivat(entorn, monkeypatch):
    monkeypatch.setenv(
        "PROXMOX_VERIFY_SSL",
        "false",
    )

    assert obtenir_proxmox().verificar_ssl is False


def test_ssl_invalid(entorn, monkeypatch):
    monkeypatch.setenv(
        "PROXMOX_VERIFY_SSL",
        "incorrecte",
    )

    with pytest.raises(
        ErrorConfiguracio,
        match="PROXMOX_VERIFY_SSL",
    ):
        obtenir_proxmox()


@pytest.mark.parametrize(
    "url",
    (
        "http://headscale.example",
        "headscale.example",
        "https://",
        "https://user:password@headscale.example",
        "https://headscale.example:abc",
    ),
)
def test_headscale_url_invalida(
    entorn,
    monkeypatch,
    url,
):
    monkeypatch.setenv("HEADSCALE_URL", url)

    with pytest.raises(
        ErrorConfiguracio,
        match="HEADSCALE_URL",
    ):
        obtenir_headscale()


def test_independencia_connexions(entorn, monkeypatch):
    monkeypatch.delenv("PROXMOX_TOKEN_SECRET")

    with pytest.raises(ErrorConfiguracio):
        obtenir_proxmox()

    assert obtenir_proxmox_ssh().host == "proxmox"
    assert obtenir_mqtt_adquisicio().port == 1884
    assert obtenir_pc_asterix_ssh().host == "asterix"


def test_secret_conserva_espais(entorn, monkeypatch):
    monkeypatch.setenv(
        "MQTT_PASSWORD",
        " secret amb espais ",
    )

    assert obtenir_mqtt_publicacio().contrasenya == " secret amb espais "


@pytest.fixture
def entorn_proxmox_tls(monkeypatch):
    monkeypatch.setenv("PROXMOX_HOST", "proxmox.example")
    monkeypatch.setenv("PROXMOX_PORT", "8006")
    monkeypatch.setenv("PROXMOX_USER", "supervisor@pve")
    monkeypatch.setenv("PROXMOX_TOKEN_ID", "dev")
    monkeypatch.setenv("PROXMOX_TOKEN_SECRET", "secret-prova")
    monkeypatch.delenv("PROXMOX_VERIFY_SSL", raising=False)
    monkeypatch.delenv("PROXMOX_CA_FILE", raising=False)


def test_proxmox_tls_predeterminat(entorn_proxmox_tls):
    config = obtenir_proxmox()

    assert config.verificar_ssl is True
    assert config.ca_file is None
    assert config.verify_ssl is True


def test_proxmox_tls_ca_buida(entorn_proxmox_tls, monkeypatch):
    monkeypatch.setenv("PROXMOX_CA_FILE", "  ")

    assert obtenir_proxmox().verify_ssl is True


def test_proxmox_tls_ca_especifica(entorn_proxmox_tls, monkeypatch, tmp_path):
    ca = tmp_path / "proxmox-ca.pem"
    ca.write_text("certificat de prova")

    monkeypatch.setenv("PROXMOX_CA_FILE", str(ca))

    config = obtenir_proxmox()

    assert config.verificar_ssl is True
    assert config.ca_file == ca.resolve()
    assert config.verify_ssl == str(ca.resolve())


def test_proxmox_tls_expansio_home(entorn_proxmox_tls, monkeypatch, tmp_path):
    ca = tmp_path / "proxmox-ca.pem"
    ca.write_text("certificat de prova")

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PROXMOX_CA_FILE", "~/proxmox-ca.pem")

    assert obtenir_proxmox().verify_ssl == str(ca.resolve())


def test_proxmox_tls_ca_inexistent(entorn_proxmox_tls, monkeypatch, tmp_path):
    monkeypatch.setenv(
        "PROXMOX_CA_FILE",
        str(tmp_path / "inexistent.pem"),
    )

    with pytest.raises(ErrorConfiguracio, match="PROXMOX_CA_FILE"):
        obtenir_proxmox()


def test_proxmox_tls_ca_directori(entorn_proxmox_tls, monkeypatch, tmp_path):
    monkeypatch.setenv("PROXMOX_CA_FILE", str(tmp_path))

    with pytest.raises(ErrorConfiguracio, match="PROXMOX_CA_FILE"):
        obtenir_proxmox()


def test_proxmox_tls_ca_no_llegible(entorn_proxmox_tls, monkeypatch, tmp_path):
    ca = tmp_path / "proxmox-ca.pem"
    ca.write_text("certificat de prova")

    monkeypatch.setenv("PROXMOX_CA_FILE", str(ca))
    monkeypatch.setattr(
        "lgt_tic_supervisor.configuration.connections.os.access",
        lambda *args: False,
    )

    with pytest.raises(ErrorConfiguracio, match="no és llegible"):
        obtenir_proxmox()


def test_proxmox_tls_desactivat(entorn_proxmox_tls, monkeypatch):
    monkeypatch.setenv("PROXMOX_VERIFY_SSL", "false")

    config = obtenir_proxmox()

    assert config.ca_file is None
    assert config.verify_ssl is False


def test_proxmox_tls_configuracio_contradictoria(
    entorn_proxmox_tls, monkeypatch, tmp_path
):
    ca = tmp_path / "proxmox-ca.pem"
    ca.write_text("certificat de prova")

    monkeypatch.setenv("PROXMOX_VERIFY_SSL", "false")
    monkeypatch.setenv("PROXMOX_CA_FILE", str(ca))

    with pytest.raises(ErrorConfiguracio, match="incompatible"):
        obtenir_proxmox()
