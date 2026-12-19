"""Contracte MQTT Discovery del model comú i aïllament de HA-dev."""

import json
from importlib import import_module
from unittest.mock import Mock

import pytest
from jinja2 import Environment, StrictUndefined

from lgt_tic_supervisor.configuration.connections import ConfiguracioMQTT
from lgt_tic_supervisor.configuration.mqtt import (
    discovery_habilitat,
    validar_topic_publicacio,
)
from lgt_tic_supervisor.publishers import mqtt as publisher

BASE = "lagaliatic/dev/supervisio"
TOPIC = "homeassistant/sensor/lagaliatic_supervisor_severitat/config"


@pytest.fixture
def discovery_dev(monkeypatch):
    monkeypatch.setenv("MQTT_HOST", "192.168.10.20")
    monkeypatch.setenv("MQTT_PORT", "1883")
    monkeypatch.setenv("MQTT_TOPIC_BASE", BASE)
    monkeypatch.setenv("MQTT_CLIENT_ID", "lgt-tic-supervisor-dev")
    monkeypatch.setenv("MQTT_DISCOVERY_ENABLED", "true")


@pytest.mark.parametrize("nom", (
    "docker", "pc_asterix", "proxmox", "rre", "supervisor", "vpn", "zfs",
))
def test_discovery_model_comu(monkeypatch, discovery_dev, nom):
    modul = import_module(f"lgt_tic_supervisor.publishers.{nom}_discovery")
    publicar = Mock()
    monkeypatch.setattr(modul, "publicar", publicar)
    getattr(modul, f"publicar_discovery_{nom}")()

    prefix = f"lagaliatic_{nom}_"
    dispositiu = f"lagaliatic_{nom}"
    global_ = nom == "supervisor"
    topic_estat = f"{BASE}/estat" if global_ else f"{BASE}/{nom.replace('_', '-')}/estat"
    sensors = {}
    for crida in publicar.call_args_list:
        topic, payload = crida.args
        uid = payload["unique_id"]
        assert uid.startswith(prefix)
        assert uid not in sensors
        assert topic == f"homeassistant/sensor/{uid}/config"
        validar_topic_publicacio(topic)
        assert payload["device"]["identifiers"] == [dispositiu]
        assert payload["device"]["manufacturer"] == "LagaliaTIC"
        assert payload["device"]["name"].startswith("LagaliaTIC - ")
        esperat = f"{BASE}/uptime" if global_ and uid == prefix + "uptime" else topic_estat
        assert payload["state_topic"] == esperat
        if "json_attributes_topic" in payload:
            assert payload["json_attributes_topic"] == topic_estat
        sensors[uid] = payload

    entorn = Environment(undefined=StrictUndefined)
    incidencies = [{"missatge": "Incidència de prova"}]
    camp = "incidencies" if global_ else "incidencies_comunes"
    dades = {"severitat": 3, "qualitat": "GOOD", "disponible": True,
             camp: incidencies, "timestamp": "2026-12-19T15:00:00+00:00"}

    def render(sensor, plantilla="value_template"):
        return entorn.from_string(sensors[prefix + sensor][plantilla]).render(value_json=dades)

    assert render("severitat") == "3"
    assert render("qualitat") == "GOOD"
    assert render("disponibilitat") == "true"
    assert render("incidencies_comunes") == "1"
    assert json.loads(render("incidencies_comunes", "json_attributes_template")) == {
        "incidencies": incidencies,
    }
    dades.update(severitat=None, disponible=False)
    dades[camp] = []
    assert render("severitat") == "unknown"
    assert render("disponibilitat") == "false"
    assert render("incidencies_comunes") == "0"


def test_discovery_ha_dev(discovery_dev):
    assert discovery_habilitat() is True
    validar_topic_publicacio(TOPIC)


@pytest.mark.parametrize("variable, valor", (
    ("MQTT_DISCOVERY_ENABLED", "false"),
    ("MQTT_HOST", "core-mosquitto"),
    ("MQTT_PORT", "1884"),
    ("MQTT_CLIENT_ID", "hn-supervisor"),
    ("MQTT_TOPIC_BASE", "homenetwork/supervisio"),
))
def test_discovery_rebutja_configuracio(monkeypatch, discovery_dev, variable, valor):
    monkeypatch.setenv(variable, valor)
    with pytest.raises(RuntimeError):
        validar_topic_publicacio(TOPIC)


@pytest.mark.parametrize("topic", (
    "homeassistant/sensor/homenetwork_supervisor_estat/config",
    "homeassistant/sensor/lagaliatic_+/config",
    "homeassistant/sensor/lagaliatic_supervisor_estat/state",
    "homenetwork/supervisio/estat",
))
def test_discovery_rebutja_topics(discovery_dev, topic):
    with pytest.raises(RuntimeError):
        validar_topic_publicacio(topic)


def test_discovery_valida_broker_real(monkeypatch, discovery_dev):
    monkeypatch.setattr(publisher, "obtenir_mqtt_publicacio", lambda: ConfiguracioMQTT(
        host="core-mosquitto", port=1883, usuari="test", contrasenya="test",
    ))
    crear_client = Mock()
    monkeypatch.setattr(publisher, "crear_client", crear_client)
    with pytest.raises(RuntimeError):
        publisher.publicar(TOPIC, {})
    crear_client.assert_not_called()
