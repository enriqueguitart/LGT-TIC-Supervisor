"""Proves d'integració del collector VPN."""

from io import BytesIO
from urllib.error import HTTPError, URLError

from unittest.mock import Mock, call

import pytest

from lgt_tic_supervisor.collectors import vpn

from lgt_tic_supervisor.configuration.connections import (
    ConfiguracioHeadscale,
)

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)


@pytest.fixture
def entorn(monkeypatch):
    config = ConfiguracioHeadscale(
        url="https://headscale.example",
        api_key="secret",
    )

    obtenir_config = Mock(return_value=config)

    health = Mock(return_value={"status": "pass"})

    api = Mock(
        side_effect=[
            {"version": "0.28.0"},
            {
                "nodes": [
                    {"online": True},
                    {"online": True},
                    {"online": False},
                ],
            },
        ]
    )

    monkeypatch.setattr(
        vpn,
        "obtenir_headscale",
        obtenir_config,
    )

    monkeypatch.setattr(
        vpn,
        "_health",
        health,
    )

    monkeypatch.setattr(
        vpn,
        "_api",
        api,
    )

    return config, obtenir_config, health, api


def test_adquisicio_correcta(entorn):
    config, obtenir_config, health, api = entorn

    assert vpn.recollir_vpn() == {
        "headscale": {
            "health": "pass",
            "versio": "0.28.0",
        },
        "nodes": {
            "actius": 2,
            "no_actius": 1,
        },
    }

    obtenir_config.assert_called_once()

    health.assert_called_once_with(config.url)

    assert api.call_args_list == [
        call(
            config.url,
            config.api_key,
            "/version",
        ),
        call(
            config.url,
            config.api_key,
            "/api/v1/node",
        ),
    ]


def test_sense_nodes(entorn):
    _, _, _, api = entorn

    api.side_effect = [
        {"version": "0.28.0"},
        {"nodes": []},
    ]

    resultat = vpn.recollir_vpn()

    assert resultat["nodes"] == {
        "actius": 0,
        "no_actius": 0,
    }


def test_nodes_inactius(entorn):
    _, _, _, api = entorn

    api.side_effect = [
        {"version": "0.28.0"},
        {
            "nodes": [
                {"online": False},
                {"online": False},
            ],
        },
    ]

    resultat = vpn.recollir_vpn()

    assert resultat["nodes"] == {
        "actius": 0,
        "no_actius": 2,
    }


def test_error_configuracio(entorn):
    _, obtenir_config, health, api = entorn

    obtenir_config.side_effect = ErrorConfiguracio("Configuració Headscale incorrecta")

    with pytest.raises(ErrorConfiguracio):
        vpn.recollir_vpn()

    health.assert_not_called()
    api.assert_not_called()


def test_error_health(entorn):
    _, _, health, api = entorn

    health.side_effect = TimeoutError("Error simulat")

    with pytest.raises(TimeoutError):
        vpn.recollir_vpn()

    api.assert_not_called()


def test_error_api(entorn):
    _, _, _, api = entorn

    api.side_effect = RuntimeError("Error simulat")

    with pytest.raises(RuntimeError):
        vpn.recollir_vpn()


def test_nodes_sense_camp_online(entorn):
    _, _, _, api = entorn

    api.side_effect = [
        {"version": "0.28.0"},
        {
            "nodes": [
                {"online": True},
                {},
            ],
        },
    ]

    resultat = vpn.recollir_vpn()

    assert resultat["nodes"] == {
        "actius": None,
        "no_actius": None,
    }


@pytest.mark.parametrize(
    "nodes_data",
    (
        {},
        None,
        [],
        {"nodes": None},
        {"nodes": {}},
        {"nodes": "invalid"},
        {"nodes": [None]},
        {"nodes": [{}]},
        {"nodes": [{"online": None}]},
        {"nodes": [{"online": 0}]},
        {"nodes": [{"online": 1}]},
        {"nodes": [{"online": "true"}]},
        {"nodes": [{"online": "false"}]},
        {
            "nodes": [
                {"online": True},
                {"online": None},
            ],
        },
    ),
)
def test_nodes_dades_invalides(entorn, nodes_data):
    """Les dades desconegudes no equivalen a nodes inactius."""

    _, _, _, api = entorn

    api.side_effect = [
        {"version": "0.28.0"},
        nodes_data,
    ]

    resultat = vpn.recollir_vpn()

    assert resultat["nodes"] == {
        "actius": None,
        "no_actius": None,
    }


@pytest.mark.parametrize(
    "states, active, inactive",
    (
        ((), 0, 0),
        ((True,), 1, 0),
        ((False,), 0, 1),
        ((True, False), 1, 1),
        ((True, True, False), 2, 1),
        ((False, False, False), 0, 3),
    ),
)
def test_recompte_nodes_valids(
    entorn,
    states,
    active,
    inactive,
):
    """Valida els recomptes amb estats booleans vàlids."""

    _, _, _, api = entorn

    api.side_effect = [
        {"version": "0.28.0"},
        {
            "nodes": [{"online": state} for state in states],
        },
    ]

    resultat = vpn.recollir_vpn()

    assert resultat["nodes"] == {
        "actius": active,
        "no_actius": inactive,
    }


# ============================================================
# CONTRACTE HTTP DE HEADSCALE
# ============================================================


def crear_error_http(code, body):
    """Construeix una resposta HTTP d'error simulada."""

    return HTTPError(
        url="https://headscale.example/health",
        code=code,
        msg="Error simulat",
        hdrs={},
        fp=BytesIO(body),
    )


def test_health_http_200(monkeypatch):
    response = BytesIO(b'{"status": "pass"}')

    urlopen = Mock(return_value=response)

    monkeypatch.setattr(
        vpn.urllib.request,
        "urlopen",
        urlopen,
    )

    assert vpn._health("https://headscale.example") == {"status": "pass"}

    urlopen.assert_called_once_with(
        "https://headscale.example/health",
        timeout=vpn.HTTP_TIMEOUT,
    )


def test_health_http_500_fail(monkeypatch):
    error = crear_error_http(
        500,
        b'{"status": "fail"}',
    )

    monkeypatch.setattr(
        vpn.urllib.request,
        "urlopen",
        Mock(side_effect=error),
    )

    assert vpn._health("https://headscale.example") == {"status": "fail"}


@pytest.mark.parametrize(
    "code, body",
    (
        (500, b'{"status": "pass"}'),
        (500, b'{"status": "unknown"}'),
        (500, b'{"status": null}'),
        (500, b"{}"),
        (500, b"[]"),
        (500, b"null"),
        (500, b"invalid json"),
        (500, b"<html>Error</html>"),
        (500, b""),
        (503, b'{"status": "fail"}'),
        (401, b'{"status": "fail"}'),
        (404, b'{"status": "fail"}'),
    ),
)
def test_health_http_error_no_confirmat(
    monkeypatch,
    code,
    body,
):
    error = crear_error_http(code, body)

    monkeypatch.setattr(
        vpn.urllib.request,
        "urlopen",
        Mock(side_effect=error),
    )

    with pytest.raises(HTTPError) as exc:
        vpn._health("https://headscale.example")

    assert exc.value is error
    assert exc.value.code == code


@pytest.mark.parametrize(
    "error",
    (
        TimeoutError("Timeout simulat"),
        URLError("Connexió no disponible"),
    ),
)
def test_health_error_connexio(monkeypatch, error):
    monkeypatch.setattr(
        vpn.urllib.request,
        "urlopen",
        Mock(side_effect=error),
    )

    with pytest.raises(type(error)) as exc:
        vpn._health("https://headscale.example")

    assert exc.value is error


# ============================================================
# ADQUISICIÓ AMB FALLADA DE SALUT CONFIRMADA
# ============================================================


@pytest.mark.parametrize(
    "error_version, error_nodes",
    (
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ),
)
def test_conservar_health_fail(
    entorn,
    error_version,
    error_nodes,
):
    config, _, health, api = entorn

    health.return_value = {"status": "fail"}

    api.side_effect = [
        (TimeoutError("Error versió") if error_version else {"version": "0.28.0"}),
        (
            URLError("Error nodes")
            if error_nodes
            else {
                "nodes": [
                    {"online": True},
                    {"online": True},
                    {"online": False},
                ],
            }
        ),
    ]

    resultat = vpn.recollir_vpn()

    assert resultat == {
        "headscale": {
            "health": "fail",
            "versio": (None if error_version else "0.28.0"),
        },
        "nodes": {
            "actius": None if error_nodes else 2,
            "no_actius": None if error_nodes else 1,
        },
    }

    assert api.call_args_list == [
        call(
            config.url,
            config.api_key,
            "/version",
        ),
        call(
            config.url,
            config.api_key,
            "/api/v1/node",
        ),
    ]


@pytest.mark.parametrize(
    "error",
    (
        TimeoutError("Timeout simulat"),
        URLError("Error connexió"),
        crear_error_http(500, b"{}"),
        ValueError("JSON incorrecte"),
    ),
)
def test_health_fail_errors_complementaris(
    entorn,
    error,
):
    _, _, health, api = entorn

    health.return_value = {"status": "fail"}

    api.side_effect = [error, error]

    assert vpn.recollir_vpn() == {
        "headscale": {
            "health": "fail",
            "versio": None,
        },
        "nodes": {
            "actius": None,
            "no_actius": None,
        },
    }

    assert api.call_count == 2


@pytest.mark.parametrize(
    "error",
    (
        TimeoutError("Timeout simulat"),
        URLError("Error connexió"),
        crear_error_http(500, b"{}"),
        ValueError("JSON incorrecte"),
    ),
)
def test_health_pass_propaga_error_api(
    entorn,
    error,
):
    _, _, health, api = entorn

    health.return_value = {"status": "pass"}

    api.side_effect = error

    with pytest.raises(type(error)) as exc:
        vpn.recollir_vpn()

    assert exc.value is error
    assert api.call_count == 1


def test_health_fail_no_oculta_error_programacio(
    entorn,
):
    _, _, health, api = entorn

    health.return_value = {"status": "fail"}

    api.side_effect = RuntimeError("Error de programació simulat")

    with pytest.raises(RuntimeError):
        vpn.recollir_vpn()


# ============================================================
# INTEGRACIÓ COLLECTOR - AVALUADOR - ADAPTADOR
# ============================================================


@pytest.mark.parametrize(
    "error_complementari",
    (False, True),
)
def test_integracio_health_fail(
    monkeypatch,
    error_complementari,
):
    from lgt_tic_supervisor.evaluation import (
        EvaluationQuality,
        Severity,
    )

    from lgt_tic_supervisor.evaluators.vpn import (
        avaluar_servei_vpn,
        avaluar_vpn,
    )

    connexio = ConfiguracioHeadscale(
        url="https://headscale.example",
        api_key="secret",
    )

    config = {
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

    monkeypatch.setattr(
        vpn,
        "obtenir_headscale",
        Mock(return_value=connexio),
    )

    respostes = [
        crear_error_http(
            500,
            b'{"status": "fail"}',
        ),
    ]

    if error_complementari:
        respostes.extend(
            [
                TimeoutError("Error versió"),
                URLError("Error nodes"),
            ]
        )

    else:
        respostes.extend(
            [
                BytesIO(b'{"version": "0.27.1"}'),
                BytesIO(b'{"nodes": [{"online": true},{"online": false}]}'),
            ]
        )

    urlopen = Mock(side_effect=respostes)

    monkeypatch.setattr(
        vpn.urllib.request,
        "urlopen",
        urlopen,
    )

    # Adquisició real amb HTTP simulat.
    dades = vpn.recollir_vpn()

    assert dades["headscale"]["health"] == "fail"
    assert urlopen.call_count == 3

    if error_complementari:
        assert dades["headscale"]["versio"] is None
        assert dades["nodes"]["actius"] is None
        assert dades["nodes"]["no_actius"] is None

    else:
        assert dades["headscale"]["versio"] == "0.27.1"
        assert dades["nodes"]["actius"] == 1
        assert dades["nodes"]["no_actius"] == 1

    # Avaluació mitjançant el model comú.
    evaluation = avaluar_servei_vpn(
        dades,
        config,
    )

    assert evaluation.available is True
    assert evaluation.severity is Severity.CRITICAL

    assert evaluation.quality is (
        EvaluationQuality.PARTIAL if error_complementari else EvaluationQuality.GOOD
    )

    assert len(evaluation.incidents) == 1

    assert evaluation.incidents[0].message == ("Headscale no està saludable")

    # Compatibilitat amb el nucli actual.
    legacy = avaluar_vpn(dades, config)

    assert legacy["estat"] == "vermell"

    assert legacy["incidencies"] == [
        {
            "nivell": "vermell",
            "missatge": "Headscale no està saludable",
        },
    ]

    assert legacy["metriques"]["headscale"]["valor"] == "fail"

    assert legacy["metriques"]["headscale"]["estat"] == "vermell"

    assert legacy["metriques"]["nodes"]["actius"]["valor"] == dades["nodes"]["actius"]
