def avaluar_proxmox(dades, config):
    """Avalua les dades de Proxmox segons la configuració."""

    estat_global = "verd"
    incidencies = []
    resultats = {}

    def estat_per_llindar(valor, configuracio):
        """Retorna verd, groc o vermell segons els llindars."""
        if valor >= configuracio["critic"]:
            return "vermell"

        if valor >= configuracio["avis"]:
            return "groc"

        return "verd"

    def formatar_uptime(segons):
        """Converteix segons a dies, hores i minuts."""
        segons = int(segons)

        dies, restant = divmod(segons, 86400)
        hores, restant = divmod(restant, 3600)
        minuts, _ = divmod(restant, 60)

        return f"{dies}d {hores}h {minuts}m"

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

    metriques = config["metriques"]

    for node_name, node in dades["nodes"].items():

        node_metriques = {}

        # ---------------------------------------------------------
        # ESTAT DEL NODE
        # ---------------------------------------------------------

        if metriques["estat"]["enabled"]:
            estat_node = (
                "verd"
                if node["estat"] == "online"
                else "vermell"
            )

            node_metriques["estat"] = {
                "valor": node["estat"],
                "unitat": None,
                "estat": estat_node,
            }

            if estat_node == "vermell":
                marcar(
                    "vermell",
                    f"Node {node_name} no disponible",
                )

        # ---------------------------------------------------------
        # CPU
        # ---------------------------------------------------------

        if metriques["cpu"]["enabled"]:
            cpu = node["cpu_pct"]
            cfg_cpu = metriques["cpu"]

            estat_cpu = estat_per_llindar(
                cpu,
                cfg_cpu,
            )

            node_metriques["cpu"] = {
                "valor": cpu,
                "unitat": cfg_cpu.get("unitat", "%"),
                "estat": estat_cpu,
            }

            if estat_cpu == "vermell":
                marcar(
                    "vermell",
                    f"CPU {cpu}%",
                )

            elif estat_cpu == "groc":
                marcar(
                    "groc",
                    f"CPU {cpu}%",
                )

        # ---------------------------------------------------------
        # MEMÒRIA
        # ---------------------------------------------------------

        if metriques["memoria"]["enabled"]:
            memoria = node["memoria_pct"]
            cfg_mem = metriques["memoria"]

            estat_memoria = estat_per_llindar(
                memoria,
                cfg_mem,
            )

            node_metriques["memoria"] = {
                "valor": memoria,
                "unitat": cfg_mem.get("unitat", "%"),
                "estat": estat_memoria,
            }

            if estat_memoria == "vermell":
                marcar(
                    "vermell",
                    f"Memòria {memoria}%",
                )

            elif estat_memoria == "groc":
                marcar(
                    "groc",
                    f"Memòria {memoria}%",
                )

        # ---------------------------------------------------------
        # TEMPERATURA
        # ---------------------------------------------------------

        if metriques["temperatura"]["enabled"]:
            temperatura = node["temperatura"]
            cfg_temp = metriques["temperatura"]

            if temperatura is not None:
                estat_temperatura = estat_per_llindar(
                    temperatura,
                    cfg_temp,
                )

                node_metriques["temperatura"] = {
                    "valor": temperatura,
                    "unitat": cfg_temp.get("unitat", "°C"),
                    "estat": estat_temperatura,
                }

                if estat_temperatura == "vermell":
                    marcar(
                        "vermell",
                        f"Temperatura {temperatura}°C",
                    )

                elif estat_temperatura == "groc":
                    marcar(
                        "groc",
                        f"Temperatura {temperatura}°C",
                    )

            else:
                node_metriques["temperatura"] = {
                    "valor": None,
                    "unitat": cfg_temp.get("unitat", "°C"),
                    "estat": "none",
                }

        # ---------------------------------------------------------
        # UPTIME
        # ---------------------------------------------------------

        if metriques["uptime"]["enabled"]:
            uptime_s = node.get("uptime_s", 0)

            node_metriques["uptime"] = {
                "valor": uptime_s,
                "valor_formatat": formatar_uptime(uptime_s),
                "unitat": None,
                "estat": "none",
            }

        # ---------------------------------------------------------
        # VM / CT
        # ---------------------------------------------------------

        if metriques["vm_ct"]["enabled"]:
            cfg_mem = metriques["memoria"]

            vm_metriques = {}
            ct_metriques = {}

            for vm in node["vms"]:
                vmid = str(vm["vmid"])
                estat = vm.get("estat")

                if estat not in ("running", "stopped"):
                    estat_vm = "vermell"

                    marcar(
                        "vermell",
                        (
                            f"VM {vm['vmid']} "
                            f"({vm.get('nom', '')}) "
                            f"en estat anòmal: {estat}"
                        ),
                    )

                elif estat == "running":
                    memoria = vm.get("memoria_pct", 0)
                    estat_vm = estat_per_llindar(
                        memoria,
                        cfg_mem,
                    )

                    if estat_vm == "vermell":
                        marcar(
                            "vermell",
                            (
                                f"VM {vm['vmid']} "
                                f"({vm.get('nom', '')}) "
                                f"memòria {memoria}%"
                            ),
                        )

                    elif estat_vm == "groc":
                        marcar(
                            "groc",
                            (
                                f"VM {vm['vmid']} "
                                f"({vm.get('nom', '')}) "
                                f"memòria {memoria}%"
                            ),
                        )

                else:
                    # VM aturada deliberadament.
                    estat_vm = "none"

                vm_metriques[vmid] = {
                    "nom": vm.get("nom", ""),
                    "valor": estat,
                    "memoria_pct": vm.get("memoria_pct", 0),
                    "unitat": None,
                    "estat": estat_vm,
                }

            for ct in node["cts"]:
                vmid = str(ct["vmid"])
                estat = ct.get("estat")

                if estat not in ("running", "stopped"):
                    estat_ct = "vermell"

                    marcar(
                        "vermell",
                        (
                            f"CT {ct['vmid']} "
                            f"({ct.get('nom', '')}) "
                            f"en estat anòmal: {estat}"
                        ),
                    )

                elif estat == "running":
                    memoria = ct.get("memoria_pct", 0)
                    estat_ct = estat_per_llindar(
                        memoria,
                        cfg_mem,
                    )

                    if estat_ct == "vermell":
                        marcar(
                            "vermell",
                            (
                                f"CT {ct['vmid']} "
                                f"({ct.get('nom', '')}) "
                                f"memòria {memoria}%"
                            ),
                        )

                    elif estat_ct == "groc":
                        marcar(
                            "groc",
                            (
                                f"CT {ct['vmid']} "
                                f"({ct.get('nom', '')}) "
                                f"memòria {memoria}%"
                            ),
                        )

                else:
                    # CT aturat deliberadament.
                    estat_ct = "none"

                ct_metriques[vmid] = {
                    "nom": ct.get("nom", ""),
                    "valor": estat,
                    "memoria_pct": ct.get("memoria_pct", 0),
                    "unitat": None,
                    "estat": estat_ct,
                }

            node_metriques["vm"] = vm_metriques
            node_metriques["ct"] = ct_metriques

        # ---------------------------------------------------------
        # STORAGES
        # ---------------------------------------------------------

        if metriques["disc"]["enabled"]:
            cfg_disc = metriques["disc"]
            storage_metriques = {}

            for storage in node["storages"]:
                nom = storage["nom"]

                if storage["enabled"] and not storage["active"]:
                    estat_storage = "vermell"

                    marcar(
                        "vermell",
                        f"Storage {nom} inactiu",
                    )

                else:
                    us = storage["us_pct"]

                    estat_storage = estat_per_llindar(
                        us,
                        cfg_disc,
                    )

                    if estat_storage == "vermell":
                        marcar(
                            "vermell",
                            f"Storage {nom} al {us}%",
                        )

                    elif estat_storage == "groc":
                        marcar(
                            "groc",
                            f"Storage {nom} al {us}%",
                        )

                storage_metriques[nom] = {
                    "valor": storage["us_pct"],
                    "unitat": cfg_disc.get("unitat", "%"),
                    "estat": estat_storage,
                    "active": storage["active"],
                    "enabled": storage["enabled"],
                }

            node_metriques["disc"] = storage_metriques

        resultats[node_name] = node_metriques

    return {
        "estat": estat_global,
        "incidencies": incidencies,
        "metriques": resultats,
    }

