"""Proves d'aïllament dels serveis del Supervisor."""

from importlib import import_module
from pathlib import Path
from unittest.mock import Mock

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

supervisor = import_module("lgt_tic_supervisor.main")
cataleg = import_module("lgt_tic_supervisor.core.services")
motor = import_module("lgt_tic_supervisor.core.supervisor")

TOPIC_BASE = "lagaliatic/dev/supervisio"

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


@pytest.fixture
def entorn_simulat(monkeypatch):
    monkeypatch.setenv("MQTT_TOPIC_BASE", TOPIC_BASE)
    monkeypatch.setenv(
        "MQTT_CLIENT_ID",
        "lgt-tic-supervisor-dev",
    )
    monkeypatch.setenv("MQTT_DISCOVERY_ENABLED", "false")
    monkeypatch.setenv("SUPERVISOR_INTERVAL", "60")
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

    collectors = {}
    avaluadors = {}
    discoveries = {}

    for servei in SERVEIS:
        nom = "pc" if servei == "pc-asterix" else servei

        dades = {"origen": servei}

        avaluacio = {
            "estat": "verd",
            "incidencies": [],
            "metriques": {},
        }

        if servei == "pc-asterix":
            dades["kopia"] = {}
            avaluacio["informacio"] = {}

        collectors[servei] = Mock(return_value=dades)
        avaluadors[servei] = Mock(return_value=avaluacio)

        monkeypatch.setattr(
            cataleg,
            f"recollir_{nom}",
            collectors[servei],
        )

        monkeypatch.setattr(
            cataleg,
            f"avaluar_{nom}",
            avaluadors[servei],
        )

    # Bloquegem qualsevol publicació Discovery real.
    for servei in ("supervisor", *SERVEIS):
        discoveries[servei] = Mock()

        monkeypatch.setattr(
            supervisor if servei == "supervisor" else cataleg,
            f"publicar_discovery_{servei.replace('-', '_')}",
            discoveries[servei],
        )

    publicar_servei = Mock()
    publicar_global = Mock()

    monkeypatch.setattr(
        motor,
        "publicar_mqtt",
        publicar_servei,
    )

    monkeypatch.setattr(
        motor,
        "publicar",
        publicar_global,
    )

    espera = Mock(side_effect=FiCicle)

    monkeypatch.setattr(
        supervisor.time,
        "sleep",
        espera,
    )

    return {
        "collectors": collectors,
        "avaluadors": avaluadors,
        "discoveries": discoveries,
        "publicar_servei": publicar_servei,
        "publicar_global": publicar_global,
        "espera": espera,
    }


def executar_cicle(entorn):
    with pytest.raises(FiCicle):
        supervisor.main()

    entorn["espera"].assert_called_once_with(60)

    for discovery in entorn["discoveries"].values():
        discovery.assert_not_called()


def validar_estat_global(
    entorn,
    estat_esperat="vermell",
):
    crides = entorn["publicar_global"].call_args_list

    assert len(crides) == 2

    topic, payload = crides[0].args

    assert topic == f"{TOPIC_BASE}/estat"
    assert payload["estat"] == estat_esperat
    assert "timestamp" in payload

    topic, payload = crides[1].args

    assert topic == f"{TOPIC_BASE}/uptime"
    assert payload["uptime_s"] >= 0


def validar_publicacions_serveis(entorn, esperats):
    crides = entorn["publicar_servei"].call_args_list

    publicats = [crida.args[0] for crida in crides]

    assert publicats == esperats

    for crida in crides:
        assert crida.args[1]["estat"] == "verd"


@pytest.mark.parametrize("servei_fallit", SERVEIS)
def test_error_adquisicio(entorn_simulat, servei_fallit):
    entorn = entorn_simulat

    entorn["collectors"][servei_fallit].side_effect = RuntimeError(
        "Error d'adquisició simulat"
    )

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()

        if servei == servei_fallit:
            entorn["avaluadors"][servei].assert_not_called()
        else:
            entorn["avaluadors"][servei].assert_called_once()

    validar_publicacions_serveis(
        entorn,
        [servei for servei in SERVEIS if servei != servei_fallit],
    )

    validar_estat_global(entorn)


def test_error_avaluacio(entorn_simulat):
    entorn = entorn_simulat

    entorn["avaluadors"]["docker"].side_effect = ValueError("Error d'avaluació simulat")

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_called_once()

    validar_publicacions_serveis(
        entorn,
        [servei for servei in SERVEIS if servei != "docker"],
    )

    validar_estat_global(entorn)


def test_error_publicacio_servei(entorn_simulat):
    entorn = entorn_simulat

    publicacions_correctes = []

    def publicar(servei, payload):
        if servei == "zfs":
            raise RuntimeError("Error de publicació simulat")

        publicacions_correctes.append(servei)

    entorn["publicar_servei"].side_effect = publicar

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_called_once()

    # S'han intentat publicar els sis serveis.
    validar_publicacions_serveis(
        entorn,
        list(SERVEIS),
    )

    # Només cinc publicacions han finalitzat correctament.
    assert publicacions_correctes == [servei for servei in SERVEIS if servei != "zfs"]

    validar_estat_global(
        entorn,
        estat_esperat="verd",
    )


def test_error_tots_els_serveis(entorn_simulat):
    entorn = entorn_simulat

    for collector in entorn["collectors"].values():
        collector.side_effect = RuntimeError("Servei no disponible")

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_not_called()

    entorn["publicar_servei"].assert_not_called()

    validar_estat_global(entorn)


@pytest.mark.parametrize(
    "contingut",
    (
        None,
        "",
        "metriques: [",
        "- valor",
        "{}",
    ),
    ids=[
        "inexistent",
        "buit",
        "yaml-invalid",
        "estructura-invalida",
        "diccionari-buit",
    ],
)
def test_error_configuracio_servei(
    entorn_simulat,
    monkeypatch,
    tmp_path,
    contingut,
):
    entorn = entorn_simulat

    serveis_dir = tmp_path / "serveis"
    serveis_dir.mkdir()

    origen = Path(__file__).resolve().parents[1] / "conf" / "serveis"

    for servei in SERVEIS:
        fitxer = serveis_dir / f"{servei}.yaml"

        if servei == "docker":
            if contingut is not None:
                fitxer.write_text(
                    contingut,
                    encoding="utf-8",
                )
        else:
            fitxer.write_bytes((origen / fitxer.name).read_bytes())

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        str(tmp_path),
    )

    executar_cicle(entorn)

    for servei in SERVEIS:
        if servei == "docker":
            entorn["collectors"][servei].assert_not_called()
            entorn["avaluadors"][servei].assert_not_called()
        else:
            entorn["collectors"][servei].assert_called_once()
            entorn["avaluadors"][servei].assert_called_once()

    validar_publicacions_serveis(
        entorn,
        [servei for servei in SERVEIS if servei != "docker"],
    )

    validar_estat_global(entorn)


def test_directori_configuracio_inexistent(
    entorn_simulat,
    monkeypatch,
    tmp_path,
):
    entorn = entorn_simulat

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        str(tmp_path / "inexistent"),
    )

    with pytest.raises(ErrorConfiguracio):
        supervisor.main()

    for collector in entorn["collectors"].values():
        collector.assert_not_called()

    entorn["publicar_servei"].assert_not_called()
    entorn["publicar_global"].assert_not_called()
    entorn["espera"].assert_not_called()


def test_totes_configuracions_invalides(
    entorn_simulat,
    monkeypatch,
    tmp_path,
):
    entorn = entorn_simulat

    serveis_dir = tmp_path / "serveis"
    serveis_dir.mkdir()

    monkeypatch.setenv(
        "LGT_TIC_SUPERVISOR_CONFIG_DIR",
        str(tmp_path),
    )

    executar_cicle(entorn)

    for collector in entorn["collectors"].values():
        collector.assert_not_called()

    for avaluador in entorn["avaluadors"].values():
        avaluador.assert_not_called()

    entorn["publicar_servei"].assert_not_called()

    validar_estat_global(entorn)


@pytest.mark.parametrize(
    "publicacions_fallides",
    (
        ("estat",),
        ("uptime",),
        ("estat", "uptime"),
    ),
    ids=[
        "estat-global",
        "uptime",
        "totes-les-globals",
    ],
)
def test_error_publicacions_globals(
    entorn_simulat,
    publicacions_fallides,
):
    entorn = entorn_simulat

    def publicar(topic, payload):
        sufix = topic.rsplit("/", 1)[-1]

        if sufix in publicacions_fallides:
            raise RuntimeError("Error de publicació simulat")

    entorn["publicar_global"].side_effect = publicar

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_called_once()

    validar_publicacions_serveis(
        entorn,
        list(SERVEIS),
    )

    validar_estat_global(
        entorn,
        estat_esperat="verd",
    )


def test_broker_mqtt_no_disponible(entorn_simulat):
    entorn = entorn_simulat

    entorn["publicar_servei"].side_effect = RuntimeError("Broker no disponible")

    entorn["publicar_global"].side_effect = RuntimeError("Broker no disponible")

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_called_once()

    validar_publicacions_serveis(
        entorn,
        list(SERVEIS),
    )

    validar_estat_global(
        entorn,
        estat_esperat="verd",
    )


def executar_dos_cicles(entorn):
    """Executa dos cicles consecutius."""

    entorn["espera"].side_effect = [
        None,
        FiCicle(),
    ]

    with pytest.raises(FiCicle):
        supervisor.main()

    assert entorn["espera"].call_count == 2

    for discovery in entorn["discoveries"].values():
        discovery.assert_not_called()


def obtenir_estats_globals(entorn):
    """Retorna els estats globals dels cicles."""

    return [
        crida.args[1]["estat"]
        for crida in entorn["publicar_global"].call_args_list
        if crida.args[0] == f"{TOPIC_BASE}/estat"
    ]


def test_recuperacio_adquisicio(entorn_simulat):
    entorn = entorn_simulat

    collector = entorn["collectors"]["docker"]

    collector.side_effect = [
        RuntimeError("Servei temporalment inaccessible"),
        collector.return_value,
    ]

    executar_dos_cicles(entorn)

    for servei in SERVEIS:
        assert entorn["collectors"][servei].call_count == 2

        esperat = 1 if servei == "docker" else 2

        assert entorn["avaluadors"][servei].call_count == esperat

    assert obtenir_estats_globals(entorn) == [
        "vermell",
        "verd",
    ]

    assert entorn["publicar_servei"].call_count == 11
    assert entorn["publicar_global"].call_count == 4


def test_recuperacio_avaluacio(entorn_simulat):
    entorn = entorn_simulat

    avaluador = entorn["avaluadors"]["zfs"]

    avaluador.side_effect = [
        ValueError("Error temporal d'avaluació"),
        avaluador.return_value,
    ]

    executar_dos_cicles(entorn)

    for servei in SERVEIS:
        assert entorn["collectors"][servei].call_count == 2
        assert entorn["avaluadors"][servei].call_count == 2

    assert obtenir_estats_globals(entorn) == [
        "vermell",
        "verd",
    ]

    assert entorn["publicar_servei"].call_count == 11
    assert entorn["publicar_global"].call_count == 4


def test_recuperacio_broker_mqtt(entorn_simulat):
    entorn = entorn_simulat

    publicar_servei = entorn["publicar_servei"]
    publicar_global = entorn["publicar_global"]

    publicar_servei.side_effect = [RuntimeError("Broker no disponible")] * 6 + [
        None
    ] * 6

    publicar_global.side_effect = [RuntimeError("Broker no disponible")] * 2 + [
        None
    ] * 2

    executar_dos_cicles(entorn)

    for servei in SERVEIS:
        assert entorn["collectors"][servei].call_count == 2
        assert entorn["avaluadors"][servei].call_count == 2

    assert publicar_servei.call_count == 12
    assert publicar_global.call_count == 4

    assert obtenir_estats_globals(entorn) == [
        "verd",
        "verd",
    ]

    topics_segons_cicle = [
        crida.args[0] for crida in publicar_global.call_args_list[2:]
    ]

    assert topics_segons_cicle == [
        f"{TOPIC_BASE}/estat",
        f"{TOPIC_BASE}/uptime",
    ]
