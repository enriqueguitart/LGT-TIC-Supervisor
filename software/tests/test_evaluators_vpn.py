"""Proves unitàries del model comú d'avaluació VPN."""

from copy import deepcopy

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

from lgt_tic_supervisor.evaluators.vpn import (
    METRIC_HEALTH,
    METRIC_ACTIVE,
    METRIC_INACTIVE,
    METRIC_VERSION,
    construir_regles_vpn,
    avaluar_servei_vpn,
    avaluar_vpn,
)


@pytest.fixture
def config():
    return {
        "servei": "vpn",
        "metriques": {
            "headscale": {
                "enabled": True,
            },
            "nodes": {
                "enabled": True,
                "minim_actius": 1,
            },
        },
    }


def dades_vpn(
    health="pass",
    actius=2,
    inactius=3,
    versio="0.28.0",
):
    return {
        "headscale": {
            "health": health,
            "versio": versio,
        },
        "nodes": {
            "actius": actius,
            "no_actius": inactius,
        },
    }


def resultats(evaluation):
    return {result.metric: result for result in evaluation.results}


# ============================================================
# REGLES
# ============================================================


def test_regles_vpn(config):
    regles = construir_regles_vpn(config)

    assert len(regles) == 2

    health, nodes = regles

    assert health.rule_id == METRIC_HEALTH
    assert health.metric == METRIC_HEALTH
    assert health.rule_type is RuleType.DISCRETE
    assert health.enabled is True

    assert len(health.discrete_values) == 2

    assert health.discrete_values[0].value == "pass"
    assert health.discrete_values[0].severity is Severity.NORMAL

    assert health.discrete_values[1].value == "fail"
    assert health.discrete_values[1].severity is Severity.CRITICAL

    assert nodes.rule_id == METRIC_ACTIVE
    assert nodes.metric == METRIC_ACTIVE
    assert nodes.rule_type is RuleType.LOWER
    assert nodes.enabled is True

    assert len(nodes.thresholds) == 1
    assert nodes.thresholds[0].value == 0
    assert nodes.thresholds[0].severity is Severity.CRITICAL


@pytest.mark.parametrize(
    "minim",
    (0, 1, 2, 3, 5, 10),
)
def test_llindar_nodes(config, minim):
    config["metriques"]["nodes"]["minim_actius"] = minim

    evaluation = avaluar_servei_vpn(
        dades_vpn(actius=minim - 1),
        config,
    )

    result = resultats(evaluation)[METRIC_ACTIVE]

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is Severity.CRITICAL
    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.BAD

    assert len(evaluation.incidents) == 1

    incident = evaluation.incidents[0]

    assert incident.metric == METRIC_ACTIVE
    assert incident.severity is Severity.CRITICAL
    assert incident.message == (f"VPN sense prou nodes actius ({minim - 1}/{minim})")


def test_immutabilitat_entrades(config):
    dades = dades_vpn()

    config_original = deepcopy(config)
    dades_originals = deepcopy(dades)

    avaluar_servei_vpn(dades, config)

    assert config == config_original
    assert dades == dades_originals

    assert len(health.discrete_values) == 1
    assert health.discrete_values[0].value == "pass"
    assert health.discrete_values[0].severity is Severity.NORMAL

    assert nodes.rule_id == METRIC_ACTIVE
    assert nodes.metric == METRIC_ACTIVE
    assert nodes.rule_type is RuleType.LOWER
    assert nodes.enabled is True

    assert len(nodes.thresholds) == 1
    assert nodes.thresholds[0].value == 0
    assert nodes.thresholds[0].severity is Severity.CRITICAL


@pytest.mark.parametrize(
    "minim",
    (0, 1, 2, 3, 5, 10),
)
def test_llindar_nodes(config, minim):
    config["metriques"]["nodes"]["minim_actius"] = minim

    regles = construir_regles_vpn(config)

    assert regles[1].thresholds[0].value == minim - 1


def test_llindar_nodes_per_defecte(config):
    del config["metriques"]["nodes"]["minim_actius"]

    regles = construir_regles_vpn(config)

    assert regles[1].thresholds[0].value == 0


@pytest.mark.parametrize(
    "health, nodes",
    (
        (True, True),
        (True, False),
        (False, True),
        (False, False),
    ),
)
def test_activacio_regles(config, health, nodes):
    config["metriques"]["headscale"]["enabled"] = health
    config["metriques"]["nodes"]["enabled"] = nodes

    regles = construir_regles_vpn(config)

    assert regles[0].enabled is health
    assert regles[1].enabled is nodes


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
        {"metriques": None},
        {"metriques": []},
        {"metriques": {}},
        {"metriques": {"headscale": {}}},
    ),
)
def test_configuracio_invalida(config_invalida):
    with pytest.raises(ErrorConfiguracio):
        construir_regles_vpn(config_invalida)


@pytest.mark.parametrize(
    "metrica",
    ("headscale", "nodes"),
)
@pytest.mark.parametrize(
    "enabled",
    (None, 0, 1, "true", [], {}),
)
def test_enabled_invalid(config, metrica, enabled):
    config["metriques"][metrica]["enabled"] = enabled

    with pytest.raises(ErrorConfiguracio):
        construir_regles_vpn(config)


@pytest.mark.parametrize(
    "minim",
    (-1, -10, True, False, 1.5, "1", None, [], {}),
)
def test_minim_nodes_invalid(config, minim):
    config["metriques"]["nodes"]["minim_actius"] = minim

    with pytest.raises(ErrorConfiguracio):
        construir_regles_vpn(config)


# ============================================================
# AVALUACIÓ NORMAL
# ============================================================


def test_avaluacio_normal(config):
    dades = dades_vpn()

    evaluation = avaluar_servei_vpn(dades, config)

    assert isinstance(evaluation, ServiceEvaluation)
    assert evaluation.service == "vpn"
    assert evaluation.available is True
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()

    assert len(evaluation.results) == 4

    items = resultats(evaluation)

    assert items[METRIC_HEALTH].value == "pass"
    assert items[METRIC_ACTIVE].value == 2
    assert items[METRIC_INACTIVE].value == 3
    assert items[METRIC_VERSION].value == "0.28.0"

    for metric in (METRIC_HEALTH, METRIC_ACTIVE):
        assert items[metric].status is EvaluationStatus.EVALUATED
        assert items[metric].severity is Severity.NORMAL

    for metric in (METRIC_INACTIVE, METRIC_VERSION):
        assert items[metric].status is EvaluationStatus.NO_RULE
        assert items[metric].severity is None


# ============================================================
# HEADSCALE
# ============================================================


@pytest.mark.parametrize(
    "health",
    (None, "", "unknown", True, 1, [], {}),
)
def test_health_invalid(config, health):
    evaluation = avaluar_servei_vpn(
        dades_vpn(health=health),
        config,
    )

    result = resultats(evaluation)[METRIC_HEALTH]

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


# ============================================================
# NODES ACTIUS
# ============================================================


@pytest.mark.parametrize(
    "minim, actius, severity",
    (
        (0, 0, Severity.NORMAL),
        (0, 1, Severity.NORMAL),
        (1, 0, Severity.CRITICAL),
        (1, 1, Severity.NORMAL),
        (1, 2, Severity.NORMAL),
        (3, 0, Severity.CRITICAL),
        (3, 2, Severity.CRITICAL),
        (3, 3, Severity.NORMAL),
        (3, 4, Severity.NORMAL),
    ),
)
def test_avaluacio_llindar_nodes(
    config,
    minim,
    actius,
    severity,
):
    config["metriques"]["nodes"]["minim_actius"] = minim

    evaluation = avaluar_servei_vpn(
        dades_vpn(actius=actius),
        config,
    )

    result = resultats(evaluation)[METRIC_ACTIVE]

    assert result.status is EvaluationStatus.EVALUATED
    assert result.severity is severity
    assert evaluation.severity is severity
    assert evaluation.quality is EvaluationQuality.GOOD

    if severity is Severity.CRITICAL:
        assert len(evaluation.incidents) == 1

        incident = evaluation.incidents[0]

        assert incident.metric == METRIC_ACTIVE
        assert incident.severity is Severity.CRITICAL
        assert incident.message == (f"VPN sense prou nodes actius ({actius}/{minim})")
    else:
        assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "actius",
    (
        None,
        -1,
        True,
        False,
        1.5,
        float("nan"),
        float("inf"),
        "0",
        "2",
        [],
        {},
    ),
)
def test_recompte_invalid(config, actius):
    evaluation = avaluar_servei_vpn(
        dades_vpn(actius=actius),
        config,
    )

    result = resultats(evaluation)[METRIC_ACTIVE]

    assert result.status is EvaluationStatus.INVALID_DATA
    assert result.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.PARTIAL
    assert evaluation.incidents == ()


# ============================================================
# QUALITAT I DISPONIBILITAT
# ============================================================


def test_critical_qualitat_parcial(config):
    evaluation = avaluar_servei_vpn(
        dades_vpn(health=None, actius=0),
        config,
    )

    assert evaluation.available is True
    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.PARTIAL

    assert len(evaluation.incidents) == 1
    assert evaluation.incidents[0].metric == METRIC_ACTIVE


def test_qualitat_insuficient(config):
    evaluation = avaluar_servei_vpn(
        dades_vpn(health=None, actius=None),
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
    evaluation = avaluar_servei_vpn(dades, config)

    assert evaluation.available is False
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()


@pytest.mark.parametrize(
    "dades",
    (
        {"headscale": None, "nodes": None},
        {"headscale": [], "nodes": []},
        {"headscale": {}, "nodes": {}},
        {"origen": "vpn"},
    ),
)
def test_estructura_dades_invalida(config, dades):
    evaluation = avaluar_servei_vpn(dades, config)

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()


# ============================================================
# REGLES DESACTIVADES
# ============================================================


@pytest.mark.parametrize(
    "metrica, identifier",
    (
        ("headscale", METRIC_HEALTH),
        ("nodes", METRIC_ACTIVE),
    ),
)
def test_regla_desactivada(config, metrica, identifier):
    config["metriques"][metrica]["enabled"] = False

    evaluation = avaluar_servei_vpn(
        dades_vpn(),
        config,
    )

    result = resultats(evaluation)[identifier]

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD


def test_totes_regles_desactivades(config):
    config["metriques"]["headscale"]["enabled"] = False
    config["metriques"]["nodes"]["enabled"] = False

    evaluation = avaluar_servei_vpn(
        dades_vpn(),
        config,
    )

    assert evaluation.available is True
    assert evaluation.severity is None
    assert evaluation.quality is EvaluationQuality.INSUFFICIENT
    assert evaluation.incidents == ()

    assert all(
        result.status is EvaluationStatus.NO_RULE for result in evaluation.results
    )


# ============================================================
# MÈTRIQUES INFORMATIVES
# ============================================================


def test_metriques_informatives_absents(config):
    evaluation = avaluar_servei_vpn(
        dades_vpn(inactius=None, versio=None),
        config,
    )

    items = resultats(evaluation)

    for metric in (METRIC_INACTIVE, METRIC_VERSION):
        assert items[metric].value is None
        assert items[metric].status is EvaluationStatus.NO_RULE
        assert items[metric].severity is None

    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD


# ============================================================
# COMPATIBILITAT TEMPORAL
# ============================================================


@pytest.mark.parametrize(
    "metrica",
    ("headscale", "nodes"),
)
def test_legacy_regla_desactivada(config, metrica):
    config["metriques"][metrica]["enabled"] = False

    result = avaluar_vpn(dades_vpn(), config)

    assert result["estat"] == "verd"
    assert metrica not in result["metriques"]
    assert result["incidencies"] == []


def test_legacy_totes_regles_desactivades(config):
    config["metriques"]["headscale"]["enabled"] = False
    config["metriques"]["nodes"]["enabled"] = False

    result = avaluar_vpn(dades_vpn(), config)

    assert result == {
        "estat": "vermell",
        "incidencies": [],
        "metriques": {
            "estat": {
                "valor": "vermell",
                "unitat": None,
                "estat": "vermell",
            },
        },
    }


def test_immutabilitat_entrades(config):
    dades = dades_vpn()

    config_original = deepcopy(config)
    dades_originals = deepcopy(dades)

    avaluar_servei_vpn(dades, config)
    avaluar_vpn(dades, config)

    assert config == config_original
    assert dades == dades_originals


# ============================================================
# FALLADA DE SALUT CONFIRMADA
# ============================================================


@pytest.mark.parametrize(
    "actius, qualitat, nombre_incidencies",
    (
        (3, EvaluationQuality.GOOD, 1),
        (0, EvaluationQuality.GOOD, 2),
        (None, EvaluationQuality.PARTIAL, 1),
        (-1, EvaluationQuality.PARTIAL, 1),
    ),
)
def test_health_fail(
    config,
    actius,
    qualitat,
    nombre_incidencies,
):
    evaluation = avaluar_servei_vpn(
        dades_vpn(
            health="fail",
            actius=actius,
        ),
        config,
    )

    items = resultats(evaluation)

    health = items[METRIC_HEALTH]

    assert health.value == "fail"
    assert health.status is EvaluationStatus.EVALUATED
    assert health.severity is Severity.CRITICAL

    assert evaluation.available is True
    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is qualitat

    assert len(evaluation.incidents) == nombre_incidencies

    incident = evaluation.incidents[0]

    assert incident.metric == METRIC_HEALTH
    assert incident.severity is Severity.CRITICAL
    assert incident.message == "Headscale no està saludable"

    if actius == 0:
        incident_nodes = evaluation.incidents[1]

        assert incident_nodes.metric == METRIC_ACTIVE
        assert incident_nodes.severity is Severity.CRITICAL
        assert incident_nodes.message == ("VPN sense prou nodes actius (0/1)")

    elif actius is None or actius == -1:
        assert items[METRIC_ACTIVE].status is EvaluationStatus.INVALID_DATA
        assert items[METRIC_ACTIVE].severity is None


def test_health_fail_regla_desactivada(config):
    config["metriques"]["headscale"]["enabled"] = False

    evaluation = avaluar_servei_vpn(
        dades_vpn(health="fail", actius=3),
        config,
    )

    result = resultats(evaluation)[METRIC_HEALTH]

    assert result.status is EvaluationStatus.NO_RULE
    assert result.severity is None

    assert evaluation.available is True
    assert evaluation.severity is Severity.NORMAL
    assert evaluation.quality is EvaluationQuality.GOOD
    assert evaluation.incidents == ()


def test_health_fail_sense_dades_complementaries(config):
    evaluation = avaluar_servei_vpn(
        dades_vpn(
            health="fail",
            actius=None,
            inactius=None,
            versio=None,
        ),
        config,
    )

    items = resultats(evaluation)

    assert evaluation.available is True
    assert evaluation.severity is Severity.CRITICAL
    assert evaluation.quality is EvaluationQuality.PARTIAL

    assert len(evaluation.incidents) == 1
    assert evaluation.incidents[0].metric == METRIC_HEALTH

    assert items[METRIC_ACTIVE].value is None
    assert items[METRIC_ACTIVE].status is EvaluationStatus.INVALID_DATA

    for metric in (METRIC_INACTIVE, METRIC_VERSION):
        assert items[metric].value is None
        assert items[metric].status is EvaluationStatus.NO_RULE
        assert items[metric].severity is None


# ============================================================
# COMPATIBILITAT AMB FALLADA DE SALUT
# ============================================================


@pytest.mark.parametrize(
    "actius, inactius, versio",
    (
        (3, 6, "0.28.0"),
        (None, None, None),
    ),
)
def test_legacy_health_fail(
    config,
    actius,
    inactius,
    versio,
):
    resultat = avaluar_vpn(
        dades_vpn(
            health="fail",
            actius=actius,
            inactius=inactius,
            versio=versio,
        ),
        config,
    )

    assert resultat == {
        "estat": "vermell",
        "incidencies": [
            {
                "nivell": "vermell",
                "missatge": "Headscale no està saludable",
            },
        ],
        "metriques": {
            "headscale": {
                "valor": "fail",
                "unitat": None,
                "estat": "vermell",
                "versio": versio,
            },
            "nodes": {
                "actius": {
                    "valor": actius,
                    "unitat": None,
                    "estat": ("vermell" if actius is None else "verd"),
                },
                "no_actius": {
                    "valor": inactius,
                    "unitat": None,
                    "estat": "none",
                },
            },
            "estat": {
                "valor": "vermell",
                "unitat": None,
                "estat": "vermell",
            },
        },
    }


def test_legacy_health_fail_i_nodes_insuficients(config):
    resultat = avaluar_vpn(
        dades_vpn(health="fail", actius=0),
        config,
    )

    assert resultat["estat"] == "vermell"

    assert resultat["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": "Headscale no està saludable",
        },
        {
            "nivell": "vermell",
            "missatge": "VPN sense prou nodes actius (0/1)",
        },
    ]

    assert resultat["metriques"]["headscale"]["estat"] == "vermell"

    assert resultat["metriques"]["nodes"]["actius"]["estat"] == "vermell"
