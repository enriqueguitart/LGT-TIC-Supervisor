"""Adquisició compartida de dades mitjançant MQTT."""

import json

from threading import Event
from typing import Any

import paho.mqtt.client as mqtt

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioMQTT,
)


MESSAGE_TIMEOUT = 5.0
KEEPALIVE = 60


class ErrorMQTT(RuntimeError):
    """Error d'adquisició de dades MQTT."""


def rebre_mqtt(
    config: ConfiguracioMQTT,
    topic: str,
    *,
    timeout: float = MESSAGE_TIMEOUT,
) -> dict[str, Any]:
    """Rep un missatge JSON del topic especificat."""

    if not topic.strip() or any(c in topic for c in ("#", "+", "\x00")):
        raise ErrorMQTT("Topic MQTT no vàlid")

    if timeout <= 0:
        raise ErrorMQTT("Timeout MQTT no vàlid")

    finalitzat = Event()

    dades: dict[str, Any] | None = None
    error: ErrorMQTT | None = None

    loop_iniciat = False
    connexio_iniciada = False

    def on_connect(
        client,
        userdata,
        flags,
        reason_code,
        properties,
    ):
        nonlocal error

        if reason_code.is_failure:
            error = ErrorMQTT(f"Connexió MQTT rebutjada: {reason_code}")
            finalitzat.set()
            return

        try:
            resultat, _ = client.subscribe(
                topic,
                qos=1,
            )

            if resultat != mqtt.MQTT_ERR_SUCCESS:
                raise ErrorMQTT("No es pot iniciar la subscripció MQTT")

        except Exception:
            error = ErrorMQTT("Error de subscripció MQTT")
            finalitzat.set()

    def on_subscribe(
        client,
        userdata,
        mid,
        reason_codes,
        properties,
    ):
        nonlocal error

        if any(codi.is_failure for codi in reason_codes):
            error = ErrorMQTT("Subscripció MQTT rebutjada")
            finalitzat.set()

    def on_message(client, userdata, missatge):
        nonlocal dades, error

        if finalitzat.is_set():
            return

        if missatge.topic != topic:
            return

        try:
            contingut = json.loads(missatge.payload.decode("utf-8"))

            if not isinstance(contingut, dict):
                raise ErrorMQTT("El missatge MQTT ha de ser un diccionari")

            dades = contingut

        except (UnicodeDecodeError, json.JSONDecodeError):
            error = ErrorMQTT("Missatge MQTT amb JSON no vàlid")

        except ErrorMQTT as exc:
            error = exc

        finally:
            finalitzat.set()

    def on_disconnect(
        client,
        userdata,
        disconnect_flags,
        reason_code,
        properties,
    ):
        nonlocal error

        if not finalitzat.is_set():
            error = ErrorMQTT("Connexió MQTT interrompuda")
            finalitzat.set()

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    )

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    try:
        client.username_pw_set(
            config.usuari,
            config.contrasenya,
        )

        resultat = client.connect(
            config.host,
            config.port,
            KEEPALIVE,
        )

        if resultat != mqtt.MQTT_ERR_SUCCESS:
            raise ErrorMQTT("No es pot iniciar la connexió MQTT")

        connexio_iniciada = True

        resultat = client.loop_start()

        if resultat != mqtt.MQTT_ERR_SUCCESS:
            raise ErrorMQTT("No es pot iniciar el bucle MQTT")

        loop_iniciat = True

        if not finalitzat.wait(timeout):
            raise ErrorMQTT(f"No s'ha rebut el missatge MQTT: {topic}")

        if error is not None:
            raise error

        if dades is None:
            raise ErrorMQTT("No hi ha dades MQTT disponibles")

        return dades

    except ErrorMQTT:
        raise

    except Exception:
        raise ErrorMQTT(f"Error d'adquisició MQTT: {config.host}") from None

    finally:
        finalitzat.set()

        try:
            if connexio_iniciada:
                client.disconnect()

        finally:
            if loop_iniciat:
                client.loop_stop()
