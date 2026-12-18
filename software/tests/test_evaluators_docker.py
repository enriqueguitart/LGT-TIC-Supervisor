"""Proves unitàries del model comú d'avaluació Docker."""

from copy import deepcopy
from math import isnan

import pytest

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    RuleType,
    ServiceEvaluation,
    Severity,
)

from lgt_tic_supervisor.evaluators.docker import (
    METRIC_CONTAINER_HEALTH,
    METRIC_CONTAINER_STATE,
    METRIC_CPU,
    METRIC_INVENTORY,
    METRIC_MEMORY,
    avaluar_servei_docker,
    construir_regles_docker,
)


@pytest.fixture
def config():
    return {
        "servei": "docker",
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
    health="healthy",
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
    cpu_pct=15.0,
    memoria_pct=30.0,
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


def resultats(evaluation):
    return {
        (result.metric, result.instance): result
        for result in evaluation.results
    }


# ============================================================
# REGLES
# ============================================================


def test_regles_docker(config):
    regles = construir_regles_docker(config)

    assert len(regles) == 5

    cpu, memoria, estat, health, inventari = regles

    assert cpu.rule_id == METRIC_CPU
    assert cpu.metric == METRIC_CPU
    assert cpu.instance is None
    assert cpu.rule_type is RuleType.UPPER
    assert cpu.enabled is True
    assert [(t.severity, t.value) for t in cpu.thresholds] == [
        (Severity.LOW, 70),
        (Severity.MEDIUM, 80),
        (Severity.HIGH, 90),
        (Severity.CRITICAL, 95),
    ]

    assert memoria.rule_id == METRIC_MEMORY
    assert memoria.metric == METRIC_MEMORY
    assert memoria.instance is None
    assert memoria.rule_type is RuleType.UPPER
    assert memoria.enabled is True
    assert [(t.severity, t.value) for t in memoria.thresholds] == [
        (Severity.LOW, 70),
        (Severity.MEDIUM, 80),
        (Severity.HIGH, 85),
        (Severity.CRITICAL, 90),
    ]

    assert estat.rule_id == METRIC_CONTAINER_STATE
    assert estat.metric == METRIC_CONTAINER_STATE
    assert estat.instance is None
    assert estat.rule_type is RuleType.DISCRETE
    assert estat.enabled is True
    assert [(d.value, d.severity) for d in estat.discrete_values] == [
        ("running", Severity.NORMAL),
        ("created", Severity.MEDIUM),
        ("restarting", Severity.HIGH),
        ("paused", Severity.HIGH),
        ("removing", Severity.HIGH),
        ("exited", Severity.CRITICAL),
        ("dead", Severity.CRITICAL),
    ]

    assert health.rule_id == METRIC_CONTAINER_HEALTH
    assert health.metric == METRIC_CONTAINER_HEALTH
    assert health.instance is None
    assert health.rule_type is RuleType.DISCRETE
    assert health.enabled is True
    assert [(d.value, d.severity) for d in health.discrete_values] == [
        ("healthy", Severity.NORMAL),
        ("starting", Severity.LOW),
        ("unhealthy", Severity.CRITICAL),
    ]

    assert inventari.rule_id == METRIC_INVENTORY
    assert inventari.metric == METRIC_INVENTORY
    assert inventari.instance is None
    assert inventari.rule_type is RuleType.DISCRETE
    assert inventari.enabled is True
    assert [(d.value, d.severity) for d in inventari.discrete_values] == [
        (True, Severity.NORMAL),
    ]


@pytest.mark.parametrize("cpu_enabled", (True, False))
@pytest.mark.parametrize("memoria_enabled", (True, False))
@pytest.mark.parametrize("contenidors_enabled", (True, False))
@pytest.mark.parametrize("health_enabled", (True, False))
@pytest.mark.parametrize("reinicis_enabled", (True, False))
def test_activacio_regles(
    config,
    cpu_enabled,
    memoria_enabled,
    contenidors_enabled,
    health_enabled,
    reinicis_enabled,
):
    config["metriques"]["cpu"]["enabled"] = cpu_enabled
    config["metriques"]["memoria"]["enabled"] = memoria_enabled
    config["metriques"]["contenidors"]["enabled"] = contenidors_enabled
    config["metriques"]["health"]["enabled"] = health_enabled
    config["metriques"]["reinicis"]["enabled"] = reinicis_enabled

    regles = construir_regles_docker(config)
    per_metrica = {regla.metric: regla for regla in regles}

    assert len(regles) == 5
    assert per_metrica[METRIC_CPU].enabled is cpu_enabled
    assert per_metrica[METRIC_MEMORY].enabled is memoria_enabled
    assert per_metrica[METRIC_CONTAINER_STATE].enabled is contenidors_enabled
    assert per_metrica[METRIC_INVENTORY].enabled is contenidors_enabled
    assert per_metrica[METRIC_CONTAINER_HEALTH].enabled is (
        contenidors_enabled and health_enabled
    )


# ============================================================
# CONFIGURACIÓ INVÀLIDA
# ============================================================


@pytest.mark.parametrize(
    "config_invalida",
    (
        None,
        [],
        "",
        1,
        {},
        {"servei": "vpn", "metriques": {}},
        {"metriques": None},
        {"metriques": []},
        {"metriques": {}},
    ),
)
def test_configuracio_estructura_invalida(config_invalida):
    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config_invalida)


@pytest.mark.parametrize(
    "seccio",
    ("cpu", "memoria", "contenidors", "health", "reinicis"),
)
def test_configuracio_seccio_absent(config, seccio):
    del config["metriques"][seccio]

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


@pytest.mark.parametrize(
    "seccio",
    ("cpu", "memoria", "contenidors", "health", "reinicis"),
)
@pytest.mark.parametrize("valor", (None, [], "", 1, True))
def test_configuracio_seccio_no_diccionari(config, seccio, valor):
    config["metriques"][seccio] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


@pytest.mark.parametrize(
    "seccio",
    ("cpu", "memoria", "contenidors", "health", "reinicis"),
)
@pytest.mark.parametrize("enabled", (None, 0, 1, "true", [], {}))
def test_enabled_invalid(config, seccio, enabled):
    config["metriques"][seccio]["enabled"] = enabled

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


@pytest.mark.parametrize("metrica", ("cpu", "memoria"))
@pytest.mark.parametrize(
    "thresholds",
    (
        None,
        [],
        {},
        {"low": 70, "medium": 80, "high": 90},
        {"low": 70, "medium": 80, "high": 90, "critical": 95, "extra": 99},
        {"avis": 80, "critic": 95},
    ),
)
def test_llindars_estructura_invalida(config, metrica, thresholds):
    config["metriques"][metrica]["thresholds"] = thresholds

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


@pytest.mark.parametrize("metrica", ("cpu", "memoria"))
@pytest.mark.parametrize("nivell", ("low", "medium", "high", "critical"))
@pytest.mark.parametrize(
    "valor",
    (
        None,
        True,
        False,
        "80",
        float("nan"),
        float("inf"),
        float("-inf"),
        -1,
        -0.1,
    ),
)
def test_llindars_valors_invalids(config, metrica, nivell, valor):
    config["metriques"][metrica]["thresholds"][nivell] = valor

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


@pytest.mark.parametrize("metrica", ("cpu", "memoria"))
@pytest.mark.parametrize(
    "thresholds",
    (
        {"low": 70, "medium": 70, "high": 85, "critical": 90},
        {"low": 70, "medium": 80, "high": 80, "critical": 90},
        {"low": 70, "medium": 80, "high": 85, "critical": 85},
        {"low": 80, "medium": 70, "high": 85, "critical": 90},
        {"low": 70, "medium": 85, "high": 80, "critical": 90},
        {"low": 70, "medium": 80, "high": 95, "critical": 90},
    ),
)
def test_llindars_no_creixents(config, metrica, thresholds):
    config["metriques"][metrica]["thresholds"] = thresholds

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


def test_llindars_memoria_superiors_a_100(config):
    config["metriques"]["memoria"]["thresholds"]["critical"] = 100.1

    with pytest.raises(ErrorConfiguracio):
        construir_regles_docker(config)


def test_llindars_cpu_superiors_a_100_admesos(config):
    config["metriques"]["cpu"]["thresholds"] = {
        "low": 70,
        "medium": 100,
        "high": 150,
        "critical": 200,
    }

    regles = construir_regles_docker(config)

    assert regles[0].thresholds[-1].value == 200


# ============================================================
# AVALUACIÓ NORMAL
# ============================================================


def test_avaluacio_normal(config):
    evaluation = avaluar_servei_docker(
        dades_docker(
            cpu_pct=25.5,
            memoria_pct=40.0,
            contenidors={
                "solo": contenidor(
                    stack="unic",
                    estat="running",
                    health=None,
                ),
                "api": contenidor(
                    stack="app",
                    estat="running",
                    health="healthy",
                ),
                "worker": contenidor(
                    stack="app",
                    estat="running",
                    health="healthy",
                ),
            },
        ),
        config,
    )

    assert isinstance(evaluation, ServiceEvaluation)
    assert evaluation.service == "docker"
    assert evaluation.available is True
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()

    items = resultats(evaluation)

    assert items[(METRIC_CPU, None)].value == 25.5
    assert items[(METRIC_CPU, None)].unit == "%"
    assert items[(METRIC_CPU, None)].status is EvaluationStatus.EVALUATED
    assert items[(METRIC_CPU, None)].severity is Severity.NORMAL

    assert items[(METRIC_MEMORY, None)].value == 40.0
    assert items[(METRIC_MEMORY, None)].unit == "%"
    assert items[(METRIC_MEMORY, None)].status is EvaluationStatus.EVALUATED
    assert items[(METRIC_MEMORY, None)].severity is Severity.NORMAL

    assert items[(METRIC_INVENTORY, None)].value is True
    assert items[(METRIC_INVENTORY, None)].status is EvaluationStatus.EVALUATED
    assert items[(METRIC_INVENTORY, None)].severity is Severity.NORMAL

    assert (
        items[(METRIC_CONTAINER_STATE, "solo")].status
        is EvaluationStatus.NOT_APPLICABLE
    )
    assert (
        items[(METRIC_CONTAINER_HEALTH, "solo")].status
        is EvaluationStatus.NOT_APPLICABLE
    )

    for nom in ("api", "worker"):
        assert items[(METRIC_CONTAINER_STATE, nom)].instance == nom
        assert (
            items[(METRIC_CONTAINER_STATE, nom)].status
            is EvaluationStatus.EVALUATED
        )
        assert items[(METRIC_CONTAINER_STATE, nom)].severity is Severity.NORMAL

        assert items[(METRIC_CONTAINER_HEALTH, nom)].instance == nom
        assert (
            items[(METRIC_CONTAINER_HEALTH, nom)].status
            is EvaluationStatus.EVALUATED
        )
        assert items[(METRIC_CONTAINER_HEALTH, nom)].severity is Severity.NORMAL


# ============================================================
# RECURSOS (CPU I MEMÒRIA)
# ============================================================


@pytest.mark.parametrize(
    "cpu_pct, severity_esperada",
    (
        (0, Severity.NORMAL),
        (69.9, Severity.NORMAL),
        (70, Severity.LOW),
        (79.9, Severity.LOW),
        (80, Severity.MEDIUM),
        (89.9, Severity.MEDIUM),
        (90, Severity.HIGH),
        (94.9, Severity.HIGH),
        (95, Severity.CRITICAL),
        (100, Severity.CRITICAL),
        (150, Severity.CRITICAL),
        (240.5, Severity.CRITICAL),
    ),
)
def test_fronteres_llindars_cpu(config, cpu_pct, severity_esperada):
    evaluation = avaluar_servei_docker(
        dades_docker(cpu_pct=cpu_pct),
        config,
    )

    result = resultats(evaluation)[(METRIC_CPU, None)]

    assert result.value == cpu_pct
    assert result.unit == "%"
    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is severity_esperada
    assert evaluation.severity is severity_esperada
    assert evaluation.quality is EvaluationQuality.GOOD

    if severity_esperada is Severity.NORMAL:
        assert evaluation.incidents == ()
    else:
        assert len(evaluation.incidents) == 1
        incident = evaluation.incidents[0]
        assert incident.metric == METRIC_CPU
        assert incident.instance is None
        assert incident.severity is severity_esperada
        assert incident.message == f"CPU Docker {cpu_pct}%"


@pytest.mark.parametrize(
    "memoria_pct, severity_esperada",
    (
        (0, Severity.NORMAL),
        (69.9, Severity.NORMAL),
        (70, Severity.LOW),
        (79.9, Severity.LOW),
        (80, Severity.MEDIUM),
        (84.9, Severity.MEDIUM),
        (85, Severity.HIGH),
        (89.9, Severity.HIGH),
        (90, Severity.CRITICAL),
        (100, Severity.CRITICAL),
    ),
)
def test_fronteres_llindars_memoria(config, memoria_pct, severity_esperada):
    evaluation = avaluar_servei_docker(
        dades_docker(memoria_pct=memoria_pct),
        config,
    )

    result = resultats(evaluation)[(METRIC_MEMORY, None)]

    assert result.value == memoria_pct
    assert result.unit == "%"
    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is severity_esperada
    assert evaluation.severity is severity_esperada
    assert evaluation.quality is EvaluationQuality.GOOD

    if severity_esperada is Severity.NORMAL:
        assert evaluation.incidents == ()
    else:
        assert len(evaluation.incidents) == 1
        incident = evaluation.incidents[0]
        assert incident.metric == METRIC_MEMORY
        assert incident.instance is None
        assert incident.severity is severity_esperada
        assert incident.message == f"Memòria Docker {memoria_pct}%"


@pytest.mark.parametrize(
    "cpu_pct",
    (
        None,
        True,
        False,
        -0.1,
        -10,
        float("nan"),
        float("inf"),
        float("-inf"),
        "50",
        [],
        {},
    ),
)
def test_cpu_absent_o_invalida(config, cpu_pct):
    evaluation = avaluar_servei_docker(
        dades_docker(cpu_pct=cpu_pct),
        config,
    )

    result = resultats(evaluation)[(METRIC_CPU, None)]

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None
    assert result.unit == "%"

    if isinstance(cpu_pct, float) and isnan(cpu_pct):
        assert isnan(result.value)
    else:
        assert result.value == cpu_pct

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "memoria_pct",
    (
        None,
        True,
        False,
        -0.1,
        100.1,
        150,
        float("nan"),
        float("inf"),
        float("-inf"),
        "50",
        [],
        {},
    ),
)
def test_memoria_absent_o_invalida(config, memoria_pct):
    evaluation = avaluar_servei_docker(
        dades_docker(memoria_pct=memoria_pct),
        config,
    )

    result = resultats(evaluation)[(METRIC_MEMORY, None)]

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None
    assert result.unit == "%"

    if isinstance(memoria_pct, float) and isnan(memoria_pct):
        assert isnan(result.value)
    else:
        assert result.value == memoria_pct

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


# ============================================================
# INVENTARI I CONTENIDORS SENSE STACK
# ============================================================


def test_inventari_buit_valid(config):
    evaluation = avaluar_servei_docker(
        dades_docker(contenidors={}),
        config,
    )

    inventari = resultats(evaluation)[(METRIC_INVENTORY, None)]

    assert inventari.value is True
    assert inventari.status is EvaluationStatus.EVALUATED
    assert inventari.severity is Severity.NORMAL
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


def test_inventari_absent(config):
    evaluation = avaluar_servei_docker(
        {"recursos": {"cpu_pct": 10, "memoria_pct": 20}},
        config,
    )

    items = resultats(evaluation)

    assert items[(METRIC_INVENTORY, None)].status is EvaluationStatus.INVALID_DATA
    assert items[(METRIC_INVENTORY, None)].severity is None
    assert len(evaluation.results) == 3
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "contenidors",
    (
        None,
        [],
        "contenidors",
        123,
        True,
        {"": {"stack": "app", "estat": "running"}},
        {"   ": {"stack": "app", "estat": "running"}},
        {123: {"stack": "app", "estat": "running"}},
        {"api": None},
        {"api": "corrupt"},
        {"api": []},
        {"api": {"stack": 123, "estat": "running"}},
        {"api": {"stack": True, "estat": "running"}},
        {
            "api": {"stack": "app", "estat": "running", "health": "healthy"},
            "worker": "corrupt",
        },
        {
            "api": {"stack": "app", "estat": "running", "health": "healthy"},
            "worker": {"stack": ["app"], "estat": "running"},
        },
    ),
)
def test_inventari_malformat(config, contenidors):
    evaluation = avaluar_servei_docker(
        dades_docker(contenidors=contenidors),
        config,
    )

    items = resultats(evaluation)

    assert items[(METRIC_INVENTORY, None)].status is EvaluationStatus.INVALID_DATA
    assert items[(METRIC_INVENTORY, None)].severity is None
    assert not any(
        result.metric in (METRIC_CONTAINER_STATE, METRIC_CONTAINER_HEALTH)
        for result in evaluation.results
    )
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "dades_contenidor",
    (
        {"estat": "running", "health": "healthy"},
        {"estat": "exited", "health": "unhealthy"},
        contenidor(stack="", estat="exited", health="unhealthy"),
        contenidor(stack="   ", estat="exited", health="unhealthy"),
        contenidor(stack=None, estat="exited", health="unhealthy"),
    ),
)
def test_contenidors_sense_stack_ignorats(config, dades_contenidor):
    evaluation = avaluar_servei_docker(
        dades_docker(contenidors={"standalone": dades_contenidor}),
        config,
    )

    items = resultats(evaluation)

    assert items[(METRIC_INVENTORY, None)].value is True
    assert items[(METRIC_INVENTORY, None)].status is EvaluationStatus.EVALUATED
    assert items[(METRIC_INVENTORY, None)].severity is Severity.NORMAL
    assert len(evaluation.results) == 3
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


# ============================================================
# STACKS SIMPLES I COMPOSTOS (ESTATS I HEALTH)
# ============================================================


@pytest.mark.parametrize(
    "estat",
    ("running", "created", "restarting", "paused", "removing", "exited", "dead"),
)
def test_stack_simple_estat_no_aplicable(config, estat):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "web": contenidor(stack="app", estat=estat, health="healthy"),
            },
        ),
        config,
    )

    items = resultats(evaluation)
    resultat_estat = items[(METRIC_CONTAINER_STATE, "web")]

    assert resultat_estat.value == estat
    assert resultat_estat.instance == "web"
    assert resultat_estat.status is EvaluationStatus.NOT_APPLICABLE
    assert resultat_estat.severity is None
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "health, severity_esperada, missatge_esperat",
    (
        ("healthy", Severity.NORMAL, None),
        ("starting", Severity.LOW, "Contenidor web de l'stack app starting"),
        ("unhealthy", Severity.CRITICAL, "Contenidor web de l'stack app unhealthy"),
    ),
)
def test_stack_simple_health(
    config,
    health,
    severity_esperada,
    missatge_esperat,
):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "web": contenidor(stack="app", estat="exited", health=health),
            },
        ),
        config,
    )

    items = resultats(evaluation)
    resultat_health = items[(METRIC_CONTAINER_HEALTH, "web")]

    assert resultat_health.value == health
    assert resultat_health.instance == "web"
    assert resultat_health.status is EvaluationStatus.EVALUATED
    assert resultat_health.severity is severity_esperada
    assert evaluation.severity is severity_esperada
    assert evaluation.quality is EvaluationQuality.GOOD

    if missatge_esperat is None:
        assert evaluation.incidents == ()
    else:
        assert len(evaluation.incidents) == 1
        incident = evaluation.incidents[0]
        assert incident.metric == METRIC_CONTAINER_HEALTH
        assert incident.instance == "web"
        assert incident.severity is severity_esperada
        assert incident.message == missatge_esperat


@pytest.mark.parametrize(
    "estat, severity_esperada",
    (
        ("running", Severity.NORMAL),
        ("created", Severity.MEDIUM),
        ("restarting", Severity.HIGH),
        ("paused", Severity.HIGH),
        ("removing", Severity.HIGH),
        ("exited", Severity.CRITICAL),
        ("dead", Severity.CRITICAL),
    ),
)
def test_stack_compost_tots_els_estats(config, estat, severity_esperada):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat=estat, health="healthy"),
            },
        ),
        config,
    )

    items = resultats(evaluation)
    resultat_worker = items[(METRIC_CONTAINER_STATE, "worker")]

    assert resultat_worker.value == estat
    assert resultat_worker.instance == "worker"
    assert resultat_worker.status is EvaluationStatus.EVALUATED
    assert resultat_worker.severity is severity_esperada
    assert evaluation.severity is severity_esperada
    assert evaluation.quality is EvaluationQuality.GOOD

    if severity_esperada is Severity.NORMAL:
        assert evaluation.incidents == ()
    else:
        assert len(evaluation.incidents) == 1
        incident = evaluation.incidents[0]
        assert incident.metric == METRIC_CONTAINER_STATE
        assert incident.instance == "worker"
        assert incident.severity is severity_esperada
        assert incident.message == (
            f"Contenidor worker de l'stack app en estat {estat}"
        )


@pytest.mark.parametrize(
    "estat",
    (None, "", "unknown", 123, True, [], {}),
)
def test_stack_compost_estat_absent_o_desconegut(config, estat):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(stack="app", estat=estat, health="healthy"),
            },
        ),
        config,
    )

    resultat_worker = resultats(evaluation)[(METRIC_CONTAINER_STATE, "worker")]

    assert resultat_worker.status is EvaluationStatus.INVALID_DATA
    assert resultat_worker.severity is None
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "contenidor_dades",
    (
        {"stack": "unic", "estat": "running"},
        {"stack": "unic", "estat": "running", "health": None},
        {"stack": "app", "estat": "running"},
        {"stack": "app", "estat": "running", "health": None},
    ),
)
def test_health_absent_o_none_sense_healthcheck(config, contenidor_dades):
    contenidors = {"web": contenidor_dades}
    if contenidor_dades["stack"] == "app":
        contenidors["api"] = contenidor(
            stack="app",
            estat="running",
            health="healthy",
        )

    evaluation = avaluar_servei_docker(
        dades_docker(contenidors=contenidors),
        config,
    )

    resultat_health = resultats(evaluation)[(METRIC_CONTAINER_HEALTH, "web")]

    assert resultat_health.value is None
    assert resultat_health.instance == "web"
    assert resultat_health.status is EvaluationStatus.NOT_APPLICABLE
    assert resultat_health.severity is None
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "health",
    ("", "unknown", "ok", 1, True, [], {}),
)
def test_health_desconegut_invalid_data(config, health):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "web": contenidor(stack="app", estat="running", health=health),
            },
        ),
        config,
    )

    resultat_health = resultats(evaluation)[(METRIC_CONTAINER_HEALTH, "web")]

    assert resultat_health.status is EvaluationStatus.INVALID_DATA
    assert resultat_health.severity is None
    assert resultat_health.instance == "web"
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


def test_instancies_independents(config):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="web", estat="running", health="healthy"),
                "worker": contenidor(stack="web", estat="paused", health="healthy"),
                "db": contenidor(stack="data", estat="running", health="healthy"),
                "cache": contenidor(stack="data", estat="running", health="starting"),
            },
        ),
        config,
    )

    items = resultats(evaluation)

    assert items[(METRIC_CONTAINER_STATE, "api")].severity is Severity.NORMAL
    assert items[(METRIC_CONTAINER_STATE, "worker")].severity is Severity.HIGH
    assert items[(METRIC_CONTAINER_STATE, "db")].severity is Severity.NORMAL
    assert items[(METRIC_CONTAINER_HEALTH, "cache")].severity is Severity.LOW

    assert evaluation.severity is Severity.HIGH
    assert evaluation.quality is EvaluationQuality.GOOD
    assert len(evaluation.incidents) == 2
    assert {(i.metric, i.instance, i.severity) for i in evaluation.incidents} == {
        (METRIC_CONTAINER_STATE, "worker", Severity.HIGH),
        (METRIC_CONTAINER_HEALTH, "cache", Severity.LOW),
    }


def test_dues_incidencies_simultanies_estat_i_health(config):
    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(stack="app", estat="running", health="healthy"),
                "worker": contenidor(
                    stack="app",
                    estat="exited",
                    health="unhealthy",
                ),
            },
        ),
        config,
    )

    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert len(evaluation.incidents) == 2

    inc_estat, inc_health = evaluation.incidents

    assert inc_estat.metric == METRIC_CONTAINER_STATE
    assert inc_estat.instance == "worker"
    assert inc_estat.severity is Severity.CRITICAL
    assert inc_estat.message == "Contenidor worker de l'stack app en estat exited"

    assert inc_health.metric == METRIC_CONTAINER_HEALTH
    assert inc_health.instance == "worker"
    assert inc_health.severity is Severity.CRITICAL
    assert inc_health.message == "Contenidor worker de l'stack app unhealthy"


# ============================================================
# QUALITAT, DISPONIBILITAT I REGLES DESHABILITADES
# ============================================================


def test_qualitat_parcial_amb_anomalia_critica(config):
    evaluation = avaluar_servei_docker(
        dades_docker(cpu_pct=96, memoria_pct=None),
        config,
    )

    assert evaluation.available is True
    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert len(evaluation.incidents) == 1
    assert evaluation.incidents[0].metric == METRIC_CPU


def test_qualitat_insuficient(config):
    evaluation = avaluar_servei_docker(
        {"recursos": {"cpu_pct": None, "memoria_pct": None}},
        config,
    )

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "dades",
    (None, {}, [], "", 0, False),
)
def test_servei_no_disponible(config, dades):
    evaluation = avaluar_servei_docker(dades, config)

    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "dades",
    (
        {"origen": "docker"},
        {"recursos": None, "contenidors": None},
        {"recursos": [], "contenidors": []},
    ),
)
def test_estructura_dades_invalida_disponible(config, dades):
    evaluation = avaluar_servei_docker(dades, config)

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "seccio, metric_id",
    (
        ("cpu", METRIC_CPU),
        ("memoria", METRIC_MEMORY),
    ),
)
def test_recurs_deshabilitat_no_penalitza_qualitat(config, seccio, metric_id):
    config["metriques"][seccio]["enabled"] = False

    dades = (
        dades_docker(cpu_pct=None, memoria_pct=20)
        if seccio == "cpu"
        else dades_docker(cpu_pct=15, memoria_pct=None)
    )

    evaluation = avaluar_servei_docker(dades, config)

    result = resultats(evaluation)[(metric_id, None)]

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


def test_contenidors_deshabilitats_no_avalua_contenidors(config):
    config["metriques"]["contenidors"]["enabled"] = False
    config["metriques"]["health"]["enabled"] = True

    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(
                    stack="app",
                    estat="exited",
                    health="unhealthy",
                ),
                "worker": "corrupt",
            },
        ),
        config,
    )

    items = resultats(evaluation)

    assert items[(METRIC_INVENTORY, None)].status is EvaluationStatus.NO_RULE
    assert not any(
        result.metric in (METRIC_CONTAINER_STATE, METRIC_CONTAINER_HEALTH)
        for result in evaluation.results
    )
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


def test_health_deshabilitat_no_penalitza_qualitat(config):
    config["metriques"]["health"]["enabled"] = False

    evaluation = avaluar_servei_docker(
        dades_docker(
            contenidors={
                "api": contenidor(
                    stack="app",
                    estat="running",
                    health="unhealthy",
                ),
                "worker": contenidor(
                    stack="app",
                    estat="running",
                    health="unknown",
                ),
            },
        ),
        config,
    )

    items = resultats(evaluation)

    for nom in ("api", "worker"):
        assert (
            items[(METRIC_CONTAINER_HEALTH, nom)].status
            is EvaluationStatus.NO_RULE
        )
        assert items[(METRIC_CONTAINER_HEALTH, nom)].severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


def test_totes_regles_deshabilitades(config):
    config["metriques"]["cpu"]["enabled"] = False
    config["metriques"]["memoria"]["enabled"] = False
    config["metriques"]["contenidors"]["enabled"] = False

    evaluation = avaluar_servei_docker(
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

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()
    assert all(
        result.status is EvaluationStatus.NO_RULE
        for result in evaluation.results
    )


# ============================================================
# IMMUTABILITAT
# ============================================================


def test_immutabilitat_entrades(config):
    dades = dades_docker(
        cpu_pct=96,
        memoria_pct=88,
        contenidors={
            "solo": contenidor(
                stack="unic",
                estat="running",
                health="starting",
                reinicis=2,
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

    construir_regles_docker(config)
    avaluar_servei_docker(dades, config)

    assert config == config_original
    assert dades == dades_originals
