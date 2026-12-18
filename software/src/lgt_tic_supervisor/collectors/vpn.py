"""Collector de supervisió de la VPN Headscale."""

import json
import urllib.error
import urllib.request

from lgt_tic_supervisor.configuration.connections import (
    obtenir_headscale,
)


HTTP_TIMEOUT = 5


def _api(url, api_key, path):
    request = urllib.request.Request(
        f"{url}{path}",
        headers={
            "Authorization": f"Bearer {api_key}",
        },
    )

    with urllib.request.urlopen(
        request,
        timeout=HTTP_TIMEOUT,
    ) as response:
        return json.load(response)


def _health(url):
    """Recull l'estat de salut de Headscale."""

    try:
        with urllib.request.urlopen(
            f"{url}/health",
            timeout=HTTP_TIMEOUT,
        ) as response:
            return json.load(response)

    except urllib.error.HTTPError as error:
        if error.code != 500:
            raise

        with error:
            try:
                dades = json.load(error)
            except (ValueError, OSError):
                raise error

        if isinstance(dades, dict) and dades.get("status") == "fail":
            return dades

        raise


def _api_opcional(url, api_key, path):
    """Intenta adquirir dades sense perdre una fallada confirmada."""

    try:
        return _api(url, api_key, path)

    except (OSError, ValueError):
        return None


def recollir_vpn():
    """Recull les dades de supervisió de Headscale."""

    config = obtenir_headscale()

    health = _health(config.url)

    health_status = health.get("status") if isinstance(health, dict) else None

    # Una fallada de salut confirmada no s'ha de perdre
    # per errors en les consultes complementàries.
    adquirir = _api_opcional if health_status == "fail" else _api

    version = adquirir(
        config.url,
        config.api_key,
        "/version",
    )

    nodes_data = adquirir(
        config.url,
        config.api_key,
        "/api/v1/node",
    )

    nodes = nodes_data.get("nodes") if isinstance(nodes_data, dict) else None

    if not isinstance(nodes, list) or any(
        not isinstance(node, dict) or type(node.get("online")) is not bool
        for node in nodes
    ):
        actius = None
        no_actius = None

    else:
        actius = sum(node["online"] is True for node in nodes)

        no_actius = sum(node["online"] is False for node in nodes)

    return {
        "headscale": {
            "health": health_status,
            "versio": (version.get("version") if isinstance(version, dict) else None),
        },
        "nodes": {
            "actius": actius,
            "no_actius": no_actius,
        },
    }
