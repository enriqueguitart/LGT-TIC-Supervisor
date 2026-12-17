"""Proves d'integració del publisher MQTT."""

import json

from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.publishers import mqtt as publisher

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioMQTT,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


TOPIC = "lagaliatic/dev/supervisio/proves"


@pytest.fixture
def entorn(monkeypatch):
    config = ConfiguracioMQTT(
        host="broker.example",
        port=1884,
        usuari="supervisor",
        contrasenya="secret",
    )

    obtenir_config = Mock(return_value=config)

    resultat = Mock()
    resultat.rc = 0
    resultat.is_published.return_value = True

    client = Mock()
    client.connect.return_value = 0
    client.loop_start.return_value = 0
    client.publish.return_value = resultat

    constructor = Mock(return_value=client)

    monkeypatch.setattr(
        publisher,
        "obtenir_mqtt_publicacio",
        obtenir_config,
    )

    monkeypatch.setattr(
        publisher.mqtt,
        "Client",
        constructor,
    )

    monkeypatch.setenv(
        "MQTT_TOPIC_BASE",
        "lagaliatic/dev/supervisio",
    )

    monkeypatch.setenv(
        "MQTT_CLIENT_ID",
        "lgt-tic-supervisor-dev",
    )

    return {
        "config": config,
        "obtenir_config": obtenir_config,
        "constructor": constructor,
        "client": client,
        "resultat": resultat,
    }


def test_publicacio_correcta(entorn):
    publisher.publicar(
        TOPIC,
        {"estat": "verd"},
    )

    client = entorn["client"]

    entorn["obtenir_config"].assert_called_once()

    entorn["constructor"].assert_called_once_with(
        publisher.mqtt.CallbackAPIVersion.VERSION2,
        client_id="lgt-tic-supervisor-dev",
    )

    client.username_pw_set.assert_called_once_with(
        "supervisor",
        "secret",
    )

    client.connect.assert_called_once_with(
        "broker.example",
        1884,
        60,
    )

    client.publish.assert_called_once_with(
        TOPIC,
        json.dumps(
            {"estat": "verd"},
            ensure_ascii=False,
        ),
        qos=1,
        retain=True,
    )

    entorn["resultat"].wait_for_publish.assert_called_once_with(
        timeout=publisher.PUBLISH_TIMEOUT,
    )

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


def test_publicacio_sense_retain(entorn):
    publisher.publicar(
        TOPIC,
        {"estat": "verd"},
        retain=False,
    )

    assert entorn["client"].publish.call_args.kwargs["retain"] is False


def test_error_configuracio(entorn):
    entorn["obtenir_config"].side_effect = ErrorConfiguracio(
        "Configuració MQTT incorrecta"
    )

    with pytest.raises(ErrorConfiguracio):
        publisher.publicar(TOPIC, {})

    entorn["constructor"].assert_not_called()


def test_topic_no_autoritzat(entorn):
    with pytest.raises(RuntimeError):
        publisher.publicar(
            "homenetwork/supervisio/estat",
            {},
        )

    entorn["obtenir_config"].assert_not_called()
    entorn["constructor"].assert_not_called()


def test_error_connexio(entorn):
    client = entorn["client"]

    client.connect.return_value = 1

    with pytest.raises(
        RuntimeError,
        match="Error de connexió MQTT",
    ):
        publisher.publicar(TOPIC, {})

    client.loop_start.assert_not_called()
    client.publish.assert_not_called()


def test_error_loop(entorn):
    client = entorn["client"]

    client.loop_start.return_value = 1

    with pytest.raises(
        RuntimeError,
        match="Error iniciant el loop",
    ):
        publisher.publicar(TOPIC, {})

    client.publish.assert_not_called()
    client.disconnect.assert_called_once()
    client.loop_stop.assert_not_called()


def test_error_publicacio(entorn):
    entorn["resultat"].rc = 1

    with pytest.raises(
        RuntimeError,
        match="Error de publicació MQTT",
    ):
        publisher.publicar(TOPIC, {})

    entorn["client"].disconnect.assert_called_once()
    entorn["client"].loop_stop.assert_called_once()


def test_publicacio_no_confirmada(entorn):
    entorn["resultat"].is_published.return_value = False

    with pytest.raises(
        TimeoutError,
        match="Publicació MQTT no confirmada",
    ):
        publisher.publicar(TOPIC, {})

    entorn["client"].disconnect.assert_called_once()
    entorn["client"].loop_stop.assert_called_once()


def test_publicacio_servei(entorn):
    topic = publisher.publicar_mqtt(
        "docker",
        {"estat": "verd"},
    )

    assert topic == ("lagaliatic/dev/supervisio/docker/estat")

    arguments = entorn["client"].publish.call_args.args

    payload = json.loads(arguments[1])

    assert payload["estat"] == "verd"
    assert "timestamp" in payload
