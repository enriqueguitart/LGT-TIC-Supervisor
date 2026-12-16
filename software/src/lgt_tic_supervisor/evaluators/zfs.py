def avaluar_zfs(dades, config):
    """Avalua l'estat de ZFS segons la configuració."""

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

    # ---------------------------------------------------------
    # POOLS
    # ---------------------------------------------------------

    pools_metriques = {}

    for pool_name, pool in dades.get(
        "pools",
        {},
    ).items():

        pool_metriques = {}

        # -----------------------------------------------------
        # ESTAT DEL POOL
        # -----------------------------------------------------

        if metriques["estat"]["enabled"]:

            estat_pool = (
                "verd"
                if pool.get("estat") == "ONLINE"
                else "vermell"
            )

            pool_metriques["estat"] = {
                "valor": pool.get("estat"),
                "unitat": None,
                "estat": estat_pool,
            }

            if estat_pool == "vermell":
                marcar(
                    "vermell",
                    (
                        f"Pool {pool_name} "
                        f"en estat {pool.get('estat')}"
                    ),
                )

        # -----------------------------------------------------
        # CAPACITAT
        # -----------------------------------------------------

        if metriques["capacitat"]["enabled"]:

            capacitat = pool.get(
                "capacitat",
                {},
            )

            us = capacitat.get(
                "us_pct",
                0,
            )

            cfg_capacitat = metriques["capacitat"]

            estat_capacitat = estat_per_llindar(
                us,
                cfg_capacitat,
            )

            pool_metriques["capacitat"] = {
                "valor": us,
                "unitat": cfg_capacitat.get(
                    "unitat",
                    "%",
                ),
                "estat": estat_capacitat,
            }

            if estat_capacitat == "vermell":
                marcar(
                    "vermell",
                    f"Pool {pool_name} al {us}%",
                )

            elif estat_capacitat == "groc":
                marcar(
                    "groc",
                    f"Pool {pool_name} al {us}%",
                )

        # -----------------------------------------------------
        # ERRORS
        # -----------------------------------------------------

        if metriques["errors"]["enabled"]:

            errors = pool.get(
                "errors",
                {},
            )

            errors_metriques = {}

            for tipus in (
                "read",
                "write",
                "checksum",
            ):
                valor = errors.get(
                    tipus,
                    0,
                )

                estat_error = (
                    "vermell"
                    if valor > 0
                    else "verd"
                )

                errors_metriques[tipus] = {
                    "valor": valor,
                    "unitat": None,
                    "estat": estat_error,
                }

                if valor > 0:
                    marcar(
                        "vermell",
                        (
                            f"Pool {pool_name}: "
                            f"{valor} errors de {tipus}"
                        ),
                    )

            pool_metriques["errors"] = errors_metriques

        # -----------------------------------------------------
        # SCRUB
        # -----------------------------------------------------

        if metriques["scrub"]["enabled"]:

            scrub = pool.get(
                "scrub",
                {},
            )

            estat_scrub = "verd"

            scrub_estat = scrub.get(
                "estat"
            )

            if scrub_estat not in (
                "FINISHED",
                None,
            ):
                estat_scrub = "groc"

                marcar(
                    "groc",
                    (
                        f"Pool {pool_name}: "
                        f"scrub en estat "
                        f"{scrub_estat}"
                    ),
                )

            scrub_errors = scrub.get(
                "errors",
                0,
            )

            if scrub_errors > 0:
                estat_scrub = "vermell"

                marcar(
                    "vermell",
                    (
                        f"Pool {pool_name}: "
                        f"scrub amb "
                        f"{scrub_errors} errors"
                    ),
                )

            pool_metriques["scrub"] = {
                "valor": scrub_estat,
                "unitat": None,
                "estat": estat_scrub,
                "errors": scrub_errors,
                "funcio": scrub.get("funcio"),
                "inici": scrub.get("inici"),
                "final": scrub.get("final"),
            }

        # -----------------------------------------------------
        # VDEVS
        # -----------------------------------------------------

        if metriques["vdevs"]["enabled"]:

            vdevs_metriques = {}

            for vdev_name, vdev in pool.get(
                "vdevs",
                {},
            ).items():

                estat_vdev = (
                    "verd"
                    if vdev.get("state") == "ONLINE"
                    else "vermell"
                )

                vdevs_metriques[vdev_name] = {
                    "valor": vdev.get("state"),
                    "unitat": None,
                    "estat": estat_vdev,
                }

                if estat_vdev == "vermell":
                    marcar(
                        "vermell",
                        (
                            f"Pool {pool_name}: "
                            f"vdev {vdev_name} "
                            f"en estat "
                            f"{vdev.get('state')}"
                        ),
                    )

            pool_metriques["vdevs"] = vdevs_metriques

        pools_metriques[pool_name] = pool_metriques

    resultats["pools"] = pools_metriques

    # ---------------------------------------------------------
    # DATASETS
    # ---------------------------------------------------------

    if metriques["datasets"]["enabled"]:

        datasets_metriques = {}

        for nom, dataset in dades.get(
            "datasets",
            {},
        ).items():

            datasets_metriques[nom] = {
                "valor": dataset.get(
                    "usats_bytes",
                    0,
                ),
                "unitat": "bytes",
                "estat": "none",
                "usats_bytes": dataset.get(
                    "usats_bytes",
                    0,
                ),
                "disponibles_bytes": dataset.get(
                    "disponibles_bytes",
                    0,
                ),
                "refer_bytes": dataset.get(
                    "refer_bytes",
                    0,
                ),
                "mountpoint": dataset.get(
                    "mountpoint"
                ),
            }

        resultats["datasets"] = datasets_metriques

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": resultats,
    }

