"""Configuració MQTT del Supervisor LagaliaTIC."""

import os
import re


DEV_TOPIC_BASE = "lagaliatic/dev/supervisio"
DEV_CLIENT_ID = "lgt-tic-supervisor-dev"
DEV_DISCOVERY_HOST = "192.168.10.20"
DEV_DISCOVERY_PORT = 1883


def obtenir_topic_base() -> str:
    """Retorna i valida el topic base de desenvolupament."""

    topic_base = (
        os.getenv(
            "MQTT_TOPIC_BASE",
            DEV_TOPIC_BASE,
        )
        .strip()
        .rstrip("/")
    )

    if topic_base != DEV_TOPIC_BASE:
        raise RuntimeError(f"Topic base MQTT no autoritzat: {topic_base}")

    return topic_base


def obtenir_client_id() -> str:
    """Retorna i valida l'identificador MQTT."""

    client_id = os.getenv(
        "MQTT_CLIENT_ID",
        DEV_CLIENT_ID,
    ).strip()

    if client_id != DEV_CLIENT_ID:
        raise RuntimeError(f"Client ID MQTT no autoritzat: {client_id}")

    return client_id


def validar_broker_discovery(host: str, port: int | str) -> None:
    """Limita el Discovery al broker de HA-dev."""

    if host.strip() != DEV_DISCOVERY_HOST or str(port).strip() != str(DEV_DISCOVERY_PORT):
        raise RuntimeError("MQTT Discovery només autoritzat al broker de HA-dev")


def discovery_habilitat() -> bool:
    """Comprova si es permet publicar MQTT Discovery."""

    valor = (
        os.getenv(
            "MQTT_DISCOVERY_ENABLED",
            "false",
        )
        .strip()
        .lower()
    )

    if valor not in ("true", "false"):
        raise RuntimeError("Valor MQTT_DISCOVERY_ENABLED no vàlid")

    if valor == "true":
        obtenir_topic_base()
        obtenir_client_id()
        validar_broker_discovery(
            os.getenv("MQTT_HOST", ""),
            os.getenv("MQTT_PORT", str(DEV_DISCOVERY_PORT)),
        )

    return valor == "true"


def construir_topic(sufix: str) -> str:
    """Construeix un topic de publicació del Supervisor."""

    return f"{obtenir_topic_base()}/{sufix.lstrip('/')}"


def validar_topic_publicacio(topic: str) -> None:
    """Impedeix publicacions fora de l'entorn de desenvolupament."""

    prefix = f"{obtenir_topic_base()}/"

    if (
        re.fullmatch(r"homeassistant/sensor/lagaliatic_[a-z0-9_]+/config", topic)
        and discovery_habilitat()
    ):
        return

    if (
        not topic.startswith(prefix)
        or not topic[len(prefix) :]
        or any(caracter in topic for caracter in ("#", "+", "\x00"))
    ):
        raise RuntimeError(f"Publicació MQTT no autoritzada: {topic}")


DEFAULT_TOPIC_DOCKER = "homenetwork/recollida/docker"
DEFAULT_TOPIC_RRE = "homenetwork/recollida/rre"


def _obtenir_topic_adquisicio(
    variable: str,
    defecte: str,
) -> str:
    """Obté i valida un topic MQTT d'adquisició."""

    topic = os.getenv(variable, defecte).strip()

    if not topic or any(c in topic for c in ("#", "+", "\x00")):
        raise ValueError(f"Topic MQTT no vàlid: {variable}")

    return topic


def obtenir_topic_docker() -> str:
    """Retorna el topic d'adquisició de Docker."""

    return _obtenir_topic_adquisicio(
        "MQTT_SOURCE_TOPIC_DOCKER",
        DEFAULT_TOPIC_DOCKER,
    )


def obtenir_topic_rre() -> str:
    """Retorna el topic d'adquisició de RRE."""

    return _obtenir_topic_adquisicio(
        "MQTT_SOURCE_TOPIC_RRE",
        DEFAULT_TOPIC_RRE,
    )
