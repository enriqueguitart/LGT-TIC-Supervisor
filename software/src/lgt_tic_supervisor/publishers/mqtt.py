"""Publicació MQTT del Supervisor LagaliaTIC."""

import json
import os

from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from lgt_tic_supervisor.configuration.mqtt import (
    construir_topic,
    obtenir_client_id,
    validar_topic_publicacio,
)


PUBLISH_TIMEOUT = 10.0


def crear_client():
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=obtenir_client_id(),
    )

    client.username_pw_set(
        os.getenv("MQTT_USER"),
        os.getenv("MQTT_PASSWORD"),
    )

    return client


def publicar(topic, dades, retain=True):
    # Validació abans de crear el client o establir la connexió.
    validar_topic_publicacio(topic)

    payload = json.dumps(dades, ensure_ascii=False)

    client = crear_client()
    connectat = False
    loop_iniciat = False

    try:
        resultat_connexio = client.connect(
            os.getenv("MQTT_HOST"),
            int(os.getenv("MQTT_PORT", "1883")),
            60,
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

        resultat.wait_for_publish(timeout=PUBLISH_TIMEOUT)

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
    topic = construir_topic(f"{servei}/estat")

    dades["timestamp"] = datetime.now(timezone.utc).isoformat()

    publicar(topic, dades)

    return topic
