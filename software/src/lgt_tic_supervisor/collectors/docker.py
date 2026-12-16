import json
import os
import time

import paho.mqtt.client as mqtt


TOPIC = "homenetwork/recollida/docker"


def connectar_mqtt():
    """Connecta amb el broker MQTT."""

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2
    )

    client.username_pw_set(
        os.getenv("MQTT_SOURCE_USER"),
        os.getenv("MQTT_SOURCE_PASSWORD"),
    )

    client.connect(
        os.getenv("MQTT_SOURCE_HOST"),
        int(os.getenv("MQTT_SOURCE_PORT", "1883")),
        keepalive=60,
    )

    return client


def recollir_docker():
    """Recull les dades publicades per HN-Docker via MQTT."""

    client = connectar_mqtt()

    resultat = {}
    rebut = False

    def on_message(client, userdata, msg):
        nonlocal resultat, rebut

        if msg.topic != TOPIC:
            return

        resultat = json.loads(
            msg.payload.decode("utf-8")
        )

        rebut = True
        client.disconnect()

    client.on_message = on_message
    client.subscribe(TOPIC, qos=1)

    client.loop_start()

    for _ in range(50):
        if rebut:
            break

        time.sleep(0.1)

    client.loop_stop()

    if not rebut:
        raise RuntimeError(
            f"No s'ha rebut cap missatge MQTT al topic {TOPIC}"
        )

    return resultat

