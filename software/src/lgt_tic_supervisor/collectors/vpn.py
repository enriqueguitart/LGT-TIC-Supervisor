"""Collector de supervisió de la VPN Headscale."""

import json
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
    with urllib.request.urlopen(
        f"{url}/health",
        timeout=HTTP_TIMEOUT,
    ) as response:
        return json.load(response)


def recollir_vpn():
    """Recull les dades de supervisió de Headscale."""

    config = obtenir_headscale()

    health = _health(config.url)

    version = _api(
        config.url,
        config.api_key,
        "/version",
    )

    nodes_data = _api(
        config.url,
        config.api_key,
        "/api/v1/node",
    )

    nodes = nodes_data.get("nodes", [])

    actius = [node for node in nodes if node.get("online")]

    no_actius = [node for node in nodes if not node.get("online")]

    return {
        "headscale": {
            "health": health.get("status"),
            "versio": version.get("version"),
        },
        "nodes": {
            "actius": len(actius),
            "no_actius": len(no_actius),
        },
    }
