"""Proves d'aïllament MQTT durant la migració."""

import json

from importlib import import_module
from pathlib import Path
from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.evaluation.models import (
    EvaluationResult,
    EvaluationStatus,
    Severity,
)
from lgt_tic_supervisor.evaluation.summary import build_service_evaluation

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
        avaluador = Mock(return_value=(
            build_service_evaluation(
                service=servei,
                results=(EvaluationResult(
                    metric="prova",
                    value=0,
                    status=EvaluationStatus.EVALUATED,
                    severity=Severity.NORMAL,
                ),),
                available=True,
            ),
            avaluacio,
        ))

        monkeypatch.setattr(
            cataleg,
            f"recollir_{nom_funcio}",
            collector,
        )

        monkeypatch.setattr(
            cataleg,
            f"avaluar_complet_{nom_funcio}",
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
        assert payload["severitat"] == 0
        assert payload["qualitat"] == "GOOD"
        assert payload["disponible"] is True
        assert payload["incidencies_comunes"] == []

    global_payload = payloads[f"{TOPIC_BASE}/estat"]
    assert global_payload["estat"] == "verd"
    assert global_payload["severitat"] == 0
    assert global_payload["qualitat"] == "GOOD"
    assert global_payload["disponible"] is True
    assert global_payload["incidencies"] == []
    assert "timestamp" in global_payload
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


# ============================================================
# INTEGRACIÓ MQTT DEL MODEL COMÚ PC ASTERIX
# ============================================================


from dataclasses import replace
from datetime import datetime, timedelta, timezone

from lgt_tic_supervisor.configuration.loader import carregar_config


def dades_pc_mqtt(cpu=42.5):
    """Dades representatives del collector PC Asterix."""

    moment = (
        datetime.now(timezone.utc)
        - timedelta(hours=2)
    ).isoformat()

    return {
        "hostname": "asterix",
        "temperatures": {
            "coretemp-isa-0000": {
                "Package id 0": {
                    "temp1_input": cpu,
                },
            },
            "nvme-pci-0100": {
                "Composite": {
                    "temp1_input": 38.2,
                },
            },
            "acpitz-acpi-0": {
                "temp1": {
                    "temp1_input": 31.0,
                },
            },
        },
        "kopia": {
            "versio": "0.23.1",
            "snapshots": [
                {
                    "id": "snapshot-01",
                    "source": {
                        "path": "/home/enric/Personal",
                    },
                    "startTime": moment,
                },
            ],
        },
        "eines": {
            "disponible": True,
            "error": None,
            "dades": {
                "schema_version": 1,
                "equip": "asterix",
                "resultat": "ok",
                "darrera_execucio": moment,
                "resum": {
                    "total": 1,
                    "correctes": 1,
                    "errors": 0,
                },
                "eines": {
                    "antigravity": {
                        "nom": "Antigravity IDE",
                        "versio": "2.8.0",
                        "resultat": "ok",
                        "darrera_copia_correcta": moment,
                        "canvis": True,
                        "errors": [],
                    },
                },
            },
        },
    }


@pytest.fixture
def servei_pc_mqtt():
    """Servei real amb adquisició simulada."""

    servei = next(
        servei
        for servei in cataleg.obtenir_serveis()
        if servei.id == "pc-asterix"
    )

    config_path = (
        Path(__file__).resolve().parents[1]
        / "conf"
        / "serveis"
        / servei.fitxer_config
    )

    config = carregar_config(config_path)

    servei = replace(
        servei,
        collector=Mock(
            return_value=dades_pc_mqtt()
        ),
        discovery=Mock(),
    )

    return servei, config


def rebutjar_constant_json(valor):
    raise ValueError(
        f"Constant JSON no estàndard: {valor}"
    )


@pytest.mark.parametrize(
    "cpu,estat",
    [
        (42.5, "verd"),
        (85, "groc"),
        (95, "groc"),
        (102, "vermell"),
        (110, "vermell"),
        (None, "vermell"),
        ("invalid", "vermell"),
        (True, "vermell"),
        (float("nan"), "vermell"),
        (float("inf"), "vermell"),
    ],
)
def test_pc_mqtt_publicacio_real(
    servei_pc_mqtt,
    client_mqtt,
    cpu,
    estat,
):
    servei, config = servei_pc_mqtt
    constructor, client = client_mqtt

    dades = dades_pc_mqtt(cpu=cpu)
    servei.collector.return_value = dades

    evaluation, estat_legacy = motor.executar_servei(servei, config)
    assert evaluation.service == servei.id
    assert estat_legacy == estat

    servei.collector.assert_called_once()
    servei.discovery.assert_not_called()

    client.publish.assert_called_once()

    crida = client.publish.call_args
    topic, contingut = crida.args

    assert topic == (
        f"{TOPIC_BASE}/pc-asterix/estat"
    )

    assert crida.kwargs == {
        "qos": 1,
        "retain": True,
    }

    payload = json.loads(
        contingut,
        parse_constant=rebutjar_constant_json,
    )

    assert set(payload) == {
        "estat",
        "incidencies",
        "metriques",
        "informacio",
        "kopia",
        "timestamp",
        "severitat",
        "qualitat",
        "disponible",
        "incidencies_comunes",
    }

    assert payload["estat"] == estat
    assert payload["severitat"] == (
        evaluation.severity.value if evaluation.severity is not None else None
    )
    assert payload["qualitat"] == evaluation.quality.name
    assert payload["disponible"] is evaluation.available
    assert payload["incidencies_comunes"] == [
        incident.to_dict() for incident in evaluation.incidents
    ]
    assert payload["kopia"] == dades["kopia"]

    timestamp = datetime.fromisoformat(
        payload["timestamp"]
    )

    assert timestamp.utcoffset() == timedelta(0)

    assert payload["metriques"][
        "incidencies"
    ]["valor"] == len(payload["incidencies"])

    assert payload["metriques"][
        "incidencies"
    ]["estat"] == estat

    constructor.assert_called_once()

    assert constructor.call_args.kwargs[
        "client_id"
    ] == CLIENT_ID

    client.connect.assert_called_once()
    client.loop_start.assert_called_once()

    resultat = client.publish.return_value

    resultat.wait_for_publish.assert_called_once_with(
        timeout=publisher.PUBLISH_TIMEOUT,
    )

    resultat.is_published.assert_called_once()

    client.disconnect.assert_called_once()
    client.loop_stop.assert_called_once()


@pytest.mark.parametrize(
    "component",
    [
        "temperatures",
        "kopia",
        "eines",
    ],
)
def test_pc_mqtt_component_absent(
    servei_pc_mqtt,
    client_mqtt,
    component,
):
    servei, config = servei_pc_mqtt
    _, client = client_mqtt

    dades = dades_pc_mqtt()
    dades.pop(component)

    servei.collector.return_value = dades

    evaluation, estat_legacy = motor.executar_servei(servei, config)
    assert evaluation.service == servei.id
    assert estat_legacy == "vermell"

    client.publish.assert_called_once()

    topic, contingut = (
        client.publish.call_args.args
    )

    assert topic == (
        f"{TOPIC_BASE}/pc-asterix/estat"
    )

    payload = json.loads(
        contingut,
        parse_constant=rebutjar_constant_json,
    )

    assert payload["estat"] == "vermell"
    assert payload["incidencies"]

    if component == "kopia":
        assert payload["kopia"] == {}
        assert payload["informacio"]["kopia"] == {}

    if component == "temperatures":
        assert payload["informacio"][
            "cpu_package_c"
        ] is None

    if component == "eines":
        assert payload["informacio"][
            "eines"
        ]["disponible"] is False


@pytest.mark.parametrize(
    "kopia",
    [
        None,
        False,
        42,
        "invalid",
        [],
        [1, 2],
    ],
)
def test_pc_mqtt_kopia_invalida(
    servei_pc_mqtt,
    client_mqtt,
    kopia,
):
    servei, config = servei_pc_mqtt
    _, client = client_mqtt

    dades = dades_pc_mqtt()
    dades["kopia"] = kopia

    servei.collector.return_value = dades

    evaluation, estat_legacy = motor.executar_servei(servei, config)
    assert evaluation.service == servei.id
    assert estat_legacy == "vermell"

    client.publish.assert_called_once()

    payload = json.loads(
        client.publish.call_args.args[1],
        parse_constant=rebutjar_constant_json,
    )

    assert payload["estat"] == "vermell"
    assert payload["kopia"] == {}
    assert payload["incidencies"]


@pytest.mark.parametrize(
    "cpu,estat",
    [
        (42.5, "verd"),
        (95, "groc"),
        (110, "vermell"),
    ],
)
@pytest.mark.parametrize(
    "error",
    [
        "connexio",
        "publicacio",
        "timeout",
    ],
)
def test_pc_mqtt_recuperacio(
    servei_pc_mqtt,
    client_mqtt,
    cpu,
    estat,
    error,
):
    servei, config = servei_pc_mqtt
    constructor, client = client_mqtt

    servei.collector.return_value = (
        dades_pc_mqtt(cpu=cpu)
    )

    resultat = client.publish.return_value

    if error == "connexio":
        client.connect.side_effect = [
            OSError("Connexió fallida"),
            0,
        ]

    elif error == "publicacio":
        resultat_error = Mock()
        resultat_error.rc = 4

        client.publish.side_effect = [
            resultat_error,
            resultat,
        ]

    else:
        resultat.is_published.side_effect = [
            False,
            True,
        ]

    # Primer cicle: error MQTT.
    evaluation, estat_legacy = motor.executar_servei(servei, config)
    assert evaluation.service == servei.id
    assert estat_legacy == estat

    # Segon cicle: recuperació MQTT.
    evaluation, estat_legacy = motor.executar_servei(servei, config)
    assert evaluation.service == servei.id
    assert estat_legacy == estat

    assert servei.collector.call_count == 2
    assert constructor.call_count == 2

    topic, contingut = (
        client.publish.call_args.args
    )

    assert topic == (
        f"{TOPIC_BASE}/pc-asterix/estat"
    )

    payload = json.loads(
        contingut,
        parse_constant=rebutjar_constant_json,
    )

    assert payload["estat"] == estat

    assert client.disconnect.call_count == (
        1 if error == "connexio" else 2
    )

    assert client.loop_stop.call_count == (
        1 if error == "connexio" else 2
    )

    servei.discovery.assert_not_called()
