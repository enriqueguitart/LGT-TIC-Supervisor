"""Configuració de les connexions del Supervisor."""

import os

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


@dataclass(frozen=True, slots=True)
class ConfiguracioMQTT:
    host: str
    port: int
    usuari: str
    contrasenya: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ConfiguracioProxmox:
    host: str
    port: int
    usuari: str
    token_id: str
    token_secret: str = field(repr=False)
    verificar_ssl: bool = True
    ca_file: Path | None = None

    @property
    def verify_ssl(self) -> bool | str:
        """Retorna el paràmetre de verificació TLS."""
        if self.ca_file is not None:
            return str(self.ca_file)

        return self.verificar_ssl


@dataclass(frozen=True, slots=True)
class ConfiguracioSSH:
    host: str
    port: int
    usuari: str
    clau: Path


@dataclass(frozen=True, slots=True)
class ConfiguracioHeadscale:
    url: str
    api_key: str = field(repr=False)


def _obligatori(nom: str) -> str:
    """Obté una variable d'entorn obligatòria."""

    valor = os.getenv(nom, "").strip()

    if not valor:
        raise ErrorConfiguracio(f"Variable d'entorn obligatòria: {nom}")

    return valor


def _secret(nom: str) -> str:
    """Obté una credencial sense alterar-ne el contingut."""

    valor = os.getenv(nom, "")

    if not valor.strip():
        raise ErrorConfiguracio(f"Credencial obligatòria: {nom}")

    return valor


def _port(nom: str, defecte: int) -> int:
    """Obté i valida un port TCP."""

    valor = os.getenv(nom, str(defecte))

    try:
        port = int(valor)

    except ValueError as exc:
        raise ErrorConfiguracio(f"Port no vàlid: {nom}") from exc

    if not 1 <= port <= 65535:
        raise ErrorConfiguracio(f"Port fora de rang: {nom}")

    return port


def _boolea(nom: str, defecte: bool) -> bool:
    """Obté i valida un valor booleà."""

    valor = (
        os.getenv(
            nom,
            str(defecte),
        )
        .strip()
        .lower()
    )

    if valor == "true":
        return True

    if valor == "false":
        return False

    raise ErrorConfiguracio(f"{nom} ha de ser true o false")


def _clau_ssh(nom: str) -> Path:
    """Obté i valida la ruta d'una clau SSH."""

    path = Path(_obligatori(nom)).expanduser().resolve()

    if not path.is_file():
        raise ErrorConfiguracio(f"Clau SSH no disponible: {nom}")

    if not os.access(path, os.R_OK):
        raise ErrorConfiguracio(f"Clau SSH no llegible: {nom}")

    return path


def _obtenir_ca_proxmox(
    verificar_ssl: bool,
) -> Path | None:
    """Valida el fitxer CA opcional de Proxmox."""

    valor = os.getenv("PROXMOX_CA_FILE", "").strip()

    if not valor:
        return None

    if not verificar_ssl:
        raise ErrorConfiguracio(
            "PROXMOX_CA_FILE és incompatible amb PROXMOX_VERIFY_SSL=false"
        )

    try:
        ruta = Path(valor).expanduser().resolve()

        if not ruta.is_file():
            raise ErrorConfiguracio(f"PROXMOX_CA_FILE no és un fitxer vàlid: {ruta}")

        if not os.access(ruta, os.R_OK):
            raise ErrorConfiguracio(f"PROXMOX_CA_FILE no és llegible: {ruta}")

    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, ErrorConfiguracio):
            raise

        raise ErrorConfiguracio("Ruta incorrecta a PROXMOX_CA_FILE") from exc

    return ruta


def obtenir_mqtt_publicacio() -> ConfiguracioMQTT:
    """Configuració MQTT de publicació."""

    return ConfiguracioMQTT(
        host=_obligatori("MQTT_HOST"),
        port=_port("MQTT_PORT", 1883),
        usuari=_obligatori("MQTT_USER"),
        contrasenya=_secret("MQTT_PASSWORD"),
    )


def obtenir_mqtt_adquisicio() -> ConfiguracioMQTT:
    """Configuració MQTT d'adquisició."""

    return ConfiguracioMQTT(
        host=_obligatori("MQTT_SOURCE_HOST"),
        port=_port("MQTT_SOURCE_PORT", 1883),
        usuari=_obligatori("MQTT_SOURCE_USER"),
        contrasenya=_secret("MQTT_SOURCE_PASSWORD"),
    )


def obtenir_proxmox() -> ConfiguracioProxmox:
    """Obté i valida la configuració de l'API Proxmox."""

    verificar_ssl = _boolea(
        "PROXMOX_VERIFY_SSL",
        True,
    )

    return ConfiguracioProxmox(
        host=_obligatori("PROXMOX_HOST"),
        port=_port("PROXMOX_PORT", 8006),
        usuari=_obligatori("PROXMOX_USER"),
        token_id=_obligatori("PROXMOX_TOKEN_ID"),
        token_secret=_secret("PROXMOX_TOKEN_SECRET"),
        verificar_ssl=verificar_ssl,
        ca_file=_obtenir_ca_proxmox(verificar_ssl),
    )


def obtenir_proxmox_ssh() -> ConfiguracioSSH:
    """Configuració SSH del servidor Proxmox."""

    host = os.getenv(
        "PROXMOX_SSH_HOST",
        "",
    ).strip()

    if not host:
        host = _obligatori("PROXMOX_HOST")

    return ConfiguracioSSH(
        host=host,
        port=_port("PROXMOX_SSH_PORT", 22),
        usuari=_obligatori("PROXMOX_SSH_USER"),
        clau=_clau_ssh("PROXMOX_SSH_KEY"),
    )


def obtenir_pc_asterix_ssh() -> ConfiguracioSSH:
    """Configuració SSH del PC Asterix."""

    return ConfiguracioSSH(
        host=_obligatori("PC_ASTERIX_SSH_HOST"),
        port=_port("PC_ASTERIX_SSH_PORT", 22),
        usuari=_obligatori("PC_ASTERIX_SSH_USER"),
        clau=_clau_ssh("PC_ASTERIX_SSH_KEY"),
    )


def obtenir_headscale() -> ConfiguracioHeadscale:
    """Configuració de l'API de Headscale."""

    url = _obligatori("HEADSCALE_URL").rstrip("/")

    try:
        parts = urlsplit(url)

        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
        ):
            raise ValueError

        # Força la validació del port, si existeix.
        _ = parts.port

    except ValueError:
        raise ErrorConfiguracio(
            "HEADSCALE_URL ha de ser una URL HTTPS vàlida"
        ) from None

    return ConfiguracioHeadscale(
        url=url,
        api_key=_secret("HEADSCALE_API_KEY"),
    )


DEFAULT_PC_ASTERIX_EINES_PATH = "~/Projectes/LagaliaTIC/lleida/Eines/estat.json"


def obtenir_pc_asterix_eines_path() -> str:
    """Retorna la ruta remota de l'estat d'Eines."""

    valor = os.getenv(
        "PC_ASTERIX_EINES_PATH",
        DEFAULT_PC_ASTERIX_EINES_PATH,
    )

    if any(c in valor for c in ("\x00", "\n", "\r")):
        raise ErrorConfiguracio("Ruta no vàlida: PC_ASTERIX_EINES_PATH")

    path = valor.strip() or DEFAULT_PC_ASTERIX_EINES_PATH

    if not path.startswith(("/", "~/")):
        raise ErrorConfiguracio("Ruta no vàlida: PC_ASTERIX_EINES_PATH")

    return path


def obtenir_proxmox_node_ssh() -> str:
    """Retorna el nom del node Proxmox supervisat per SSH."""

    return _obligatori("PROXMOX_SSH_NODE")
