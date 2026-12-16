def avaluar_vpn(dades, config):
    """Avalua l'estat de la VPN / Headscale."""

    estat_global = "verd"
    incidencies = []
    metriques = {}

    def marcar(nivell, missatge):
        nonlocal estat_global

        prioritats = {
            "verd": 0,
            "groc": 1,
            "vermell": 2,
        }

        if prioritats[nivell] > prioritats[estat_global]:
            estat_global = nivell

        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    # ---------------------------------------------------------
    # HEADSCALE
    # ---------------------------------------------------------

    headscale = dades.get("headscale", {})
    health = headscale.get("health")
    versio = headscale.get("versio")

    if config["metriques"]["headscale"]["enabled"]:
        if health == "pass":
            estat_headscale = "verd"
        else:
            estat_headscale = "vermell"

            marcar(
                "vermell",
                "Headscale no està saludable",
            )

        metriques["headscale"] = {
            "valor": health,
            "unitat": None,
            "estat": estat_headscale,
            "versio": versio,
        }

    # ---------------------------------------------------------
    # NODES
    # ---------------------------------------------------------

    nodes = dades.get("nodes", {})
    actius = nodes.get("actius", 0)
    no_actius = nodes.get("no_actius", 0)

    cfg_nodes = config["metriques"]["nodes"]

    if cfg_nodes["enabled"]:
        minim_actius = cfg_nodes.get("minim_actius", 1)

        if actius < minim_actius:
            estat_nodes = "vermell"

            marcar(
                "vermell",
                (
                    f"VPN sense prou nodes actius "
                    f"({actius}/{minim_actius})"
                ),
            )
        else:
            estat_nodes = "verd"

        metriques["nodes"] = {
            "actius": {
                "valor": actius,
                "unitat": None,
                "estat": estat_nodes,
            },
            "no_actius": {
                "valor": no_actius,
                "unitat": None,
                "estat": "none",
            },
        }

    # ---------------------------------------------------------
    # ESTAT GLOBAL
    # ---------------------------------------------------------

    metriques["estat"] = {
        "valor": estat_global,
        "unitat": None,
        "estat": estat_global,
    }

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": metriques,
    }

