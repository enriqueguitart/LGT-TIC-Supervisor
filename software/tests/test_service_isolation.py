"""Proves d'aïllament dels serveis del Supervisor."""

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
        avaluadors[servei] = Mock(return_value=(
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
            f"recollir_{nom}",
            collectors[servei],
        )

        monkeypatch.setattr(
            cataleg,
            f"avaluar_complet_{nom}",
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


# ============================================================
# INTEGRACIÓ DEL MODEL COMÚ D'AVALUACIÓ VPN
# ============================================================


def dades_vpn_integracio(health="pass", actius=2):
    """Construeix dades simulades del collector VPN."""

    return {
        "headscale": {
            "health": health,
            "versio": "0.28.0",
        },
        "nodes": {
            "actius": actius,
            "no_actius": (
                3 if actius is not None else None
            ),
        },
    }


@pytest.fixture
def entorn_vpn_real(entorn_simulat, monkeypatch):
    """Utilitza l'avaluador VPN real dins del nucli."""

    from lgt_tic_supervisor.evaluators.vpn import (
        avaluar_complet_vpn,
    )

    avaluador = Mock(wraps=avaluar_complet_vpn)

    monkeypatch.setattr(
        cataleg,
        "avaluar_complet_vpn",
        avaluador,
    )

    entorn_simulat["avaluadors"]["vpn"] = avaluador

    return entorn_simulat


@pytest.mark.parametrize(
    "health, actius, estat, estat_health, estat_nodes, incidencies",
    (
        pytest.param(
            "pass", 2,
            "verd", "verd", "verd", [],
            id="normal",
        ),
        pytest.param(
            "pass", 0,
            "vermell", "verd", "vermell",
            [
                {
                    "nivell": "vermell",
                    "missatge": (
                        "VPN sense prou nodes actius (0/1)"
                    ),
                },
            ],
            id="critical",
        ),
        pytest.param(
            "pass", None,
            "groc", "verd", "vermell", [],
            id="nodes-desconeguts",
        ),
        pytest.param(
            None, 2,
            "groc", "vermell", "verd", [],
            id="health-desconegut",
        ),
        pytest.param(
            "unknown", 2,
            "groc", "vermell", "verd", [],
            id="health-incompatible",
        ),
        pytest.param(
            None, 0,
            "vermell", "vermell", "vermell",
            [
                {
                    "nivell": "vermell",
                    "missatge": (
                        "VPN sense prou nodes actius (0/1)"
                    ),
                },
            ],
            id="critical-parcial",
        ),
        pytest.param(
            None, None,
            "vermell", "vermell", "vermell", [],
            id="qualitat-insuficient",
        ),
    ),
)
def test_integracio_avaluador_vpn(
    entorn_vpn_real,
    health,
    actius,
    estat,
    estat_health,
    estat_nodes,
    incidencies,
):
    """Valida l'avaluador VPN real dins del Supervisor."""

    import json

    entorn = entorn_vpn_real

    dades = dades_vpn_integracio(
        health=health,
        actius=actius,
    )

    entorn["collectors"]["vpn"].return_value = dades

    executar_cicle(entorn)

    # Tots els serveis s'han executat.
    for servei in SERVEIS:
        entorn["collectors"][servei].assert_called_once()
        entorn["avaluadors"][servei].assert_called_once()

    # Tots els serveis s'han publicat.
    crides = entorn["publicar_servei"].call_args_list

    assert [crida.args[0] for crida in crides] == list(
        SERVEIS
    )

    payloads = {
        crida.args[0]: crida.args[1]
        for crida in crides
    }

    # La VPN no afecta els resultats dels altres serveis.
    for servei in SERVEIS:
        if servei != "vpn":
            assert payloads[servei]["estat"] == "verd"

    payload = payloads["vpn"]

    assert payload["estat"] == estat
    assert payload["incidencies"] == incidencies
    assert payload["dades"] == dades

    assert payload["metriques"] == {
        "headscale": {
            "valor": health,
            "unitat": None,
            "estat": estat_health,
            "versio": "0.28.0",
        },
        "nodes": {
            "actius": {
                "valor": actius,
                "unitat": None,
                "estat": estat_nodes,
            },
            "no_actius": {
                "valor": dades["nodes"]["no_actius"],
                "unitat": None,
                "estat": "none",
            },
        },
        "estat": {
            "valor": estat,
            "unitat": None,
            "estat": estat,
        },
    }

    # El payload és serialitzable.
    assert json.loads(json.dumps(payload)) == payload

    # L'estat VPN es propaga a l'estat global.
    validar_estat_global(
        entorn,
        estat_esperat=estat,
    )


def test_integracio_vpn_error_adquisicio(
    entorn_vpn_real,
):
    """Valida una fallada d'adquisició VPN."""

    entorn = entorn_vpn_real

    entorn["collectors"]["vpn"].side_effect = (
        RuntimeError("Headscale no disponible")
    )

    executar_cicle(entorn)

    entorn["collectors"]["vpn"].assert_called_once()
    entorn["avaluadors"]["vpn"].assert_not_called()

    validar_publicacions_serveis(
        entorn,
        [
            servei
            for servei in SERVEIS
            if servei != "vpn"
        ],
    )

    validar_estat_global(
        entorn,
        estat_esperat="vermell",
    )


@pytest.mark.parametrize(
    "primer_estat, primer_recompte",
    (
        ("vermell", 0),
        ("groc", None),
    ),
)
def test_integracio_vpn_recuperacio(
    entorn_vpn_real,
    primer_estat,
    primer_recompte,
):
    """Valida la recuperació de severitat i qualitat."""

    entorn = entorn_vpn_real

    entorn["collectors"]["vpn"].side_effect = [
        dades_vpn_integracio(actius=primer_recompte),
        dades_vpn_integracio(actius=2),
    ]

    executar_dos_cicles(entorn)

    assert obtenir_estats_globals(entorn) == [
        primer_estat,
        "verd",
    ]

    payloads_vpn = [
        crida.args[1]
        for crida in entorn[
            "publicar_servei"
        ].call_args_list
        if crida.args[0] == "vpn"
    ]

    assert len(payloads_vpn) == 2

    assert payloads_vpn[0]["estat"] == primer_estat
    assert payloads_vpn[1]["estat"] == "verd"
    assert payloads_vpn[1]["incidencies"] == []

    for servei in SERVEIS:
        assert entorn["collectors"][servei].call_count == 2
        assert entorn["avaluadors"][servei].call_count == 2

    assert entorn["publicar_servei"].call_count == 12
    assert entorn["publicar_global"].call_count == 4


# ============================================================
# INTEGRACIÓ DEL MODEL COMÚ D'AVALUACIÓ PC ASTERIX
# ============================================================


from datetime import datetime, timedelta, timezone
from copy import deepcopy
import json


def dades_pc_integracio(
    cpu=42.5,
    nvme=38.2,
    acpi=31.0,
    kopia_hores=2,
    eines_hores=4,
):
    """Construeix dades representatives del collector PC."""

    now = datetime.now(timezone.utc)

    moment_kopia = (
        now - timedelta(hours=kopia_hores)
    ).isoformat()

    moment_eines = (
        now - timedelta(hours=eines_hores)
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
                    "temp1_input": nvme,
                },
            },
            "acpitz-acpi-0": {
                "temp1": {
                    "temp1_input": acpi,
                },
            },
        },
        "kopia": {
            "versio": "0.23.1",
            "snapshots": [
                {
                    "id": "snapshot-01",
                    "source": {
                        "host": "asterix",
                        "userName": "enric",
                        "path": "/home/enric/Personal",
                    },
                    "startTime": moment_kopia,
                },
                {
                    "id": "snapshot-02",
                    "source": {
                        "host": "asterix",
                        "userName": "enric",
                        "path": "/home/enric/Projectes",
                    },
                    "startTime": moment_kopia,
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
                "darrera_execucio": moment_eines,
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
                            moment_eines,
                        "canvis": True,
                        "errors": [],
                    },
                },
            },
        },
    }


@pytest.fixture
def entorn_pc_real(entorn_simulat, monkeypatch):
    """Executa l'avaluador PC real dins del Supervisor."""

    from lgt_tic_supervisor.evaluators.pc_asterix import (
        avaluar_complet_pc,
    )

    avaluador = Mock(wraps=avaluar_complet_pc)

    monkeypatch.setattr(
        cataleg,
        "avaluar_complet_pc",
        avaluador,
    )

    entorn_simulat["avaluadors"][
        "pc-asterix"
    ] = avaluador

    entorn_simulat["collectors"][
        "pc-asterix"
    ].return_value = dades_pc_integracio()

    return entorn_simulat


def obtenir_payloads_pc(entorn):
    return [
        crida.args[1]
        for crida in entorn[
            "publicar_servei"
        ].call_args_list
        if crida.args[0] == "pc-asterix"
    ]


@pytest.mark.parametrize(
    "parametres,estat",
    [
        ({}, "verd"),
        ({"cpu": 85}, "groc"),
        ({"cpu": 95}, "groc"),
        ({"cpu": 102}, "vermell"),
        ({"cpu": 110}, "vermell"),
        ({"nvme": 62}, "groc"),
        ({"nvme": 75}, "vermell"),
        ({"acpi": 55}, "groc"),
        ({"acpi": 65}, "vermell"),
        ({"kopia_hores": 6.5}, "groc"),
        ({"kopia_hores": 7.5}, "groc"),
        ({"kopia_hores": 9}, "vermell"),
        ({"kopia_hores": 13}, "vermell"),
        ({"eines_hores": 32}, "groc"),
        ({"eines_hores": 40}, "groc"),
        ({"eines_hores": 50}, "vermell"),
        ({"eines_hores": 80}, "vermell"),
    ],
)
def test_integracio_pc_severitats(
    entorn_pc_real,
    parametres,
    estat,
):
    entorn = entorn_pc_real

    dades = dades_pc_integracio(**parametres)
    originals = deepcopy(dades)

    entorn["collectors"][
        "pc-asterix"
    ].return_value = dades

    executar_cicle(entorn)

    for servei in SERVEIS:
        entorn["collectors"][
            servei
        ].assert_called_once()

        entorn["avaluadors"][
            servei
        ].assert_called_once()

    crides = entorn[
        "publicar_servei"
    ].call_args_list

    assert [
        crida.args[0]
        for crida in crides
    ] == list(SERVEIS)

    for crida in crides:
        if crida.args[0] != "pc-asterix":
            assert crida.args[1]["estat"] == "verd"

    payloads = obtenir_payloads_pc(entorn)

    assert len(payloads) == 1

    payload = payloads[0]

    assert payload["estat"] == estat

    assert payload["kopia"] == dades["kopia"]

    assert set(payload) == {
        "estat",
        "incidencies",
        "metriques",
        "informacio",
        "kopia",
        "severitat",
        "qualitat",
        "disponible",
        "incidencies_comunes",
    }

    assert payload["metriques"][
        "incidencies"
    ]["valor"] == len(payload["incidencies"])

    assert payload["metriques"][
        "incidencies"
    ]["estat"] == estat

    if estat == "verd":
        assert payload["incidencies"] == []
    else:
        assert payload["incidencies"]

    assert json.loads(
        json.dumps(
            payload,
            allow_nan=False,
        )
    ) == payload

    assert dades == originals

    validar_estat_global(
        entorn,
        estat_esperat=estat,
    )


@pytest.mark.parametrize(
    "component",
    [
        "temperatures",
        "kopia",
        "eines",
    ],
)
def test_integracio_pc_component_absent(
    entorn_pc_real,
    component,
):
    entorn = entorn_pc_real

    dades = dades_pc_integracio()
    dades.pop(component)

    entorn["collectors"][
        "pc-asterix"
    ].return_value = dades

    executar_cicle(entorn)

    payloads = obtenir_payloads_pc(entorn)

    assert len(payloads) == 1

    payload = payloads[0]

    assert payload["estat"] == "vermell"
    assert payload["incidencies"]

    assert entorn[
        "publicar_servei"
    ].call_count == 6

    if component == "kopia":
        assert payload["kopia"] == {}
        assert payload["informacio"]["kopia"] == {}

    validar_estat_global(
        entorn,
        estat_esperat="vermell",
    )


@pytest.mark.parametrize(
    "valor",
    [
        None,
        "invalid",
        True,
        float("nan"),
        float("inf"),
    ],
)
def test_integracio_pc_temperatura_invalida(
    entorn_pc_real,
    valor,
):
    entorn = entorn_pc_real

    dades = dades_pc_integracio(cpu=valor)

    entorn["collectors"][
        "pc-asterix"
    ].return_value = dades

    executar_cicle(entorn)

    payloads = obtenir_payloads_pc(entorn)

    assert len(payloads) == 1

    payload = payloads[0]

    assert payload["estat"] == "vermell"

    assert payload["metriques"]["cpu_package"] == {
        "valor": None,
        "estat": "vermell",
    }

    assert payload["informacio"][
        "cpu_package_c"
    ] is None

    assert json.loads(
        json.dumps(
            payload,
            allow_nan=False,
        )
    ) == payload

    validar_estat_global(entorn)


def test_integracio_pc_error_adquisicio(
    entorn_pc_real,
):
    entorn = entorn_pc_real

    entorn["collectors"][
        "pc-asterix"
    ].side_effect = RuntimeError(
        "PC Asterix no disponible"
    )

    executar_cicle(entorn)

    entorn["avaluadors"][
        "pc-asterix"
    ].assert_not_called()

    validar_publicacions_serveis(
        entorn,
        [
            servei
            for servei in SERVEIS
            if servei != "pc-asterix"
        ],
    )

    validar_estat_global(entorn)


@pytest.mark.parametrize(
    "parametres,estat_inicial",
    [
        ({"cpu": 95}, "groc"),
        ({"cpu": 110}, "vermell"),
        ({"cpu": None}, "vermell"),
        ({"kopia_hores": 13}, "vermell"),
        ({"eines_hores": 80}, "vermell"),
    ],
)
def test_integracio_pc_recuperacio(
    entorn_pc_real,
    parametres,
    estat_inicial,
):
    entorn = entorn_pc_real

    entorn["collectors"][
        "pc-asterix"
    ].side_effect = [
        dades_pc_integracio(**parametres),
        dades_pc_integracio(),
    ]

    executar_dos_cicles(entorn)

    assert obtenir_estats_globals(entorn) == [
        estat_inicial,
        "verd",
    ]

    payloads = obtenir_payloads_pc(entorn)

    assert len(payloads) == 2

    assert payloads[0]["estat"] == estat_inicial
    assert payloads[1]["estat"] == "verd"
    assert payloads[1]["incidencies"] == []

    for servei in SERVEIS:
        assert entorn["collectors"][
            servei
        ].call_count == 2

        assert entorn["avaluadors"][
            servei
        ].call_count == 2

    assert entorn[
        "publicar_servei"
    ].call_count == 12

    assert entorn[
        "publicar_global"
    ].call_count == 4


def test_integracio_pc_recuperacio_adquisicio(
    entorn_pc_real,
):
    entorn = entorn_pc_real

    entorn["collectors"][
        "pc-asterix"
    ].side_effect = [
        RuntimeError("Error SSH temporal"),
        dades_pc_integracio(),
    ]

    executar_dos_cicles(entorn)

    assert obtenir_estats_globals(entorn) == [
        "vermell",
        "verd",
    ]

    payloads = obtenir_payloads_pc(entorn)

    assert len(payloads) == 1
    assert payloads[0]["estat"] == "verd"
    assert payloads[0]["incidencies"] == []

    assert entorn["avaluadors"][
        "pc-asterix"
    ].call_count == 1

    assert entorn[
        "publicar_servei"
    ].call_count == 11
