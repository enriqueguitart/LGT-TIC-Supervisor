"""Proves d'integració del collector VPN."""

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
        "actius": 1,
        "no_actius": 1,
    }
