"""Proves del mecanisme compartit d'adquisició MQTT."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.acquisition import mqtt as adquisicio

from lgt_tic_supervisor.acquisition.mqtt import (
    ErrorMQTT,
    rebre_mqtt,
)

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioMQTT,
)


TOPIC = "proves/adquisicio"


@pytest.fixture
def config():
    return ConfiguracioMQTT(
        host="broker.example",
        port=1883,
        usuari="supervisor",
        contrasenya="secret",
    )


@pytest.fixture
def client(monkeypatch):
    client = Mock()

    client.connect.return_value = 0
    client.loop_start.return_value = 0
    client.subscribe.return_value = (0, 1)

    monkeypatch.setattr(
        adquisicio.mqtt,
        "Client",
        Mock(return_value=client),
    )

    return client


def simular_missatge(
    client,
    payload,
    topic=TOPIC,
):
    def iniciar():
        client.on_connect(
            client,
            None,
            None,
            SimpleNamespace(is_failure=False),
            None,
        )

        client.on_subscribe(
            client,
            None,
            1,
            [SimpleNamespace(is_failure=False)],
            None,
        )

        client.on_message(
            client,
            None,
            SimpleNamespace(
                topic=topic,
                payload=payload,
            ),
        )

        return 0

    client.loop_start.side_effect = iniciar


def test_adquisicio_correcta(config, client):
    simular_missatge(
        client,
        b'{"cpu": 25, "memoria": 40}',
    )

    assert rebre_mqtt(config, TOPIC) == {
        "cpu": 25,
        "memoria": 40,
    }

    client.username_pw_set.assert_called_once_with(
        "supervisor",
        "secret",
    )

    client.connect.assert_called_once_with(
        "broker.example",
        1883,
        60,
    )

    client.subscribe.assert_called_once_with(
        TOPIC,
        qos=1,
    )

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


def test_diccionari_buit(config, client):
    simular_missatge(client, b"{}")

    assert rebre_mqtt(config, TOPIC) == {}


@pytest.mark.parametrize(
    "payload",
    (
        b"json incorrecte",
        b'{"cpu":',
        b"\xff\xfe",
    ),
)
def test_json_invalid(config, client, payload):
    simular_missatge(client, payload)

    with pytest.raises(
        ErrorMQTT,
        match="JSON no vàlid",
    ):
        rebre_mqtt(config, TOPIC)

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


@pytest.mark.parametrize(
    "payload",
    (
        b"[]",
        b"null",
        b"123",
        b'"text"',
    ),
)
def test_json_no_diccionari(config, client, payload):
    simular_missatge(client, payload)

    with pytest.raises(
        ErrorMQTT,
        match="ha de ser un diccionari",
    ):
        rebre_mqtt(config, TOPIC)


def test_timeout(config, client):
    with pytest.raises(
        ErrorMQTT,
        match="No s'ha rebut el missatge",
    ):
        rebre_mqtt(
            config,
            TOPIC,
            timeout=0.01,
        )

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


def test_topic_diferent(config, client):
    simular_missatge(
        client,
        b'{"cpu": 25}',
        topic="altres/dades",
    )

    with pytest.raises(
        ErrorMQTT,
        match="No s'ha rebut el missatge",
    ):
        rebre_mqtt(
            config,
            TOPIC,
            timeout=0.01,
        )


def test_error_connexio(config, client):
    client.connect.side_effect = OSError("Broker no disponible")

    with pytest.raises(
        ErrorMQTT,
        match="Error d'adquisició MQTT",
    ):
        rebre_mqtt(config, TOPIC)

    client.loop_start.assert_not_called()
    client.loop_stop.assert_not_called()


def test_codi_connexio_incorrecte(config, client):
    client.connect.return_value = 1

    with pytest.raises(
        ErrorMQTT,
        match="No es pot iniciar la connexió",
    ):
        rebre_mqtt(config, TOPIC)


def test_connexio_rebutjada(config, client):
    def iniciar():
        client.on_connect(
            client,
            None,
            None,
            SimpleNamespace(is_failure=True),
            None,
        )
        return 0

    client.loop_start.side_effect = iniciar

    with pytest.raises(
        ErrorMQTT,
        match="Connexió MQTT rebutjada",
    ):
        rebre_mqtt(config, TOPIC)

    client.subscribe.assert_not_called()
    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


def test_error_loop(config, client):
    client.loop_start.return_value = 1

    with pytest.raises(
        ErrorMQTT,
        match="No es pot iniciar el bucle",
    ):
        rebre_mqtt(config, TOPIC)

    client.disconnect.assert_called_once()
    client.loop_stop.assert_not_called()


def test_error_subscripcio(config, client):
    client.subscribe.return_value = (1, 1)

    def iniciar():
        client.on_connect(
            client,
            None,
            None,
            SimpleNamespace(is_failure=False),
            None,
        )
        return 0

    client.loop_start.side_effect = iniciar

    with pytest.raises(
        ErrorMQTT,
        match="Error de subscripció",
    ):
        rebre_mqtt(config, TOPIC)


def test_subscripcio_rebutjada(config, client):
    def iniciar():
        client.on_subscribe(
            client,
            None,
            1,
            [SimpleNamespace(is_failure=True)],
            None,
        )
        return 0

    client.loop_start.side_effect = iniciar

    with pytest.raises(
        ErrorMQTT,
        match="Subscripció MQTT rebutjada",
    ):
        rebre_mqtt(config, TOPIC)


def test_desconnexio_inesperada(config, client):
    def iniciar():
        client.on_disconnect(
            client,
            None,
            None,
            SimpleNamespace(is_failure=True),
            None,
        )
        return 0

    client.loop_start.side_effect = iniciar

    with pytest.raises(
        ErrorMQTT,
        match="Connexió MQTT interrompuda",
    ):
        rebre_mqtt(config, TOPIC)


@pytest.mark.parametrize(
    "topic",
    ("", " ", "proves/#", "proves/+", "proves/\x00"),
)
def test_topic_invalid(config, client, topic):
    with pytest.raises(
        ErrorMQTT,
        match="Topic MQTT no vàlid",
    ):
        rebre_mqtt(config, topic)

    client.connect.assert_not_called()


@pytest.mark.parametrize("timeout", (0, -1))
def test_timeout_invalid(config, client, timeout):
    with pytest.raises(
        ErrorMQTT,
        match="Timeout MQTT no vàlid",
    ):
        rebre_mqtt(
            config,
            TOPIC,
            timeout=timeout,
        )

    client.connect.assert_not_called()


def test_error_no_exposa_credencials(config, client):
    client.connect.side_effect = OSError(config.contrasenya)

    with pytest.raises(ErrorMQTT) as error:
        rebre_mqtt(config, TOPIC)

    assert config.contrasenya not in str(error.value)
