"""Proves unitàries de l'adaptador de compatibilitat Docker.

Migrat des de les proves de caracterització legacy (Pas A.2) al nou model comú
(Pas C). Canvis d'expectatives respecte del comportament legacy original:
- Llindars CPU (low=70, medium=80, high=90, critical=95) i memòria
  (low=70, medium=80, high=85, critical=90) convertits als nivells antics
  (NORMAL->verd, LOW/MEDIUM->groc, HIGH/CRITICAL->vermell).
- CPU i memòria absents o invàlides conserven el valor original o None (mai 0),
  amb estat individual 'vermell' i estat global 'groc' (PARTIAL) o 'vermell'
  (INSUFFICIENT).
- Health 'starting' genera incidència groga (LOW) quan health és habilitat.
- En stacks compostos, 'created' passa a ser 'groc' (MEDIUM); estat absent o
  desconegut és dada invàlida ('vermell' individual sense incidència operativa);
  estat anòmal i health anòmal simultanis generen dues incidències independents.
- Dades buides, inventari absent/malformat o totes les regles deshabilitades
  produeixen qualitat INSUFFICIENT/PARTIAL i estat global coherent amb
  to_legacy_evaluation (mai 'verd' artificial).
"""

from copy import deepcopy
from math import isnan
from pathlib import Path

import pytest

import lgt_tic_supervisor.evaluators.docker as docker_mod
from lgt_tic_supervisor.configuration.loader import carregar_config
from lgt_tic_supervisor.evaluation.compatibility import to_legacy_evaluation
from lgt_tic_supervisor.evaluators.docker import (
    avaluar_docker,
    construir_regles_docker,
)


ESTATS_OPERATIUS = (
    "running",
    "created",
    "restarting",
    "paused",
    "removing",
    "exited",
    "dead",
)

ESTATS_VERMELLS = (
    "restarting",
    "paused",
    "removing",
    "exited",
    "dead",
)


@pytest.fixture
def config():
    return {
        "metriques": {
            "cpu": {
                "enabled": True,
                "thresholds": {
                    "low": 70,
                    "medium": 80,
                    "high": 90,
                    "critical": 95,
                },
            },
            "memoria": {
                "enabled": True,
                "thresholds": {
                    "low": 70,
                    "medium": 80,
                    "high": 85,
                    "critical": 90,
                },
            },
            "contenidors": {
                "enabled": True,
            },
            "health": {
                "enabled": True,
            },
            "reinicis": {
                "enabled": True,
            },
        },
    }


def contenidor(
    stack="app",
    estat="running",
    health=None,
    **extres,
):
    dades = {
        "stack": stack,
        "estat": estat,
        "health": health,
    }
    dades.update(extres)
    return dades


_PER_DEFECTE = object()


def dades_docker(
    cpu_pct=10,
    memoria_pct=20,
    contenidors=_PER_DEFECTE,
):
    if contenidors is _PER_DEFECTE:
        contenidors = {}

    return {
        "recursos": {
            "cpu_pct": cpu_pct,
            "memoria_pct": memoria_pct,
        },
        "contenidors": contenidors,
    }


# ============================================================
# RECURSOS
# ============================================================


@pytest.mark.parametrize(
    "cpu_pct, estat_esperat",
    (
        (0, "verd"),
        (69.9, "verd"),
        (70, "groc"),
        (79.9, "groc"),
        (80, "groc"),
        (89.9, "groc"),
        (90, "vermell"),
        (94.9, "vermell"),
        (95, "vermell"),
        (100, "vermell"),
        (150, "vermell"),
    ),
)
def test_llindars_cpu(config, cpu_pct, estat_esperat):
    resultat = avaluar_docker(
        dades_docker(cpu_pct=cpu_pct),
        config,
    )

    assert resultat["estat"] == estat_esperat
    assert resultat["metriques"]["recursos"]["cpu"] == {
        "valor": cpu_pct,
        "unitat": "%",
        "estat": estat_esperat,
    }

    if estat_esperat == "verd":
        assert resultat["incidencies"] == []
    else:
        assert resultat["incidencies"] == [
            {
                "nivell": estat_esperat,
                "missatge": f"CPU Docker {cpu_pct}%",
            },
        ]


@pytest.mark.parametrize(
    "memoria_pct, estat_esperat",
    (
        (0, "verd"),
        (69.9, "verd"),
        (70, "groc"),
        (79.9, "groc"),
        (80, "groc"),
        (84.9, "groc"),
        (85, "vermell"),
        (89.9, "vermell"),
        (90, "vermell"),
        (100, "vermell"),
    ),
)
def test_llindars_memoria(config, memoria_pct, estat_esperat):
    resultat = avaluar_docker(
        dades_docker(memoria_pct=memoria_pct),
        config,
    )

    assert resultat["estat"] == estat_esperat
    assert resultat["metriques"]["recursos"]["memoria"] == {
        "valor": memoria_pct,
        "unitat": "%",
        "estat": estat_esperat,
    }

    if estat_esperat == "verd":
        assert resultat["incidencies"] == []
    else:
        assert resultat["incidencies"] == [
            {
                "nivell": estat_esperat,
                "missatge": f"Memòria Docker {memoria_pct}%",
            },
        ]


@pytest.mark.parametrize(
    "cpu_pct",
    (None, True, False, -1, float("nan"), float("inf"), "50"),
)
def test_cpu_invalida_conserva_valor_sense_zero(config, cpu_pct):
    resultat = avaluar_docker(
        dades_docker(cpu_pct=cpu_pct),
        config,
    )

    cpu = resultat["metriques"]["recursos"]["cpu"]

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert cpu["unitat"] == "%"
    assert cpu["estat"] == "vermell"
    if isinstance(cpu_pct, float) and isnan(cpu_pct):
        assert isnan(cpu["valor"])
    else:
        assert cpu["valor"] == cpu_pct


@pytest.mark.parametrize(
    "memoria_pct",
    (None, True, False, -1, 100.1, float("nan"), float("inf"), "50"),
)
def test_memoria_invalida_conserva_valor_sense_zero(config, memoria_pct):
    resultat = avaluar_docker(
        dades_docker(memoria_pct=memoria_pct),
        config,
    )

    memoria = resultat["metriques"]["recursos"]["memoria"]

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert memoria["unitat"] == "%"
    assert memoria["estat"] == "vermell"
    if isinstance(memoria_pct, float) and isnan(memoria_pct):
        assert isnan(memoria["valor"])
    else:
        assert memoria["valor"] == memoria_pct


# ============================================================
# CONTENIDORS SENSE STACK
# ============================================================


@pytest.mark.parametrize(
    "dades_contenidor",
    (
        {"estat": "running", "health": "healthy"},
        {"estat": "exited", "health": "unhealthy"},
        contenidor(stack="", estat="running", health="healthy"),
        contenidor(stack="", estat="exited", health="unhealthy"),
        contenidor(stack=None, estat="running", health="healthy"),
        contenidor(stack=None, estat="exited", health="unhealthy"),
    ),
)
def test_contenidors_sense_stack(config, dades_contenidor):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={"standalone": dades_contenidor},
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"] == {}


# ============================================================
# STACKS SIMPLES
# ============================================================


@pytest.mark.parametrize("estat", ESTATS_OPERATIUS)
@pytest.mark.parametrize("health", (None, "healthy"))
def test_stack_simple_sense_incidencia_health(config, estat, health):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": contenidor(
                    stack="app",
                    estat=estat,
                    health=health,
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": estat,
        "health": health,
        "unitat": None,
        "estat": "none",
    }


def test_stack_simple_health_absent(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": {"stack": "app", "estat": "running"},
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": "running",
        "health": None,
        "unitat": None,
        "estat": "none",
    }


@pytest.mark.parametrize("estat", ESTATS_OPERATIUS)
def test_stack_simple_starting_amb_health_habilitat(config, estat):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": contenidor(
                    stack="app",
                    estat=estat,
                    health="starting",
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": "Contenidor web de l'stack app starting",
        },
    ]
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": estat,
        "health": "starting",
        "unitat": None,
        "estat": "groc",
    }


@pytest.mark.parametrize("estat", ESTATS_OPERATIUS)
def test_stack_simple_unhealthy_amb_health_habilitat(config, estat):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": contenidor(
                    stack="app",
                    estat=estat,
                    health="unhealthy",
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": "Contenidor web de l'stack app unhealthy",
        },
    ]
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": estat,
        "health": "unhealthy",
        "unitat": None,
        "estat": "vermell",
    }


@pytest.mark.parametrize("estat", ESTATS_OPERATIUS)
@pytest.mark.parametrize("health", ("starting", "unhealthy"))
def test_stack_simple_health_deshabilitat(config, estat, health):
    config["metriques"]["health"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": contenidor(
                    stack="app",
                    estat=estat,
                    health=health,
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": estat,
        "health": health,
        "unitat": None,
        "estat": "none",
    }


def test_stack_simple_health_desconegut(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "web": contenidor(
                    stack="app",
                    estat="running",
                    health="unknown",
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["web"] == {
        "stack": "app",
        "valor": "running",
        "health": "unknown",
        "unitat": None,
        "estat": "vermell",
    }


# ============================================================
# STACKS COMPOSTOS
# ============================================================


def test_stack_compost_normal(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat="running", health=None),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"] == {
        "api": {
            "stack": "app",
            "valor": "running",
            "health": "healthy",
            "unitat": None,
            "estat": "verd",
        },
        "worker": {
            "stack": "app",
            "valor": "running",
            "health": None,
            "unitat": None,
            "estat": "verd",
        },
    }


def test_stack_compost_created_groc(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat="created", health=None),
            },
        ),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": "Contenidor worker de l'stack app en estat created",
        },
    ]
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"
    assert resultat["metriques"]["contenidors"]["worker"]["estat"] == "groc"


@pytest.mark.parametrize("estat", ESTATS_VERMELLS)
def test_stack_compost_contenidor_no_running(config, estat):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat=estat, health=None),
            },
        ),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": f"Contenidor worker de l'stack app en estat {estat}",
        },
    ]
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"
    assert resultat["metriques"]["contenidors"]["worker"]["estat"] == "vermell"


def test_stack_compost_estat_desconegut(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat="unknown", health="healthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"
    assert resultat["metriques"]["contenidors"]["worker"]["estat"] == "vermell"


def test_stack_compost_running_unhealthy_amb_health_habilitat(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "db": contenidor(stack="app", estat="running", health="unhealthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": "Contenidor db de l'stack app unhealthy",
        },
    ]
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"
    assert resultat["metriques"]["contenidors"]["db"]["estat"] == "vermell"


def test_stack_compost_health_deshabilitat(config):
    config["metriques"]["health"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "db": contenidor(stack="app", estat="running", health="unhealthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"
    assert resultat["metriques"]["contenidors"]["db"]["estat"] == "verd"


@pytest.mark.parametrize("estat", ESTATS_VERMELLS)
def test_stack_compost_no_running_i_unhealthy_genera_dues_incidencies(
    config,
    estat,
):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat=estat, health="unhealthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["metriques"]["contenidors"]["worker"]["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": f"Contenidor worker de l'stack app en estat {estat}",
        },
        {
            "nivell": "vermell",
            "missatge": "Contenidor worker de l'stack app unhealthy",
        },
    ]


# ============================================================
# AGREGACIÓ
# ============================================================


def test_agregacio_sense_incidencies(config):
    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=20,
            memoria_pct=35,
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "db": contenidor(stack="app", estat="running", health="healthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []


def test_agregacio_incidencies_grogues(config):
    resultat = avaluar_docker(
        dades_docker(cpu_pct=75, memoria_pct=82),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == [
        {"nivell": "groc", "missatge": "CPU Docker 75%"},
        {"nivell": "groc", "missatge": "Memòria Docker 82%"},
    ]


def test_agregacio_incidencies_vermelles(config):
    resultat = avaluar_docker(
        dades_docker(cpu_pct=96, memoria_pct=92),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {"nivell": "vermell", "missatge": "CPU Docker 96%"},
        {"nivell": "vermell", "missatge": "Memòria Docker 92%"},
    ]


def test_agregacio_combinacio_recursos_i_contenidors(config):
    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=75,
            memoria_pct=92,
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat="exited", health=None),
                "db": contenidor(stack="app", estat="running", health="unhealthy"),
            },
        ),
        config,
    )

    assert resultat["estat"] == "vermell"
    assert resultat["incidencies"] == [
        {"nivell": "groc", "missatge": "CPU Docker 75%"},
        {"nivell": "vermell", "missatge": "Memòria Docker 92%"},
        {
            "nivell": "vermell",
            "missatge": "Contenidor worker de l'stack app en estat exited",
        },
        {
            "nivell": "vermell",
            "missatge": "Contenidor db de l'stack app unhealthy",
        },
    ]


@pytest.mark.parametrize(
    "cpu_pct, memoria_pct, estat_worker, estat_esperat",
    (
        (75, 20, "running", "groc"),
        (20, 82, "running", "groc"),
        (75, 92, "running", "vermell"),
        (96, 82, "running", "vermell"),
        (75, 20, "exited", "vermell"),
    ),
)
def test_agregacio_prevalenca_severitat_maxima(
    config,
    cpu_pct,
    memoria_pct,
    estat_worker,
    estat_esperat,
):
    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=cpu_pct,
            memoria_pct=memoria_pct,
            contenidors={
                "api": contenidor(stack="app", estat="running"),
                "worker": contenidor(stack="app", estat=estat_worker),
            },
        ),
        config,
    )

    assert resultat["estat"] == estat_esperat


# ============================================================
# MÈTRIQUES DESHABILITADES
# ============================================================


def test_metrica_cpu_deshabilitada(config):
    config["metriques"]["cpu"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(cpu_pct=99, memoria_pct=30),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert "cpu" not in resultat["metriques"]["recursos"]
    assert "memoria" in resultat["metriques"]["recursos"]


def test_metrica_memoria_deshabilitada(config):
    config["metriques"]["memoria"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(cpu_pct=30, memoria_pct=99),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert "memoria" not in resultat["metriques"]["recursos"]
    assert "cpu" in resultat["metriques"]["recursos"]


def test_recursos_deshabilitats(config):
    config["metriques"]["cpu"]["enabled"] = False
    config["metriques"]["memoria"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(cpu_pct=99, memoria_pct=99),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert "recursos" not in resultat["metriques"]


def test_contenidors_deshabilitats_no_avalua_health(config):
    config["metriques"]["contenidors"]["enabled"] = False
    config["metriques"]["health"]["enabled"] = True

    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "solo": contenidor(
                    stack="unic",
                    estat="exited",
                    health="unhealthy",
                ),
                "api": contenidor(
                    stack="app",
                    estat="running",
                    health="unhealthy",
                ),
                "worker": contenidor(
                    stack="app",
                    estat="dead",
                    health="unhealthy",
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert "contenidors" not in resultat["metriques"]


def test_totes_metriques_deshabilitades(config):
    config["metriques"]["cpu"]["enabled"] = False
    config["metriques"]["memoria"]["enabled"] = False
    config["metriques"]["contenidors"]["enabled"] = False

    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=99,
            memoria_pct=99,
            contenidors={
                "api": contenidor(
                    stack="app",
                    estat="exited",
                    health="unhealthy",
                ),
            },
        ),
        config,
    )

    assert resultat == {
        "estat": "vermell",
        "incidencies": [],
        "metriques": {},
    }


# ============================================================
# CONTRACTE DE SORTIDA
# ============================================================


def test_contracte_sortida(config):
    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=85,
            memoria_pct=30,
            contenidors={
                "solo": contenidor(
                    stack="unic",
                    estat="exited",
                    health=None,
                ),
                "sense_estat": {
                    "stack": "unic2",
                    "health": "healthy",
                },
                "api": contenidor(
                    stack="web",
                    estat="running",
                    health="healthy",
                ),
                "worker": contenidor(
                    stack="web",
                    estat="exited",
                    health="unhealthy",
                ),
            },
        ),
        config,
    )

    assert set(resultat.keys()) == {"estat", "incidencies", "metriques"}
    assert "docker.containers.inventory" not in resultat["metriques"]

    assert resultat == {
        "estat": "vermell",
        "incidencies": [
            {
                "nivell": "groc",
                "missatge": "CPU Docker 85%",
            },
            {
                "nivell": "vermell",
                "missatge": "Contenidor worker de l'stack web en estat exited",
            },
            {
                "nivell": "vermell",
                "missatge": "Contenidor worker de l'stack web unhealthy",
            },
        ],
        "metriques": {
            "recursos": {
                "cpu": {
                    "valor": 85,
                    "unitat": "%",
                    "estat": "groc",
                },
                "memoria": {
                    "valor": 30,
                    "unitat": "%",
                    "estat": "verd",
                },
            },
            "contenidors": {
                "solo": {
                    "stack": "unic",
                    "valor": "exited",
                    "health": None,
                    "unitat": None,
                    "estat": "none",
                },
                "sense_estat": {
                    "stack": "unic2",
                    "valor": "unknown",
                    "health": "healthy",
                    "unitat": None,
                    "estat": "none",
                },
                "api": {
                    "stack": "web",
                    "valor": "running",
                    "health": "healthy",
                    "unitat": None,
                    "estat": "verd",
                },
                "worker": {
                    "stack": "web",
                    "valor": "exited",
                    "health": "unhealthy",
                    "unitat": None,
                    "estat": "vermell",
                },
            },
        },
    }


def test_contracte_sortida_multiples_instancies_independents(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="web", estat="running", health="healthy"),
                "worker": contenidor(stack="web", estat="created", health="healthy"),
                "db": contenidor(stack="data", estat="running", health="healthy"),
                "cache": contenidor(stack="data", estat="running", health="starting"),
            },
        ),
        config,
    )

    contenidors = resultat["metriques"]["contenidors"]

    assert resultat["estat"] == "groc"
    assert contenidors["api"]["estat"] == "verd"
    assert contenidors["worker"]["estat"] == "groc"
    assert contenidors["db"]["estat"] == "verd"
    assert contenidors["cache"]["estat"] == "groc"
    assert len(resultat["incidencies"]) == 2


# ============================================================
# NOU COMPORTAMENT APROVAT (SUBSTITUEIX LEGACY ANTIC)
# ============================================================


def test_nou_comportament_cpu_absent_sense_zero(config):
    dades = {
        "recursos": {
            "memoria_pct": 25,
        },
        "contenidors": {},
    }

    resultat = avaluar_docker(dades, config)

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["recursos"]["cpu"] == {
        "valor": None,
        "unitat": "%",
        "estat": "vermell",
    }


def test_nou_comportament_memoria_absent_sense_zero(config):
    dades = {
        "recursos": {
            "cpu_pct": 25,
        },
        "contenidors": {},
    }

    resultat = avaluar_docker(dades, config)

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["recursos"]["memoria"] == {
        "valor": None,
        "unitat": "%",
        "estat": "vermell",
    }


def test_nou_comportament_contenidors_absents_parcial(config):
    dades = {
        "recursos": {
            "cpu_pct": 25,
            "memoria_pct": 30,
        },
    }

    resultat = avaluar_docker(dades, config)

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"] == {}


@pytest.mark.parametrize(
    "contenidors",
    (
        None,
        [],
        "corrupt",
        {"": {"stack": "app", "estat": "running"}},
        {"api": "corrupt"},
        {
            "api": {"stack": "app", "estat": "running"},
            "worker": {"stack": 123, "estat": "running"},
        },
    ),
)
def test_nou_comportament_inventari_malformat_sense_registres(
    config,
    contenidors,
):
    resultat = avaluar_docker(
        dades_docker(contenidors=contenidors),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"] == {}


def test_nou_comportament_inventari_malformat_insuficient_sense_recursos(config):
    config["metriques"]["cpu"]["enabled"] = False
    config["metriques"]["memoria"]["enabled"] = False

    resultat = avaluar_docker(
        {"contenidors": "corrupt"},
        config,
    )

    assert resultat == {
        "estat": "vermell",
        "incidencies": [],
        "metriques": {
            "contenidors": {},
        },
    }


@pytest.mark.parametrize(
    "dades",
    ({}, None, [], "invalid"),
)
def test_nou_comportament_dades_buides_o_no_diccionari(config, dades):
    resultat = avaluar_docker(dades, config)

    assert resultat == {
        "estat": "vermell",
        "incidencies": [],
        "metriques": {
            "recursos": {
                "cpu": {
                    "valor": None,
                    "unitat": "%",
                    "estat": "vermell",
                },
                "memoria": {
                    "valor": None,
                    "unitat": "%",
                    "estat": "vermell",
                },
            },
            "contenidors": {},
        },
    }


def test_nou_comportament_health_starting_groc_amb_incidencies(config):
    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "solo": contenidor(
                    stack="unic",
                    estat="running",
                    health="starting",
                ),
                "api": contenidor(
                    stack="app",
                    estat="running",
                    health="starting",
                ),
                "db": contenidor(
                    stack="app",
                    estat="running",
                    health="healthy",
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "groc"
    assert resultat["incidencies"] == [
        {
            "nivell": "groc",
            "missatge": "Contenidor solo de l'stack unic starting",
        },
        {
            "nivell": "groc",
            "missatge": "Contenidor api de l'stack app starting",
        },
    ]
    assert resultat["metriques"]["contenidors"]["solo"]["estat"] == "groc"
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "groc"


@pytest.mark.parametrize("reinicis_enabled", (True, False))
@pytest.mark.parametrize("reinicis", (0, 5, 100))
def test_reinicis_sense_efecte(
    config,
    reinicis_enabled,
    reinicis,
):
    config["metriques"]["reinicis"]["enabled"] = reinicis_enabled

    resultat = avaluar_docker(
        dades_docker(
            contenidors={
                "solo": contenidor(
                    stack="unic",
                    estat="running",
                    health="healthy",
                    reinicis=reinicis,
                ),
                "api": contenidor(
                    stack="app",
                    estat="running",
                    health="healthy",
                    reinicis=reinicis,
                ),
                "db": contenidor(
                    stack="app",
                    estat="running",
                    health="healthy",
                    reinicis=0,
                ),
            },
        ),
        config,
    )

    assert resultat["estat"] == "verd"
    assert resultat["incidencies"] == []
    assert resultat["metriques"]["contenidors"]["solo"]["estat"] == "none"
    assert resultat["metriques"]["contenidors"]["api"]["estat"] == "verd"


# ============================================================
# IMMUTABILITAT I INTEGRACIÓ DE L'ADAPTADOR
# ============================================================


def test_immutabilitat_entrades(config):
    dades = dades_docker(
        cpu_pct=85,
        memoria_pct=92,
        contenidors={
            "solo": contenidor(
                stack="unic",
                estat="running",
                health="unhealthy",
                reinicis=3,
            ),
            "api": contenidor(
                stack="app",
                estat="running",
                health="healthy",
            ),
            "worker": contenidor(
                stack="app",
                estat="exited",
                health="unhealthy",
            ),
            "sense_stack": {
                "estat": "exited",
                "health": "unhealthy",
            },
        },
    )

    config_original = deepcopy(config)
    dades_originals = deepcopy(dades)

    avaluar_docker(dades, config)

    assert config == config_original
    assert dades == dades_originals


def test_adaptador_invoca_model_comu_una_sola_vegada(config, monkeypatch):
    crides = []
    original = docker_mod.avaluar_servei_docker

    def espia(dades, cfg):
        evaluation = original(dades, cfg)
        crides.append(evaluation)
        return evaluation

    monkeypatch.setattr(docker_mod, "avaluar_servei_docker", espia)

    dades = dades_docker(
        cpu_pct=75,
        memoria_pct=92,
        contenidors={
            "api": contenidor(stack="app", estat="running", health="healthy"),
            "worker": contenidor(stack="app", estat="exited", health="unhealthy"),
        },
    )

    resultat = avaluar_docker(dades, config)

    assert len(crides) == 1

    resum_esperat = to_legacy_evaluation(
        crides[0],
        metrics=resultat["metriques"],
    )

    assert resultat["estat"] == resum_esperat["estat"]
    assert resultat["incidencies"] == resum_esperat["incidencies"]


def test_yaml_real_acceptat_per_regles_i_adaptador():
    fitxer = (
        Path(__file__).resolve().parents[1] / "conf" / "serveis" / "docker.yaml"
    )
    config_real = carregar_config(fitxer)

    regles = construir_regles_docker(config_real)

    assert len(regles) == 5

    resultat = avaluar_docker(
        dades_docker(
            cpu_pct=75,
            memoria_pct=82,
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat="created", health=None),
            },
        ),
        config_real,
    )

    assert resultat["estat"] == "groc"
    assert len(resultat["incidencies"]) == 3
