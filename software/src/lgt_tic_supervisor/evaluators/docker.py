def avaluar_docker(dades, config):
    """Avalua l'estat de Docker segons la configuració."""

    estat_global = "verd"
    incidencies = []
    resultats = {}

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

    def estat_per_llindar(valor, cfg):
        if valor >= cfg["critic"]:
            return "vermell"

        if valor >= cfg["avis"]:
            return "groc"

        return "verd"

    metriques = config["metriques"]

    recursos = dades.get("recursos", {})

    # ---------------------------------------------------------
    # RECURSOS
    # ---------------------------------------------------------

    recursos_metriques = {}

    # CPU
    if metriques["cpu"]["enabled"]:
        cpu = recursos.get("cpu_pct", 0)
        cfg_cpu = metriques["cpu"]

        estat_cpu = estat_per_llindar(
            cpu,
            cfg_cpu,
        )

        recursos_metriques["cpu"] = {
            "valor": cpu,
            "unitat": "%",
            "estat": estat_cpu,
        }

        if estat_cpu == "vermell":
            marcar(
                "vermell",
                f"CPU Docker {cpu}%",
            )

        elif estat_cpu == "groc":
            marcar(
                "groc",
                f"CPU Docker {cpu}%",
            )

    # Memòria
    if metriques["memoria"]["enabled"]:
        memoria = recursos.get("memoria_pct", 0)
        cfg_memoria = metriques["memoria"]

        estat_memoria = estat_per_llindar(
            memoria,
            cfg_memoria,
        )

        recursos_metriques["memoria"] = {
            "valor": memoria,
            "unitat": "%",
            "estat": estat_memoria,
        }

        if estat_memoria == "vermell":
            marcar(
                "vermell",
                f"Memòria Docker {memoria}%",
            )

        elif estat_memoria == "groc":
            marcar(
                "groc",
                f"Memòria Docker {memoria}%",
            )

    if recursos_metriques:
        resultats["recursos"] = recursos_metriques

    # ---------------------------------------------------------
    # CONTENIDORS
    # ---------------------------------------------------------

    if metriques["contenidors"]["enabled"]:

        contenidors_metriques = {}

        stacks = {}

        for nom, contenidor in dades.get(
            "contenidors",
            {},
        ).items():

            stack = contenidor.get("stack")

            if not stack:
                continue

            stacks.setdefault(stack, []).append(
                (nom, contenidor)
            )

        for stack, contenidors in stacks.items():

            # -------------------------------------------------
            # STACK D'UN SOL CONTENIDOR
            # -------------------------------------------------

            if len(contenidors) == 1:
                nom, contenidor = contenidors[0]

                estat = contenidor.get(
                    "estat",
                    "unknown",
                )

                health = contenidor.get("health")

                estat_contenidor = "none"

                if (
                    metriques["health"]["enabled"]
                    and health == "unhealthy"
                ):
                    estat_contenidor = "vermell"

                    marcar(
                        "vermell",
                        (
                            f"Contenidor {nom} "
                            f"de l'stack {stack} "
                            f"unhealthy"
                        ),
                    )

                contenidors_metriques[nom] = {
                    "stack": stack,
                    "valor": estat,
                    "health": health,
                    "unitat": None,
                    "estat": estat_contenidor,
                }

                continue

            # -------------------------------------------------
            # STACK AMB DIVERSOS CONTENIDORS
            # -------------------------------------------------

            for nom, contenidor in contenidors:

                estat = contenidor.get(
                    "estat",
                    "unknown",
                )

                health = contenidor.get("health")

                estat_contenidor = "verd"

                if estat != "running":
                    estat_contenidor = "vermell"

                    marcar(
                        "vermell",
                        (
                            f"Contenidor {nom} "
                            f"de l'stack {stack} "
                            f"en estat {estat}"
                        ),
                    )

                elif (
                    metriques["health"]["enabled"]
                    and health == "unhealthy"
                ):
                    estat_contenidor = "vermell"

                    marcar(
                        "vermell",
                        (
                            f"Contenidor {nom} "
                            f"de l'stack {stack} "
                            f"unhealthy"
                        ),
                    )

                contenidors_metriques[nom] = {
                    "stack": stack,
                    "valor": estat,
                    "health": health,
                    "unitat": None,
                    "estat": estat_contenidor,
                }

        resultats["contenidors"] = contenidors_metriques

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": resultats,
    }

