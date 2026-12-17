"""Proves dels topics MQTT d'adquisició."""

import pytest

from lgt_tic_supervisor.configuration.mqtt import (
    obtenir_topic_docker,
    obtenir_topic_rre,
)


@pytest.mark.parametrize(
    "variable, funcio, defecte",
    (
        (
            "MQTT_SOURCE_TOPIC_DOCKER",
            obtenir_topic_docker,
            "homenetwork/recollida/docker",
        ),
        (
            "MQTT_SOURCE_TOPIC_RRE",
            obtenir_topic_rre,
            "homenetwork/recollida/rre",
        ),
    ),
)
def test_topic_per_defecte(
    monkeypatch,
    variable,
    funcio,
    defecte,
):
    monkeypatch.delenv(variable, raising=False)

    assert funcio() == defecte


@pytest.mark.parametrize(
    "variable, funcio",
    (
        (
            "MQTT_SOURCE_TOPIC_DOCKER",
            obtenir_topic_docker,
        ),
        (
            "MQTT_SOURCE_TOPIC_RRE",
            obtenir_topic_rre,
        ),
    ),
)
def test_topic_personalitzat(
    monkeypatch,
    variable,
    funcio,
):
    monkeypatch.setenv(
        variable,
        "proves/recollida",
    )

    assert funcio() == "proves/recollida"


@pytest.mark.parametrize(
    "valor",
    ("", " ", "proves/#", "proves/+"),
)
def test_topic_invalid(monkeypatch, valor):
    monkeypatch.setenv(
        "MQTT_SOURCE_TOPIC_DOCKER",
        valor,
    )

    with pytest.raises(
        ValueError,
        match="MQTT_SOURCE_TOPIC_DOCKER",
    ):
        obtenir_topic_docker()
