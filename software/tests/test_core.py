"""Proves unitàries del nucli del Supervisor LagaliaTIC."""

import pytest

from pathlib import Path
from unittest.mock import Mock

from lgt_tic_supervisor.core.models import Servei

from lgt_tic_supervisor.core.services import (
    obtenir_serveis,
    construir_payload_pc_asterix,
)

from lgt_tic_supervisor.core.supervisor import (
    construir_payload,
    executar_servei,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.core.supervisor import (
    construir_payload,
    executar_servei,
    publicar_global,
)


def test_cataleg_serveis():
    serveis = obtenir_serveis()

    assert tuple(s.id for s in serveis) == (
        "proxmox",
        "docker",
        "zfs",
        "rre",
        "vpn",
        "pc-asterix",
    )

    assert all(callable(s.collector) for s in serveis)
    assert all(callable(s.avaluador) for s in serveis)
    assert all(callable(s.discovery) for s in serveis)

    assert all(s.constructor_payload is None for s in serveis[:-1])

    assert serveis[-1].constructor_payload is construir_payload_pc_asterix


def test_identificadors_unics():
    identificadors = [s.id for s in obtenir_serveis()]

    assert len(identificadors) == len(set(identificadors))


def test_fitxers_configuracio():
    config_dir = Path(__file__).resolve().parents[1] / "conf" / "serveis"

    for servei in obtenir_serveis():
        assert servei.fitxer_config == f"{servei.id}.yaml"
        assert (config_dir / servei.fitxer_config).is_file()


def test_payload_estandard():
    dades = {"valor": 42}

    avaluacio = {
        "estat": "groc",
        "incidencies": ["Incidència de prova"],
        "metriques": {"valor": 42},
    }

    assert construir_payload(dades, avaluacio) == {
        "estat": "groc",
        "incidencies": ["Incidència de prova"],
        "metriques": {"valor": 42},
        "dades": {"valor": 42},
    }


def test_payload_pc_asterix():
    dades = {
        "kopia": {"resultat": "ok"},
        "altres_dades": 42,
    }

    avaluacio = {
        "estat": "verd",
        "incidencies": [],
        "metriques": {"cpu": 12},
        "informacio": {"hostname": "asterix"},
    }

    assert construir_payload_pc_asterix(
        dades,
        avaluacio,
    ) == {
        "estat": "verd",
        "incidencies": [],
        "metriques": {"cpu": 12},
        "informacio": {"hostname": "asterix"},
        "kopia": {"resultat": "ok"},
    }


def test_executar_servei_estandard(monkeypatch):
    dades = {"valor": 42}
    config = {"llindar": 50}

    avaluacio = {
        "estat": "verd",
        "incidencies": [],
        "metriques": {"valor": 42},
    }

    collector = Mock(return_value=dades)
    avaluador = Mock(return_value=avaluacio)
    discovery = Mock()
    publicar = Mock()

    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_mqtt",
        publicar,
    )

    servei = Servei(
        id="prova",
        nom="Servei de prova",
        fitxer_config="prova.yaml",
        collector=collector,
        avaluador=avaluador,
        discovery=discovery,
    )

    estat = executar_servei(servei, config)

    assert estat == "verd"

    collector.assert_called_once_with()
    avaluador.assert_called_once_with(dades, config)

    publicar.assert_called_once_with(
        "prova",
        {
            "estat": "verd",
            "incidencies": [],
            "metriques": {"valor": 42},
            "dades": {"valor": 42},
        },
    )

    discovery.assert_not_called()


def test_executar_servei_payload_propi(monkeypatch):
    dades = {"valor": 42}
    config = {}

    avaluacio = {"estat": "groc"}

    payload = {
        "estat": "groc",
        "valor_especific": 42,
    }

    constructor = Mock(return_value=payload)
    publicar = Mock()

    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_mqtt",
        publicar,
    )

    servei = Servei(
        id="prova",
        nom="Servei de prova",
        fitxer_config="prova.yaml",
        collector=Mock(return_value=dades),
        avaluador=Mock(return_value=avaluacio),
        discovery=Mock(),
        constructor_payload=constructor,
    )

    estat = executar_servei(servei, config)

    assert estat == "groc"

    constructor.assert_called_once_with(
        dades,
        avaluacio,
    )

    publicar.assert_called_once_with(
        "prova",
        payload,
    )


@pytest.fixture
def servei_simulat(monkeypatch):
    collector = Mock(return_value={"valor": 42})

    avaluador = Mock(
        return_value={
            "estat": "verd",
            "incidencies": [],
            "metriques": {},
        }
    )

    constructor = Mock(return_value={"estat": "verd"})

    publicar = Mock()

    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_mqtt",
        publicar,
    )

    servei = Servei(
        id="prova",
        nom="Servei de prova",
        fitxer_config="prova.yaml",
        collector=collector,
        avaluador=avaluador,
        discovery=Mock(),
        constructor_payload=constructor,
    )

    return servei, publicar


@pytest.mark.parametrize(
    "error",
    (
        ErrorConfiguracio("Configuració incorrecta"),
        RuntimeError("Adquisició incorrecta"),
    ),
)
def test_executar_servei_error_adquisicio(
    servei_simulat,
    error,
):
    servei, publicar = servei_simulat

    servei.collector.side_effect = error

    assert executar_servei(servei, {}) == "vermell"

    servei.avaluador.assert_not_called()
    servei.constructor_payload.assert_not_called()
    publicar.assert_not_called()


def test_executar_servei_error_avaluacio(
    servei_simulat,
):
    servei, publicar = servei_simulat

    servei.avaluador.side_effect = ValueError("Error simulat")

    assert executar_servei(servei, {}) == "vermell"

    servei.constructor_payload.assert_not_called()
    publicar.assert_not_called()


@pytest.mark.parametrize(
    "avaluacio",
    (
        {},
        {"estat": None},
        {"estat": "desconegut"},
    ),
)
def test_executar_servei_estat_invalid(
    servei_simulat,
    avaluacio,
):
    servei, publicar = servei_simulat

    servei.avaluador.return_value = avaluacio

    assert executar_servei(servei, {}) == "vermell"

    servei.constructor_payload.assert_not_called()
    publicar.assert_not_called()


@pytest.mark.parametrize(
    "estat",
    ("verd", "groc", "vermell"),
)
def test_executar_servei_error_payload(
    servei_simulat,
    estat,
):
    servei, publicar = servei_simulat

    servei.avaluador.return_value["estat"] = estat

    servei.constructor_payload.side_effect = RuntimeError("Error simulat")

    assert executar_servei(servei, {}) == estat

    publicar.assert_not_called()


@pytest.mark.parametrize(
    "estat",
    ("verd", "groc", "vermell"),
)
def test_executar_servei_error_publicacio(
    servei_simulat,
    estat,
):
    servei, publicar = servei_simulat

    servei.avaluador.return_value["estat"] = estat
    servei.constructor_payload.return_value["estat"] = estat

    publicar.side_effect = RuntimeError("Broker no disponible")

    assert executar_servei(servei, {}) == estat

    publicar.assert_called_once()


def test_publicacio_global_correcta(monkeypatch):
    monkeypatch.setenv(
        "MQTT_TOPIC_BASE",
        "lagaliatic/dev/supervisio",
    )

    publicar = Mock()

    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar",
        publicar,
    )

    payload = {"estat": "verd"}

    assert publicar_global("estat", payload) is True

    publicar.assert_called_once_with(
        "lagaliatic/dev/supervisio/estat",
        payload,
    )


def test_publicacio_global_error(monkeypatch):
    monkeypatch.setenv(
        "MQTT_TOPIC_BASE",
        "lagaliatic/dev/supervisio",
    )

    publicar = Mock(side_effect=RuntimeError("Broker no disponible"))

    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar",
        publicar,
    )

    assert (
        publicar_global(
            "estat",
            {"estat": "verd"},
        )
        is False
    )

    publicar.assert_called_once()


# ============================================================
# DISPONIBILITAT DE KOPIA AL PAYLOAD PC ASTERIX
# ============================================================


@pytest.mark.parametrize(
    "dades",
    [
        {},
        {"kopia": None},
        {"kopia": False},
        {"kopia": True},
        {"kopia": 42},
        {"kopia": ""},
        {"kopia": "invalid"},
        {"kopia": []},
        {"kopia": [1, 2]},
    ],
)
def test_payload_pc_asterix_kopia_no_disponible(
    dades,
):
    avaluacio = {
        "estat": "vermell",
        "incidencies": [
            {
                "nivell": "vermell",
                "missatge": "Kopia no disponible",
            },
        ],
        "metriques": {},
        "informacio": {"kopia": {}},
    }

    resultat = construir_payload_pc_asterix(
        dades,
        avaluacio,
    )

    assert resultat == {
        **avaluacio,
        "kopia": {},
    }


@pytest.mark.parametrize(
    "kopia",
    [
        {},
        {"versio": "0.23.1"},
        {"snapshots": []},
        {
            "versio": "0.23.1",
            "snapshots": [
                {"id": "snapshot-01"},
            ],
        },
    ],
)
def test_payload_pc_asterix_preserva_kopia(kopia):
    avaluacio = {
        "estat": "verd",
        "incidencies": [],
        "metriques": {},
        "informacio": {},
    }

    resultat = construir_payload_pc_asterix(
        {"kopia": kopia},
        avaluacio,
    )

    assert resultat["kopia"] == kopia


def test_payload_pc_asterix_no_modifica_dades():
    from copy import deepcopy

    dades = {
        "kopia": {
            "versio": "0.23.1",
            "snapshots": [],
        },
    }

    avaluacio = {
        "estat": "verd",
        "incidencies": [],
        "metriques": {},
        "informacio": {},
    }

    dades_originals = deepcopy(dades)
    avaluacio_original = deepcopy(avaluacio)

    construir_payload_pc_asterix(
        dades,
        avaluacio,
    )

    assert dades == dades_originals
    assert avaluacio == avaluacio_original
