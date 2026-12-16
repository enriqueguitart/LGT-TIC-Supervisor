"""Proves unitàries del nucli del Supervisor LagaliaTIC."""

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
