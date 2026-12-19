"""Proves de compatibilitat MQTT Discovery de PC Asterix."""

import json

from copy import deepcopy
from unittest.mock import Mock

import pytest

from jinja2 import Environment, StrictUndefined

from lgt_tic_supervisor.publishers import (
    pc_asterix_discovery as discovery,
)


STATE_TOPIC_ESPERAT = (
    "lagaliatic/dev/supervisio/pc-asterix/estat"
)

PREFIX_DISCOVERY = (
    "homeassistant/sensor/"
    "lagaliatic_pc_asterix_"
)

SENSORS_ESPERATS = (
    "eines_estat",
    "eines_darrera_execucio",
    "eines_antiguitat",
    "eines_total",
    "eines_errors",
    "estat",
    "cpu_temperatura",
    "nvme_temperatura",
    "acpi_temperatura",
    "kopia_versio",
    "kopia_fonts",
    "incidencies",
    "detall_incidencies",
)

SENSORS_AMB_ATRIBUTS = (
    "eines_estat",
    "eines_errors",
    "cpu_temperatura",
    "nvme_temperatura",
    "acpi_temperatura",
    "incidencies",
    "detall_incidencies",
)

DEVICE_ESPERAT = {
    "identifiers": ["lagaliatic_pc_asterix"],
    "name": "LagaliaTIC - PC Asterix",
    "manufacturer": "LagaliaTIC",
    "model": "PC Fedora",
}


@pytest.fixture
def entorn_jinja():
    return Environment(
        undefined=StrictUndefined,
        autoescape=False,
    )


@pytest.fixture
def publicacions_discovery(monkeypatch):
    publicar = Mock()

    monkeypatch.setattr(
        discovery,
        "publicar",
        publicar,
    )

    discovery.publicar_discovery_pc_asterix()

    return publicar


@pytest.fixture
def payloads_discovery(publicacions_discovery):
    return {
        crida.args[0]: crida.args[1]
        for crida in
        publicacions_discovery.call_args_list
    }


def topic_sensor(sensor):
    return f"{PREFIX_DISCOVERY}{sensor}/config"


# ============================================================
# INVENTARI I IDENTITAT DELS SENSORS
# ============================================================


def test_nombre_sensors():
    assert len(discovery.SENSORS) == 13


def test_identificadors_sensors():
    assert set(discovery.SENSORS) == set(
        SENSORS_ESPERATS
    )


def test_state_topic_desenvolupament():
    assert discovery.STATE_TOPIC == (
        STATE_TOPIC_ESPERAT
    )


def test_identitat_dispositiu():
    assert discovery.DEVICE == DEVICE_ESPERAT


def test_sensors_amb_atributs():
    sensors = {
        identificador
        for identificador, sensor
        in discovery.SENSORS.items()
        if "json_attributes_template" in sensor
    }

    assert sensors == set(SENSORS_AMB_ATRIBUTS)


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_camps_obligatoris_sensor(identificador):
    sensor = discovery.SENSORS[identificador]

    for camp in ("name", "value_template", "icon"):
        assert isinstance(sensor[camp], str)
        assert sensor[camp].strip()


# ============================================================
# GENERACIÓ DELS PAYLOADS DISCOVERY
# ============================================================


def test_nombre_publicacions(
    publicacions_discovery,
):
    assert publicacions_discovery.call_count == 17


def test_topics_discovery(payloads_discovery):
    assert set(payloads_discovery) == {
        topic_sensor(sensor)
        for sensor in SENSORS_ESPERATS + (
            "severitat", "qualitat", "disponibilitat", "incidencies_comunes"
        )
    }


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_unique_id(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    assert payload["unique_id"] == (
        f"lagaliatic_pc_asterix_{identificador}"
    )


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_topic_estat_sensor(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    assert payload["state_topic"] == (
        STATE_TOPIC_ESPERAT
    )


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_dispositiu_sensor(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    assert payload["device"] == DEVICE_ESPERAT


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_preservacio_definicio_sensor(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    for clau, valor in (
        discovery.SENSORS[identificador].items()
    ):
        assert payload[clau] == valor


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_topic_atributs(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    if identificador in SENSORS_AMB_ATRIBUTS:
        assert payload["json_attributes_topic"] == (
            STATE_TOPIC_ESPERAT
        )
    else:
        assert "json_attributes_topic" not in payload


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_serialitzacio_discovery(
    payloads_discovery,
    identificador,
):
    payload = payloads_discovery[
        topic_sensor(identificador)
    ]

    assert json.loads(
        json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        )
    ) == payload


def test_unique_ids_no_duplicats(
    payloads_discovery,
):
    identificadors = [
        payload["unique_id"]
        for payload in payloads_discovery.values()
    ]

    assert len(identificadors) == len(
        set(identificadors)
    )


def test_discovery_no_modifica_definicions(
    monkeypatch,
):
    sensors_originals = deepcopy(
        discovery.SENSORS
    )

    dispositiu_original = deepcopy(
        discovery.DEVICE
    )

    monkeypatch.setattr(
        discovery,
        "publicar",
        Mock(),
    )

    discovery.publicar_discovery_pc_asterix()
    discovery.publicar_discovery_pc_asterix()

    assert discovery.SENSORS == sensors_originals
    assert discovery.DEVICE == dispositiu_original


# ============================================================
# PROPIETATS SEMÀNTIQUES
# ============================================================


@pytest.mark.parametrize(
    "identificador",
    (
        "cpu_temperatura",
        "nvme_temperatura",
        "acpi_temperatura",
    ),
)
def test_propietats_temperatura(identificador):
    sensor = discovery.SENSORS[identificador]

    assert sensor["unit_of_measurement"] == "°C"
    assert sensor["device_class"] == "temperature"
    assert sensor["state_class"] == "measurement"


def test_propietats_antiguitat_eines():
    sensor = discovery.SENSORS[
        "eines_antiguitat"
    ]

    assert sensor["unit_of_measurement"] == "h"
    assert sensor["device_class"] == "duration"
    assert sensor["state_class"] == "measurement"


def test_propietats_timestamp_eines():
    sensor = discovery.SENSORS[
        "eines_darrera_execucio"
    ]

    assert sensor["device_class"] == "timestamp"


def test_propietats_fonts_kopia():
    sensor = discovery.SENSORS["kopia_fonts"]

    assert sensor["state_class"] == "measurement"


# ============================================================
# VALIDACIÓ SINTÀCTICA JINJA2
# ============================================================


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_sintaxi_plantilla_valor(
    entorn_jinja,
    identificador,
):
    plantilla = discovery.SENSORS[
        identificador
    ]["value_template"]

    assert entorn_jinja.from_string(
        plantilla
    ) is not None


@pytest.mark.parametrize(
    "identificador",
    SENSORS_AMB_ATRIBUTS,
)
def test_sintaxi_plantilla_atributs(
    entorn_jinja,
    identificador,
):
    plantilla = discovery.SENSORS[
        identificador
    ]["json_attributes_template"]

    assert entorn_jinja.from_string(
        plantilla
    ) is not None


def test_jinja_rebutja_camps_absents(
    entorn_jinja,
):
    from jinja2 import UndefinedError

    plantilla = entorn_jinja.from_string(
        "{{ value_json.camp_inexistent }}"
    )

    with pytest.raises(UndefinedError):
        plantilla.render(value_json={})


# ============================================================
# PROTECCIONS DE DESENVOLUPAMENT
# ============================================================


def test_discovery_desactivat(monkeypatch):
    from lgt_tic_supervisor.configuration.mqtt import (
        discovery_habilitat,
    )

    monkeypatch.setenv(
        "MQTT_DISCOVERY_ENABLED",
        "false",
    )

    assert discovery_habilitat() is False


def test_discovery_activacio_bloquejada(
    monkeypatch,
):
    from lgt_tic_supervisor.configuration.mqtt import (
        discovery_habilitat,
    )

    monkeypatch.setenv(
        "MQTT_DISCOVERY_ENABLED",
        "true",
    )
    monkeypatch.setenv("MQTT_HOST", "core-mosquitto")

    with pytest.raises(RuntimeError):
        discovery_habilitat()


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_publicacio_discovery_bloquejada(
    monkeypatch,
    identificador,
):
    from lgt_tic_supervisor.configuration.mqtt import (
        validar_topic_publicacio,
    )

    monkeypatch.setenv(
        "MQTT_TOPIC_BASE",
        "lagaliatic/dev/supervisio",
    )

    monkeypatch.setenv("MQTT_DISCOVERY_ENABLED", "false")

    with pytest.raises(RuntimeError):
        validar_topic_publicacio(
            topic_sensor(identificador)
        )


def test_publicacio_estat_legacy_bloquejada(
    monkeypatch,
):
    from lgt_tic_supervisor.configuration.mqtt import (
        validar_topic_publicacio,
    )

    monkeypatch.setenv(
        "MQTT_TOPIC_BASE",
        "lagaliatic/dev/supervisio",
    )

    with pytest.raises(RuntimeError):
        validar_topic_publicacio(
            "homenetwork/supervisio/pc-asterix/estat"
        )


# ============================================================
# INTEGRACIÓ AMB L'AVALUADOR REAL
# ============================================================


from datetime import datetime, timedelta, timezone
from pathlib import Path

from lgt_tic_supervisor.configuration.loader import (
    carregar_config,
)

from lgt_tic_supervisor.core.services import (
    construir_payload_pc_asterix,
)

from lgt_tic_supervisor.evaluators.pc_asterix import (
    avaluar_pc,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)

PERSONAL = "/home/enric/Personal"
PROJECTES = "/home/enric/Projectes"


def timestamp(hores):
    return (
        NOW - timedelta(hours=hores)
    ).isoformat()


@pytest.fixture
def config_pc():
    path = (
        Path(__file__).resolve().parents[1]
        / "conf"
        / "serveis"
        / "pc-asterix.yaml"
    )

    return carregar_config(path)


@pytest.fixture
def dades_pc():
    return {
        "hostname": "asterix",
        "temperatures": {
            "coretemp-isa-0000": {
                "Package id 0": {
                    "temp1_input": 42.5,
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
                        "path": PERSONAL,
                    },
                    "startTime": timestamp(4),
                },
                {
                    "id": "snapshot-02",
                    "source": {
                        "path": PROJECTES,
                    },
                    "startTime": timestamp(5),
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
                "darrera_execucio": timestamp(4),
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
                        "darrera_copia_correcta":
                            timestamp(5),
                        "canvis": True,
                        "errors": [],
                    },
                },
            },
        },
    }


def generar_payload_pc(dades, config):
    avaluacio = avaluar_pc(
        dades,
        config,
        now=NOW,
    )

    payload = construir_payload_pc_asterix(
        dades,
        avaluacio,
    )

    payload["timestamp"] = NOW.isoformat()

    return json.loads(
        json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        )
    )


@pytest.fixture
def payload_pc_normal(dades_pc, config_pc):
    return generar_payload_pc(
        dades_pc,
        config_pc,
    )


def renderitzar_valor(
    entorn,
    identificador,
    payload,
):
    plantilla = discovery.SENSORS[
        identificador
    ]["value_template"]

    return entorn.from_string(
        plantilla
    ).render(value_json=payload)


def renderitzar_atributs(
    entorn,
    identificador,
    payload,
):
    plantilla = discovery.SENSORS[
        identificador
    ]["json_attributes_template"]

    resultat = entorn.from_string(
        plantilla
    ).render(value_json=payload)

    return json.loads(resultat)


# ============================================================
# VALORS DELS SENSORS EN ESTAT NORMAL
# ============================================================


@pytest.mark.parametrize(
    "identificador,esperat",
    [
        ("eines_estat", "verd"),
        (
            "eines_darrera_execucio",
            timestamp(4),
        ),
        ("eines_antiguitat", "4.0"),
        ("eines_total", "1"),
        ("eines_errors", "0"),
        ("estat", "verd"),
        ("cpu_temperatura", "42.5"),
        ("nvme_temperatura", "38.2"),
        ("acpi_temperatura", "31.0"),
        ("kopia_versio", "0.23.1"),
        ("kopia_fonts", "2"),
        ("incidencies", "0"),
        (
            "detall_incidencies",
            "Cap incidència",
        ),
    ],
)
def test_valor_sensor_normal(
    entorn_jinja,
    payload_pc_normal,
    identificador,
    esperat,
):
    assert renderitzar_valor(
        entorn_jinja,
        identificador,
        payload_pc_normal,
    ) == esperat


@pytest.mark.parametrize(
    "identificador",
    SENSORS_AMB_ATRIBUTS,
)
def test_atributs_sensor_normal(
    entorn_jinja,
    payload_pc_normal,
    identificador,
):
    atributs = renderitzar_atributs(
        entorn_jinja,
        identificador,
        payload_pc_normal,
    )

    assert isinstance(atributs, dict)
    assert atributs["estat"] == "verd"

    if identificador == "eines_estat":
        assert atributs == (
            payload_pc_normal["informacio"]["eines"]
        )
    else:
        assert atributs == {"estat": "verd"}


def test_timestamp_sensor_eines(
    entorn_jinja,
    payload_pc_normal,
):
    valor = renderitzar_valor(
        entorn_jinja,
        "eines_darrera_execucio",
        payload_pc_normal,
    )

    moment = datetime.fromisoformat(valor)

    assert moment.utcoffset() == timedelta(0)

    assert NOW - moment == timedelta(hours=4)


def test_atributs_complets_eines(
    entorn_jinja,
    payload_pc_normal,
):
    atributs = renderitzar_atributs(
        entorn_jinja,
        "eines_estat",
        payload_pc_normal,
    )

    assert atributs["disponible"] is True
    assert atributs["resultat"] == "ok"
    assert atributs["total"] == 1
    assert atributs["correctes"] == 1
    assert atributs["errors"] == 0

    eina = atributs["eines"]["antigravity"]

    assert eina["nom"] == "Antigravity IDE"
    assert eina["versio"] == "2.8.0"
    assert eina["estat"] == "verd"
    assert eina["resultat"] == "ok"
    assert eina["antiguitat_hores"] == 5.0


# ============================================================
# PROJECCIÓ DE SEVERITATS AL DISCOVERY
# ============================================================


CASOS_TEMPERATURES = (
    (
        "coretemp-isa-0000",
        "Package id 0",
        "cpu_temperatura",
        (42.5, 85, 95, 102, 110),
    ),
    (
        "nvme-pci-0100",
        "Composite",
        "nvme_temperatura",
        (38.2, 62, 67, 75, 85),
    ),
    (
        "acpitz-acpi-0",
        "temp1",
        "acpi_temperatura",
        (31.0, 52, 57, 65, 75),
    ),
)

COLORS_ESPERATS = (
    "verd",
    "groc",
    "groc",
    "vermell",
    "vermell",
)


@pytest.mark.parametrize(
    "chip,camp,sensor,valors",
    CASOS_TEMPERATURES,
)
@pytest.mark.parametrize(
    "nivell",
    range(5),
)
def test_discovery_severitat_temperatura(
    entorn_jinja,
    dades_pc,
    config_pc,
    chip,
    camp,
    sensor,
    valors,
    nivell,
):
    temperatura = valors[nivell]
    estat = COLORS_ESPERATS[nivell]

    dades_pc["temperatures"][
        chip
    ][camp]["temp1_input"] = temperatura

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        sensor,
        payload,
    ) == str(temperatura)

    assert renderitzar_atributs(
        entorn_jinja,
        sensor,
        payload,
    ) == {"estat": estat}

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == estat

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == ("0" if nivell == 0 else "1")

    assert renderitzar_atributs(
        entorn_jinja,
        "incidencies",
        payload,
    ) == {"estat": estat}

    assert renderitzar_atributs(
        entorn_jinja,
        "detall_incidencies",
        payload,
    ) == {"estat": estat}


# ============================================================
# COMPATIBILITAT DELS SENSORS KOPIA
# ============================================================


@pytest.mark.parametrize(
    "hores,estat",
    [
        (4, "verd"),
        (6, "groc"),
        (7, "groc"),
        (8, "vermell"),
        (12, "vermell"),
    ],
)
def test_discovery_frescor_kopia(
    entorn_jinja,
    dades_pc,
    config_pc,
    hores,
    estat,
):
    dades_pc["kopia"]["snapshots"][0][
        "startTime"
    ] = timestamp(hores)

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == estat

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_versio",
        payload,
    ) == "0.23.1"

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_fonts",
        payload,
    ) == "2"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == ("0" if estat == "verd" else "1")


@pytest.mark.parametrize(
    "nombre_fonts",
    (0, 1, 2, 5, 10),
)
def test_discovery_nombre_fonts_kopia(
    entorn_jinja,
    dades_pc,
    config_pc,
    nombre_fonts,
):
    dades_pc["kopia"]["snapshots"] = [
        {
            "id": f"snapshot-{index}",
            "source": {
                "path": f"/backup/font-{index}",
            },
            "startTime": timestamp(4),
        }
        for index in range(nombre_fonts)
    ]

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_fonts",
        payload,
    ) == str(nombre_fonts)

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == (
        "vermell"
        if nombre_fonts == 0
        else "verd"
    )


def test_discovery_kopia_snapshots_repetits(
    entorn_jinja,
    dades_pc,
    config_pc,
):
    dades_pc["kopia"]["snapshots"].extend(
        [
            {
                "id": f"historical-{index}",
                "source": {"path": PERSONAL},
                "startTime": timestamp(24 + index),
            }
            for index in range(20)
        ]
    )

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert len(payload["kopia"]["snapshots"]) == 22

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_fonts",
        payload,
    ) == "2"

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "verd"


# ============================================================
# COMPATIBILITAT DELS SENSORS D'EINES
# ============================================================


@pytest.mark.parametrize(
    "hores,estat",
    [
        (4, "verd"),
        (30, "groc"),
        (36, "groc"),
        (48, "vermell"),
        (72, "vermell"),
    ],
)
def test_discovery_frescor_eines(
    entorn_jinja,
    dades_pc,
    config_pc,
    hores,
    estat,
):
    dades_pc["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(hores)

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "eines_estat",
        payload,
    ) == estat

    assert renderitzar_valor(
        entorn_jinja,
        "eines_antiguitat",
        payload,
    ) == str(float(hores))

    assert renderitzar_valor(
        entorn_jinja,
        "eines_darrera_execucio",
        payload,
    ) == timestamp(hores)

    assert renderitzar_valor(
        entorn_jinja,
        "eines_total",
        payload,
    ) == "1"

    assert renderitzar_valor(
        entorn_jinja,
        "eines_errors",
        payload,
    ) == "0"

    assert renderitzar_atributs(
        entorn_jinja,
        "eines_errors",
        payload,
    ) == {"estat": estat}


@pytest.mark.parametrize(
    "total,errors,estat",
    [
        (1, 0, "verd"),
        (1, 1, "vermell"),
        (2, 1, "groc"),
        (2, 2, "vermell"),
        (5, 0, "verd"),
        (5, 2, "groc"),
        (5, 5, "vermell"),
    ],
)
def test_discovery_resultat_eines(
    entorn_jinja,
    dades_pc,
    config_pc,
    total,
    errors,
    estat,
):
    document = dades_pc["eines"]["dades"]

    eina_base = deepcopy(
        document["eines"]["antigravity"]
    )

    document["eines"] = {}

    for index in range(total):
        eina = deepcopy(eina_base)

        eina["nom"] = f"Eina {index}"
        eina["resultat"] = (
            "error" if index < errors else "ok"
        )

        document["eines"][f"eina-{index}"] = eina

    document["resum"] = {
        "total": total,
        "correctes": total - errors,
        "errors": errors,
    }

    document["resultat"] = (
        "ok" if errors == 0
        else "error" if errors == total
        else "parcial"
    )

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "eines_estat",
        payload,
    ) == estat

    assert renderitzar_valor(
        entorn_jinja,
        "eines_total",
        payload,
    ) == str(total)

    assert renderitzar_valor(
        entorn_jinja,
        "eines_errors",
        payload,
    ) == str(errors)

    atributs = renderitzar_atributs(
        entorn_jinja,
        "eines_estat",
        payload,
    )

    assert atributs["total"] == total
    assert atributs["correctes"] == total - errors
    assert atributs["errors"] == errors
    assert len(atributs["eines"]) == total
    assert atributs["estat"] == estat


# ============================================================
# COMPATIBILITAT DE LES INCIDÈNCIES AGREGADES
# ============================================================


@pytest.fixture
def payload_pc_incidencies(
    dades_pc,
    config_pc,
):
    dades_pc["temperatures"][
        "coretemp-isa-0000"
    ]["Package id 0"]["temp1_input"] = 85

    dades_pc["kopia"]["snapshots"][0][
        "startTime"
    ] = timestamp(9)

    dades_pc["eines"]["dades"][
        "darrera_execucio"
    ] = timestamp(72)

    return generar_payload_pc(
        dades_pc,
        config_pc,
    )


def test_discovery_estat_agregat(
    entorn_jinja,
    payload_pc_incidencies,
):
    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload_pc_incidencies,
    ) == "vermell"


def test_discovery_recompte_incidencies(
    entorn_jinja,
    payload_pc_incidencies,
):
    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload_pc_incidencies,
    ) == "3"


def test_discovery_detall_incidencies(
    entorn_jinja,
    payload_pc_incidencies,
):
    esperat = "\n".join(
        [
            "Temperatura CPU elevada: 85.0 °C",
            f"Backup Kopia de {PERSONAL} fa 9.0 hores",
            (
                "Sincronitzador d'eines: "
                "darrera execucio fa 72.0 hores"
            ),
        ]
    )

    assert renderitzar_valor(
        entorn_jinja,
        "detall_incidencies",
        payload_pc_incidencies,
    ) == esperat


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_discovery_tots_sensors_amb_incidencies(
    entorn_jinja,
    payload_pc_incidencies,
    identificador,
):
    resultat = renderitzar_valor(
        entorn_jinja,
        identificador,
        payload_pc_incidencies,
    )

    assert isinstance(resultat, str)
    assert resultat.strip()


@pytest.mark.parametrize(
    "identificador",
    SENSORS_AMB_ATRIBUTS,
)
def test_discovery_tots_atributs_amb_incidencies(
    entorn_jinja,
    payload_pc_incidencies,
    identificador,
):
    atributs = renderitzar_atributs(
        entorn_jinja,
        identificador,
        payload_pc_incidencies,
    )

    assert isinstance(atributs, dict)

    assert atributs["estat"] in (
        "verd",
        "groc",
        "vermell",
    )


# ============================================================
# DADES ABSENTS, INVÀLIDES I DESHABILITADES
# ============================================================


@pytest.mark.parametrize(
    "kopia",
    [
        {},
        None,
        False,
        "invalid",
        [],
        {"snapshots": []},
        {"versio": None, "snapshots": []},
    ],
)
def test_discovery_versio_kopia_absent(
    entorn_jinja,
    dades_pc,
    config_pc,
    kopia,
):
    dades_pc["kopia"] = kopia

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_versio",
        payload,
    ) == "None"


@pytest.mark.parametrize(
    "chip,camp,sensor,valors",
    CASOS_TEMPERATURES,
)
@pytest.mark.parametrize(
    "valor",
    [
        None,
        "invalid",
        True,
        False,
        [],
        {},
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_discovery_temperatura_invalida(
    entorn_jinja,
    dades_pc,
    config_pc,
    chip,
    camp,
    sensor,
    valors,
    valor,
):
    dades_pc["temperatures"][
        chip
    ][camp]["temp1_input"] = valor

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        sensor,
        payload,
    ) == "None"

    assert renderitzar_atributs(
        entorn_jinja,
        sensor,
        payload,
    ) == {"estat": "vermell"}

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "vermell"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "1"


@pytest.mark.parametrize(
    "chip,camp,sensor,valors",
    CASOS_TEMPERATURES,
)
def test_discovery_sensor_absent(
    entorn_jinja,
    dades_pc,
    config_pc,
    chip,
    camp,
    sensor,
    valors,
):
    dades_pc["temperatures"].pop(chip)

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        sensor,
        payload,
    ) == "None"

    assert renderitzar_atributs(
        entorn_jinja,
        sensor,
        payload,
    ) == {"estat": "vermell"}


def test_discovery_temperatures_absents(
    entorn_jinja,
    dades_pc,
    config_pc,
):
    dades_pc.pop("temperatures")

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    for sensor in (
        "cpu_temperatura",
        "nvme_temperatura",
        "acpi_temperatura",
    ):
        assert renderitzar_valor(
            entorn_jinja,
            sensor,
            payload,
        ) == "None"

        assert renderitzar_atributs(
            entorn_jinja,
            sensor,
            payload,
        ) == {"estat": "vermell"}

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "3"


@pytest.mark.parametrize(
    "config_key,chip,camp,sensor",
    [
        (
            "cpu",
            "coretemp-isa-0000",
            "Package id 0",
            "cpu_temperatura",
        ),
        (
            "nvme",
            "nvme-pci-0100",
            "Composite",
            "nvme_temperatura",
        ),
        (
            "acpi",
            "acpitz-acpi-0",
            "temp1",
            "acpi_temperatura",
        ),
    ],
)
@pytest.mark.parametrize(
    "valor",
    [42.5, 120, None],
)
def test_discovery_sensor_deshabilitat(
    entorn_jinja,
    dades_pc,
    config_pc,
    config_key,
    chip,
    camp,
    sensor,
    valor,
):
    config_pc["temperatura"][
        config_key
    ]["enabled"] = False

    dades_pc["temperatures"][
        chip
    ][camp]["temp1_input"] = valor

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        sensor,
        payload,
    ) == str(valor)

    assert renderitzar_atributs(
        entorn_jinja,
        sensor,
        payload,
    ) == {"estat": "none"}

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "verd"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "0"


@pytest.mark.parametrize(
    "amb_dades",
    [True, False],
)
def test_discovery_temperatura_global_deshabilitada(
    entorn_jinja,
    dades_pc,
    config_pc,
    amb_dades,
):
    config_pc["temperatura"]["enabled"] = False

    if not amb_dades:
        dades_pc.pop("temperatures")

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    for sensor in (
        "cpu_temperatura",
        "nvme_temperatura",
        "acpi_temperatura",
    ):
        assert renderitzar_atributs(
            entorn_jinja,
            sensor,
            payload,
        ) == {"estat": "none"}

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "verd"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "0"


def test_discovery_kopia_absent(
    entorn_jinja,
    dades_pc,
    config_pc,
):
    dades_pc.pop("kopia")

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_versio",
        payload,
    ) == "None"

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_fonts",
        payload,
    ) == "0"

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "vermell"


@pytest.mark.parametrize(
    "amb_dades",
    [True, False],
)
def test_discovery_kopia_deshabilitat(
    entorn_jinja,
    dades_pc,
    config_pc,
    amb_dades,
):
    config_pc["kopia"]["enabled"] = False

    if not amb_dades:
        dades_pc.pop("kopia")

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_fonts",
        payload,
    ) == "0"

    assert renderitzar_valor(
        entorn_jinja,
        "kopia_versio",
        payload,
    ) == (
        "0.23.1" if amb_dades else "None"
    )

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "verd"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "0"


@pytest.mark.parametrize(
    "cas",
    [
        "absent",
        "no_disponible",
        "document_invalid",
        "versio_esquema_invalida",
        "inventari_buit",
        "timestamp_invalid",
    ],
)
def test_discovery_eines_invalides(
    entorn_jinja,
    dades_pc,
    config_pc,
    cas,
):
    if cas == "absent":
        dades_pc.pop("eines")

    elif cas == "no_disponible":
        dades_pc["eines"] = {
            "disponible": False,
            "dades": {},
            "error": "Error SSH",
        }

    elif cas == "document_invalid":
        dades_pc["eines"]["dades"] = []

    elif cas == "versio_esquema_invalida":
        dades_pc["eines"]["dades"][
            "schema_version"
        ] = 99

    elif cas == "inventari_buit":
        dades_pc["eines"]["dades"][
            "eines"
        ] = {}

    else:
        dades_pc["eines"]["dades"][
            "darrera_execucio"
        ] = "invalid"

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    esperats = {
        "eines_estat": "vermell",
        "eines_darrera_execucio": "None",
        "eines_antiguitat": "None",
        "eines_total": "0",
        "eines_errors": "0",
        "estat": "vermell",
    }

    for sensor, esperat in esperats.items():
        assert renderitzar_valor(
            entorn_jinja,
            sensor,
            payload,
        ) == esperat

    atributs = renderitzar_atributs(
        entorn_jinja,
        "eines_estat",
        payload,
    )

    assert atributs["estat"] == "vermell"
    assert atributs["disponible"] is False
    assert atributs["eines"] == {}


@pytest.mark.parametrize(
    "amb_dades",
    [True, False],
)
def test_discovery_eines_deshabilitades(
    entorn_jinja,
    dades_pc,
    config_pc,
    amb_dades,
):
    config_pc["eines"]["enabled"] = False

    if not amb_dades:
        dades_pc.pop("eines")

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    esperats = {
        "eines_estat": "none",
        "eines_darrera_execucio": "None",
        "eines_antiguitat": "None",
        "eines_total": "0",
        "eines_errors": "0",
        "estat": "verd",
        "incidencies": "0",
    }

    for sensor, esperat in esperats.items():
        assert renderitzar_valor(
            entorn_jinja,
            sensor,
            payload,
        ) == esperat

    assert renderitzar_atributs(
        entorn_jinja,
        "eines_errors",
        payload,
    ) == {"estat": "none"}


@pytest.fixture(
    params=[
        "sense_dades",
        "tot_deshabilitat",
        "temperatures_absents",
        "kopia_absent",
        "eines_absents",
        "nomes_hostname",
    ],
)
def payload_pc_degradat(
    request,
    dades_pc,
    config_pc,
):
    cas = request.param

    if cas == "sense_dades":
        dades_pc = {}

    elif cas == "tot_deshabilitat":
        for component in (
            "temperatura",
            "kopia",
            "eines",
        ):
            config_pc[component]["enabled"] = False

    elif cas == "temperatures_absents":
        dades_pc.pop("temperatures")

    elif cas == "kopia_absent":
        dades_pc.pop("kopia")

    elif cas == "eines_absents":
        dades_pc.pop("eines")

    elif cas == "nomes_hostname":
        dades_pc = {"hostname": "asterix"}

    return generar_payload_pc(
        dades_pc,
        config_pc,
    )


@pytest.mark.parametrize(
    "identificador",
    SENSORS_ESPERATS,
)
def test_discovery_valors_degradats(
    entorn_jinja,
    payload_pc_degradat,
    identificador,
):
    valor = renderitzar_valor(
        entorn_jinja,
        identificador,
        payload_pc_degradat,
    )

    assert isinstance(valor, str)
    assert valor.strip()


@pytest.mark.parametrize(
    "identificador",
    SENSORS_AMB_ATRIBUTS,
)
def test_discovery_atributs_degradats(
    entorn_jinja,
    payload_pc_degradat,
    identificador,
):
    atributs = renderitzar_atributs(
        entorn_jinja,
        identificador,
        payload_pc_degradat,
    )

    assert isinstance(atributs, dict)

    assert atributs["estat"] in (
        "verd",
        "groc",
        "vermell",
        "none",
    )


def test_discovery_tot_deshabilitat(
    entorn_jinja,
    dades_pc,
    config_pc,
):
    for component in (
        "temperatura",
        "kopia",
        "eines",
    ):
        config_pc[component]["enabled"] = False

    payload = generar_payload_pc(
        dades_pc,
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "vermell"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "0"

    assert renderitzar_valor(
        entorn_jinja,
        "detall_incidencies",
        payload,
    ) == "Cap incidència"


def test_discovery_absencia_total_dades(
    entorn_jinja,
    config_pc,
):
    payload = generar_payload_pc(
        {},
        config_pc,
    )

    assert renderitzar_valor(
        entorn_jinja,
        "estat",
        payload,
    ) == "vermell"

    assert renderitzar_valor(
        entorn_jinja,
        "incidencies",
        payload,
    ) == "5"
