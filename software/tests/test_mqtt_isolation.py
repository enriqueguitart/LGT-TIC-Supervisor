"""Proves d'aïllament MQTT durant la migració."""

import json

from importlib import import_module
from pathlib import Path
from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.publishers import mqtt as publisher


supervisor = import_module("lgt_tic_supervisor.main")
cataleg = import_module("lgt_tic_supervisor.core.services")
motor = import_module("lgt_tic_supervisor.core.supervisor")

TOPIC_BASE = "lagaliatic/dev/supervisio"
CLIENT_ID = "lgt-tic-supervisor-dev"

SERVEIS = (
    "proxmox",
    "docker",
    "zfs",
    "rre",
    "vpn",
    "pc-asterix",
)


class FiCicle(Exception):
    """Interrupció controlada després del primer cicle."""


@pytest.fixture(autouse=True)
def entorn_desenvolupament(monkeypatch):
    monkeypatch.setenv("MQTT_TOPIC_BASE", TOPIC_BASE)
    monkeypatch.setenv("MQTT_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("MQTT_DISCOVERY_ENABLED", "false")
    monkeypatch.setenv("MQTT_HOST", "broker.invalid")
    monkeypatch.setenv("MQTT_PORT", "1883")
    monkeypatch.setenv("MQTT_USER", "test")
    monkeypatch.setenv("MQTT_PASSWORD", "test")

    config_dir = Path(__file__).resolve().parents[1] / "conf"

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        str(config_dir),
    )

    # No carreguem credencials reals.
    monkeypatch.setattr(
        supervisor,
        "carregar_entorn",
        lambda: Path(".env.test"),
    )


@pytest.fixture
def client_mqtt(monkeypatch):
    constructor = Mock()
    client = constructor.return_value

    client.connect.return_value = 0
    client.loop_start.return_value = 0
    client.publish.return_value.rc = 0
    client.publish.return_value.is_published.return_value = True

    monkeypatch.setattr(
        publisher.mqtt,
        "Client",
        constructor,
    )

    return constructor, client


def test_cicle_complet(monkeypatch, client_mqtt):
    monkeypatch.setenv("SUPERVISOR_INTERVAL", "30")
    constructor, client = client_mqtt

    collectors = []
    avaluadors = []
    discoveries = []

    for servei in SERVEIS:
        nom = servei.replace("-", "_")

        nom_funcio = "pc" if servei == "pc-asterix" else nom

        dades = {"origen": servei}

        avaluacio = {
            "estat": "verd",
            "incidencies": [],
            "metriques": {},
        }

        if servei == "pc-asterix":
            dades["kopia"] = {}
            avaluacio["informacio"] = {}

        collector = Mock(return_value=dades)
        avaluador = Mock(return_value=avaluacio)

        monkeypatch.setattr(
            cataleg,
            f"recollir_{nom_funcio}",
            collector,
        )

        monkeypatch.setattr(
            cataleg,
            f"avaluar_{nom_funcio}",
            avaluador,
        )

        collectors.append(collector)
        avaluadors.append(avaluador)

    for nom in ("supervisor", *SERVEIS):
        discovery = Mock()

        monkeypatch.setattr(
            supervisor if nom == "supervisor" else cataleg,
            f"publicar_discovery_{nom.replace('-', '_')}",
            discovery,
        )

        discoveries.append(discovery)

    espera = Mock(side_effect=FiCicle)

    monkeypatch.setattr(
        supervisor.time,
        "sleep",
        espera,
    )

    with pytest.raises(FiCicle):
        supervisor.main()

    # Els sis serveis s'han executat.
    for collector in collectors:
        collector.assert_called_once()

    for avaluador in avaluadors:
        avaluador.assert_called_once()

    # Cap funció Discovery executada.
    for discovery in discoveries:
        discovery.assert_not_called()

    # Vuit publicacions MQTT.
    topics_esperats = [f"{TOPIC_BASE}/{servei}/estat" for servei in SERVEIS]

    topics_esperats.extend(
        [
            f"{TOPIC_BASE}/estat",
            f"{TOPIC_BASE}/uptime",
        ]
    )

    crides = client.publish.call_args_list

    topics_publicats = [crida.args[0] for crida in crides]

    assert topics_publicats == topics_esperats

    # Validació dels payloads i paràmetres MQTT.
    payloads = {}

    for crida in crides:
        topic = crida.args[0]
        payload = json.loads(crida.args[1])

        assert crida.kwargs["qos"] == 1
        assert crida.kwargs["retain"] is True

        payloads[topic] = payload

    for servei in SERVEIS:
        payload = payloads[f"{TOPIC_BASE}/{servei}/estat"]

        assert payload["estat"] == "verd"
        assert "timestamp" in payload

    assert payloads[f"{TOPIC_BASE}/estat"]["estat"] == "verd"
    assert payloads[f"{TOPIC_BASE}/uptime"]["uptime_s"] >= 0

    # Identificador MQTT exclusiu de desenvolupament.
    assert constructor.call_count == 8

    for crida in constructor.call_args_list:
        assert crida.kwargs["client_id"] == CLIENT_ID

    # Neteja de recursos.
    assert client.connect.call_count == 8
    assert client.disconnect.call_count == 8
    assert client.loop_stop.call_count == 8

    espera.assert_called_once_with(30)


@pytest.mark.parametrize(
    "topic",
    (
        "homenetwork/supervisio/estat",
        "homeassistant/sensor/prova/config",
        "lagaliatic/dev/supervisio-alt/estat",
    ),
)
def test_topic_no_autoritzat(topic, client_mqtt):
    constructor, _ = client_mqtt

    with pytest.raises(RuntimeError):
        publisher.publicar(topic, {"estat": "verd"})

    constructor.assert_not_called()


@pytest.mark.parametrize(
    "variable,valor",
    (
        ("MQTT_TOPIC_BASE", "homenetwork/supervisio"),
        ("MQTT_CLIENT_ID", "hn-supervisor"),
        ("MQTT_DISCOVERY_ENABLED", "true"),
    ),
)
def test_configuracio_no_autoritzada(
    monkeypatch,
    client_mqtt,
    variable,
    valor,
):
    constructor, _ = client_mqtt

    monkeypatch.setenv(variable, valor)

    collector = Mock()

    monkeypatch.setattr(
        cataleg,
        "recollir_proxmox",
        collector,
    )

    with pytest.raises(RuntimeError):
        supervisor.main()

    constructor.assert_not_called()
    collector.assert_not_called()


def test_error_connexio(client_mqtt):
    _, client = client_mqtt

    client.connect.side_effect = OSError("Connexió simulada fallida")

    with pytest.raises(OSError):
        publisher.publicar_mqtt(
            "proxmox",
            {"estat": "verd"},
        )

    client.publish.assert_not_called()
    client.loop_start.assert_not_called()


def test_error_publicacio(client_mqtt):
    _, client = client_mqtt

    client.publish.return_value.rc = 4

    with pytest.raises(RuntimeError):
        publisher.publicar_mqtt(
            "proxmox",
            {"estat": "verd"},
        )

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


def test_timeout_publicacio(client_mqtt):
    _, client = client_mqtt

    client.publish.return_value.is_published.return_value = False

    with pytest.raises(TimeoutError):
        publisher.publicar_mqtt(
            "proxmox",
            {"estat": "verd"},
        )

    client.publish.return_value.wait_for_publish.assert_called_once_with(
        timeout=publisher.PUBLISH_TIMEOUT,
    )

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()
