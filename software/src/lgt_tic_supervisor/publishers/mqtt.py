"""Publicació MQTT del Supervisor LagaliaTIC."""

import json

from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioMQTT,
    obtenir_mqtt_publicacio,
)

from lgt_tic_supervisor.configuration.mqtt import (
    construir_topic,
    obtenir_client_id,
    validar_broker_discovery,
    validar_topic_publicacio,
)


PUBLISH_TIMEOUT = 10.0
KEEPALIVE = 60


def crear_client(config: ConfiguracioMQTT):
    """Crea el client MQTT de publicació."""

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=obtenir_client_id(),
    )

    client.username_pw_set(
        config.usuari,
        config.contrasenya,
    )

    return client


def publicar(topic, dades, retain=True):
    """Publica les dades i comprova la confirmació."""

    validar_topic_publicacio(topic)

    payload = json.dumps(
        dades,
        ensure_ascii=False,
        allow_nan=False,
    )

    config = obtenir_mqtt_publicacio()

    if topic.startswith("homeassistant/"):
        validar_broker_discovery(config.host, config.port)

    client = crear_client(config)

    connectat = False
    loop_iniciat = False

    try:
        resultat_connexio = client.connect(
            config.host,
            config.port,
            KEEPALIVE,
        )

        if resultat_connexio != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Error de connexió MQTT: {resultat_connexio}")

        connectat = True

        resultat_loop = client.loop_start()

        if resultat_loop != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Error iniciant el loop MQTT: {resultat_loop}")

        loop_iniciat = True

        resultat = client.publish(
            topic,
            payload,
            qos=1,
            retain=retain,
        )

        if resultat.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"Error de publicació MQTT: {resultat.rc}")

        resultat.wait_for_publish(
            timeout=PUBLISH_TIMEOUT,
        )

        if not resultat.is_published():
            raise TimeoutError(f"Publicació MQTT no confirmada: {topic}")

    finally:
        try:
            if connectat:
                client.disconnect()

        finally:
            if loop_iniciat:
                client.loop_stop()


def publicar_mqtt(servei, dades):
    """Publica l'estat d'un servei."""

    topic = construir_topic(f"{servei}/estat")

    dades["timestamp"] = datetime.now(timezone.utc).isoformat()

    publicar(topic, dades)

    return topic
