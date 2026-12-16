"""Proves d'aïllament dels serveis del Supervisor."""

from importlib import import_module
from pathlib import Path
from unittest.mock import Mock

import pytest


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

    entorn["espera"].assert_called_once_with(supervisor.INTERVAL)

    for discovery in entorn["discoveries"].values():
        discovery.assert_not_called()


def validar_estat_global(entorn):
    crides = entorn["publicar_global"].call_args_list

    assert len(crides) == 2

    topic, payload = crides[0].args

    assert topic == f"{TOPIC_BASE}/estat"
    assert payload["estat"] == "vermell"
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

    validar_estat_global(entorn)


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
