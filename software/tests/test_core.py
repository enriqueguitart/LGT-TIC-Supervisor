"""Proves unitàries del nucli del Supervisor LagaliaTIC."""

import pytest

from pathlib import Path
from unittest.mock import Mock

from lgt_tic_supervisor.core.models import Servei

from lgt_tic_supervisor.evaluation.models import (
    EvaluationResult,
    EvaluationStatus,
    Severity,
)
from lgt_tic_supervisor.evaluation.summary import build_service_evaluation
from lgt_tic_supervisor.evaluation.models import EvaluationQuality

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


def avaluacio_comuna(severitat=Severity.NORMAL):
    return build_service_evaluation(
        service="prova",
        results=(EvaluationResult(
            metric="prova",
            value=42,
            status=EvaluationStatus.EVALUATED,
            severity=severitat,
        ),),
        available=True,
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
    assert all(s.avaluador.__name__.startswith("avaluar_complet_") for s in serveis)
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
    comu = avaluacio_comuna()
    avaluador = Mock(return_value=(comu, avaluacio))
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

    evaluation, estat = executar_servei(servei, config)

    assert evaluation is comu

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
            "severitat": 0,
            "qualitat": "GOOD",
            "disponible": True,
            "incidencies_comunes": [],
        },
    )

    discovery.assert_not_called()


def test_executar_servei_payload_propi(monkeypatch):
    dades = {"valor": 42}
    config = {}

    avaluacio = {"estat": "groc"}
    comu = avaluacio_comuna(Severity.LOW)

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
        avaluador=Mock(return_value=(comu, avaluacio)),
        discovery=Mock(),
        constructor_payload=constructor,
    )

    evaluation, estat = executar_servei(servei, config)

    assert evaluation is comu

    assert estat == "groc"

    constructor.assert_called_once_with(
        dades,
        avaluacio,
    )

    publicar.assert_called_once_with(
        "prova",
        {
            **payload,
            "severitat": 1,
            "qualitat": "GOOD",
            "disponible": True,
            "incidencies_comunes": [
                {"nivell": 1, "missatge": "prova: LOW", "metrica": "prova"},
            ],
        },
    )

    assert payload == {"estat": "groc", "valor_especific": 42}


@pytest.fixture
def servei_simulat(monkeypatch):
    collector = Mock(return_value={"valor": 42})

    avaluador = Mock(
        return_value=(avaluacio_comuna(), {
            "estat": "verd",
            "incidencies": [],
            "metriques": {},
        })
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

    evaluation, estat = executar_servei(servei, {})
    assert evaluation.service == servei.id
    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()
    assert estat == "vermell"

    servei.avaluador.assert_not_called()
    servei.constructor_payload.assert_not_called()
    publicar.assert_not_called()


def test_executar_servei_error_avaluacio(
    servei_simulat,
):
    servei, publicar = servei_simulat

    servei.avaluador.side_effect = ValueError("Error simulat")

    evaluation, estat = executar_servei(servei, {})
    assert evaluation.service == servei.id
    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()
    assert estat == "vermell"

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

    servei.avaluador.return_value = (avaluacio_comuna(), avaluacio)

    evaluation, estat = executar_servei(servei, {})
    assert evaluation.service == servei.id
    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()
    assert estat == "vermell"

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

    comu, legacy = servei.avaluador.return_value
    legacy["estat"] = estat

    servei.constructor_payload.side_effect = RuntimeError("Error simulat")

    evaluation, estat_legacy = executar_servei(servei, {})
    assert evaluation is comu
    assert estat_legacy == estat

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

    comu, legacy = servei.avaluador.return_value
    legacy["estat"] = estat
    servei.constructor_payload.return_value["estat"] = estat

    publicar.side_effect = RuntimeError("Broker no disponible")

    evaluation, estat_legacy = executar_servei(servei, {})
    assert evaluation is comu
    assert estat_legacy == estat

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


@pytest.mark.parametrize("configuracio_absent", (False, True))
def test_cicle_model_comu(servei_simulat, monkeypatch, configuracio_absent):
    from dataclasses import replace
    from time import monotonic

    from lgt_tic_supervisor.core.supervisor import executar_cicle

    servei, _ = servei_simulat
    comu = avaluacio_comuna(Severity.LOW)
    servei.avaluador.return_value = (
        comu,
        {"estat": "vermell", "incidencies": [], "metriques": {}},
    )
    inaccessible = replace(servei, id="absent")
    publicar = Mock()
    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_global",
        publicar,
    )

    serveis = (servei, inaccessible) if configuracio_absent else (servei,)
    resum = executar_cicle(
        serveis,
        {servei.id: {}},
        monotonic(),
    )

    assert resum.severity is Severity.LOW
    assert resum.quality is (
        EvaluationQuality.PARTIAL if configuracio_absent else EvaluationQuality.GOOD
    )
    assert resum.available is not configuracio_absent
    assert resum.incidents == comu.incidents
    payload = publicar.call_args_list[0].args[1]
    assert payload["estat"] == "vermell"
    assert payload["severitat"] == 1
    assert payload["qualitat"] == ("PARTIAL" if configuracio_absent else "GOOD")
    assert payload["disponible"] is not configuracio_absent
    assert payload["incidencies"] == [
        {"servei": "prova", "nivell": 1, "missatge": "prova: LOW", "metrica": "prova"},
    ]
    servei.collector.assert_called_once()
    servei.avaluador.assert_called_once()


def test_publicacio_avaluacio_insuficient(servei_simulat):
    servei, publicar = servei_simulat

    comu = build_service_evaluation(
        service=servei.id,
        results=(),
        available=False,
    )
    servei.avaluador.return_value = (comu, {"estat": "vermell"})
    servei.constructor_payload.return_value = {"estat": "vermell"}

    evaluation, estat = executar_servei(servei, {})

    assert evaluation is comu
    assert estat == "vermell"
    publicar.assert_called_once_with(
        servei.id,
        {
            "estat": "vermell",
            "severitat": None,
            "qualitat": "INSUFFICIENT",
            "disponible": False,
            "incidencies_comunes": [],
        },
    )


def test_cicle_incidencies_serveis(servei_simulat, monkeypatch):
    from dataclasses import replace
    from time import monotonic

    from lgt_tic_supervisor.core.supervisor import executar_cicle

    servei, _ = servei_simulat
    comu = avaluacio_comuna(Severity.MEDIUM)
    legacy = {"estat": "groc"}
    servei.avaluador.return_value = (comu, legacy)

    altre = replace(
        servei,
        id="altre",
        avaluador=Mock(return_value=(replace(comu, service="altre"), legacy)),
    )

    publicar = Mock()
    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_global",
        publicar,
    )

    resum = executar_cicle((servei, altre), {"prova": {}, "altre": {}}, monotonic())

    assert len(resum.incidents) == 2
    payload = publicar.call_args_list[0].args[1]
    assert payload["incidencies"] == [
        {"servei": nom, "nivell": 2, "missatge": "prova: MEDIUM", "metrica": "prova"}
        for nom in ("prova", "altre")
    ]


def test_cicle_buit(monkeypatch):
    from time import monotonic
    from lgt_tic_supervisor.core.supervisor import executar_cicle

    publicar = Mock()
    monkeypatch.setattr(
        "lgt_tic_supervisor.core.supervisor.publicar_global",
        publicar,
    )

    resum = executar_cicle((), {}, monotonic())

    assert resum.severity is None
    assert resum.quality is EvaluationQuality.INSUFFICIENT
    assert resum.available is False
    assert resum.incidents == ()
    payload = publicar.call_args_list[0].args[1]
    assert payload["estat"] == "verd"
    assert payload["severitat"] is None
    assert payload["qualitat"] == "INSUFFICIENT"
    assert payload["disponible"] is False
    assert payload["incidencies"] == []
