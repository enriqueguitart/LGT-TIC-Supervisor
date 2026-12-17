"""Proves d'integració dels collectors MQTT."""

from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.collectors import docker, rre

from lgt_tic_supervisor.acquisition.mqtt import (
    ErrorMQTT,
)

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioMQTT,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


@pytest.fixture
def config():
    return ConfiguracioMQTT(
        host="broker.example",
        port=1883,
        usuari="collector",
        contrasenya="secret",
    )


@pytest.fixture(
    params=[
        (
            docker,
            "recollir_docker",
            "obtenir_topic_docker",
            "homenetwork/recollida/docker",
        ),
        (
            rre,
            "recollir_rre",
            "obtenir_topic_rre",
            "homenetwork/recollida/rre",
        ),
    ],
    ids=["docker", "rre"],
)
def collector(request, monkeypatch, config):
    modul, funcio, funcio_topic, topic = request.param

    obtenir_config = Mock(return_value=config)
    obtenir_topic = Mock(return_value=topic)
    rebre = Mock(return_value={"dades": "correctes"})

    monkeypatch.setattr(
        modul,
        "obtenir_mqtt_adquisicio",
        obtenir_config,
    )

    monkeypatch.setattr(
        modul,
        funcio_topic,
        obtenir_topic,
    )

    monkeypatch.setattr(
        modul,
        "rebre_mqtt",
        rebre,
    )

    return {
        "recollir": getattr(modul, funcio),
        "obtenir_config": obtenir_config,
        "obtenir_topic": obtenir_topic,
        "rebre": rebre,
        "config": config,
        "topic": topic,
    }


def test_adquisicio_correcta(collector):
    dades = collector["recollir"]()

    assert dades == {"dades": "correctes"}

    collector["obtenir_config"].assert_called_once()
    collector["obtenir_topic"].assert_called_once()

    collector["rebre"].assert_called_once_with(
        config=collector["config"],
        topic=collector["topic"],
    )


def test_topic_personalitzat(collector):
    collector["obtenir_topic"].return_value = "proves/recollida"

    collector["recollir"]()

    collector["rebre"].assert_called_once_with(
        config=collector["config"],
        topic="proves/recollida",
    )


def test_error_configuracio(collector):
    collector["obtenir_config"].side_effect = ErrorConfiguracio(
        "Configuració MQTT no disponible"
    )

    with pytest.raises(ErrorConfiguracio):
        collector["recollir"]()

    collector["rebre"].assert_not_called()


def test_error_adquisicio(collector):
    collector["rebre"].side_effect = ErrorMQTT("Broker no disponible")

    with pytest.raises(ErrorMQTT):
        collector["recollir"]()


def test_dades_sense_modificacions(collector):
    dades = {
        "timestamp": "2026-12-16T12:00:00",
        "metriques": {
            "cpu": 25,
            "memoria": 40,
        },
    }

    collector["rebre"].return_value = dades

    assert collector["recollir"]() is dades
