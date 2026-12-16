"""Collector de supervisió de la VPN Headscale."""

import json
import os
import urllib.request


def _api(url, api_key, path):
    request = urllib.request.Request(
        f"{url}{path}",
        headers={
            "Authorization": f"Bearer {api_key}",
        },
    )

    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def _health(url):
    with urllib.request.urlopen(
        f"{url}/health",
        timeout=5,
    ) as response:
        return json.load(response)


def recollir_vpn():
    url = os.getenv("HEADSCALE_URL", "").strip().rstrip("/")
    api_key = os.getenv("HEADSCALE_API_KEY", "").strip()

    if not url:
        raise RuntimeError("Variable HEADSCALE_URL no configurada")

    if not api_key:
        raise RuntimeError("Variable HEADSCALE_API_KEY no configurada")

    health = _health(url)
    version = _api(url, api_key, "/version")
    nodes_data = _api(url, api_key, "/api/v1/node")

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
