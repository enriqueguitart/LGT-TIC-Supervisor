"""Avaluació de Proxmox mitjançant el model comú."""

from dataclasses import replace
from math import isfinite

from lgt_tic_supervisor.evaluation.evaluator import Evaluator
from lgt_tic_supervisor.evaluation.models import (
    EvaluationStatus,
    ServiceEvaluation,
    Severity,
)
from lgt_tic_supervisor.evaluation.rules import (
    DiscreteValue,
    EvaluationRule,
    RuleType,
    Threshold,
)
from lgt_tic_supervisor.evaluation.summary import (
    build_service_evaluation,
)
from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_evaluation,
    to_legacy_metric_state,
)


def construir_regles_proxmox(config):
    """Construeix les regles d'avaluació de Proxmox."""

    metriques = config["metriques"]
    regles = []

    for nom in ("cpu", "memoria", "temperatura", "disc"):
        cfg = metriques[nom]

        regles.append(
            EvaluationRule(
                rule_id=f"proxmox.{nom}",
                metric=f"proxmox.{nom}",
                rule_type=RuleType.UPPER,
                thresholds=tuple(
                    Threshold(nivell, cfg[nivell.name.lower()])
                    for nivell in Severity
                    if nivell is not Severity.NORMAL
                ),
            )
        )

    for nom, severitat in (
        ("estat_node", Severity.CRITICAL),
        ("estat_vm_ct", Severity.HIGH),
        ("estat_storage", Severity.HIGH),
    ):
        regles.append(
            EvaluationRule(
                rule_id=f"proxmox.{nom}",
                metric=f"proxmox.{nom}",
                rule_type=RuleType.DISCRETE,
                discrete_values=(
                    DiscreteValue(True, Severity.NORMAL),
                    DiscreteValue(False, severitat),
                ),
            )
        )

    return tuple(regles)


def formatar_uptime(segons):
    """Converteix segons a dies, hores i minuts."""

    dies, restant = divmod(int(segons), 86400)
    hores, restant = divmod(restant, 3600)
    minuts, _ = divmod(restant, 60)

    return f"{dies}d {hores}h {minuts}m"


def valor_numeric(valor):
    """Retorna un valor numèric finit o None."""

    if type(valor) not in (int, float):
        return None

    if not isfinite(valor):
        return None

    return valor


def avaluar_complet_proxmox(
    dades, config,
) -> tuple[ServiceEvaluation, dict]:
    """Genera l'avaluació comuna i les mètriques legacy."""

    cfg = config["metriques"]
    motor = Evaluator(construir_regles_proxmox(config))

    resultats = []
    metriques = {}
    incidencies_invalides = []

    def avaluar(
        nom,
        valor,
        instancia,
        missatge,
        *,
        unitat=None,
        aplicable=True,
    ):
        resultat = motor.evaluate(
            f"proxmox.{nom}",
            valor,
            instance=instancia,
            unit=unitat,
            applicable=aplicable,
        )

        if resultat.abnormal:
            resultat = replace(resultat, message=missatge)

        if resultat.status is EvaluationStatus.INVALID_DATA:
            incidencies_invalides.append(
                {
                    "nivell": "vermell",
                    "missatge": (f"Dada invàlida: {instancia}/{nom}"),
                }
            )

        resultats.append(resultat)

        return resultat

    nodes = dades.get("nodes") if isinstance(dades, dict) else None

    if not isinstance(nodes, dict):
        nodes = {}

    for node_name, node in nodes.items():
        node_metriques = {}
        metriques[node_name] = node_metriques

        # Estat del node.
        if cfg["estat"]["enabled"]:
            estat = node.get("estat")

            resultat = avaluar(
                "estat_node",
                estat == "online" if isinstance(estat, str) and estat else None,
                node_name,
                f"Node {node_name} no disponible",
            )

            node_metriques["estat"] = {
                "valor": estat,
                "unitat": None,
                "estat": to_legacy_metric_state(resultat),
            }

        # Mètriques numèriques del node.
        for nom, camp, etiqueta, unitat_default in (
            ("cpu", "cpu_pct", "CPU", "%"),
            ("memoria", "memoria_pct", "Memòria", "%"),
            ("temperatura", "temperatura", "Temperatura", "°C"),
        ):
            if not cfg[nom]["enabled"]:
                continue

            original = node.get(camp)
            valor = valor_numeric(original)
            unitat = cfg[nom].get("unitat", unitat_default)

            resultat = avaluar(
                nom,
                valor,
                node_name,
                f"{etiqueta} {valor}{unitat}",
                unitat=unitat,
                aplicable=not (nom == "temperatura" and original is None),
            )

            node_metriques[nom] = {
                "valor": valor,
                "unitat": unitat,
                "estat": to_legacy_metric_state(resultat),
            }

        # Uptime informatiu.
        if cfg["uptime"]["enabled"]:
            uptime = valor_numeric(node.get("uptime_s", 0))

            node_metriques["uptime"] = {
                "valor": uptime,
                "valor_formatat": (
                    formatar_uptime(uptime)
                    if uptime is not None and uptime >= 0
                    else None
                ),
                "unitat": None,
                "estat": "none",
            }

        # Màquines virtuals i contenidors.
        if cfg["vm_ct"]["enabled"]:
            for tipus, camp in (("vm", "vms"), ("ct", "cts")):
                recursos = {}

                for recurs in node.get(camp, []):
                    vmid = str(recurs["vmid"])
                    nom = recurs.get("nom", "")
                    estat = recurs.get("estat")
                    memoria = valor_numeric(recurs.get("memoria_pct"))
                    instancia = f"{node_name}/{tipus}/{vmid}"
                    etiqueta = f"{tipus.upper()} {vmid} ({nom})"

                    resultat = avaluar(
                        "estat_vm_ct",
                        estat == "running"
                        if isinstance(estat, str) and estat
                        else None,
                        instancia,
                        f"{etiqueta} en estat anòmal: {estat}",
                        aplicable=estat != "stopped",
                    )

                    estat_legacy = to_legacy_metric_state(resultat)

                    if (
                        tipus == "ct"
                        and estat == "running"
                        and cfg["memoria"]["enabled"]
                    ):
                        resultat_memoria = avaluar(
                            "memoria",
                            memoria,
                            instancia,
                            f"{etiqueta} memòria {memoria}%",
                            unitat="%",
                        )

                        estat_legacy = to_legacy_metric_state(resultat_memoria)

                    recursos[vmid] = {
                        "nom": nom,
                        "valor": estat,
                        "memoria_pct": memoria,
                        "unitat": None,
                        "estat": estat_legacy,
                    }

                node_metriques[tipus] = recursos

        # Emmagatzematge.
        if cfg["disc"]["enabled"]:
            storages = {}
            unitat = cfg["disc"].get("unitat", "%")

            for storage in node.get("storages", []):
                nom = storage["nom"]
                instancia = f"{node_name}/storage/{nom}"
                enabled = storage.get("enabled")
                active = storage.get("active")
                us = valor_numeric(storage.get("us_pct"))

                resultat = avaluar(
                    "estat_storage",
                    active if type(enabled) is bool else None,
                    instancia,
                    f"Storage {nom} inactiu",
                    aplicable=enabled is not False,
                )

                if enabled is True and active is True:
                    resultat = avaluar(
                        "disc",
                        us,
                        instancia,
                        f"Storage {nom} al {us}%",
                        unitat=unitat,
                    )

                storages[nom] = {
                    "valor": us,
                    "unitat": unitat,
                    "estat": to_legacy_metric_state(resultat),
                    "active": active,
                    "enabled": enabled,
                }

            node_metriques["disc"] = storages

    evaluation = build_service_evaluation(
        service="proxmox",
        results=resultats,
        available=bool(nodes),
    )

    legacy = to_legacy_evaluation(
        evaluation,
        metrics=metriques,
    )

    if incidencies_invalides:
        legacy["incidencies"].extend(incidencies_invalides)
        legacy["estat"] = "vermell"

    if not nodes:
        legacy["incidencies"].append(
            {
                "nivell": "vermell",
                "missatge": "No hi ha nodes Proxmox disponibles",
            }
        )

    return evaluation, legacy


def avaluar_servei_proxmox(dades, config) -> ServiceEvaluation:
    """Retorna l'avaluació segons el model comú."""

    evaluation, _ = avaluar_complet_proxmox(dades, config)

    return evaluation


def avaluar_proxmox(dades, config):
    """Retorna l'avaluació compatible amb el Supervisor actual."""

    _, legacy = avaluar_complet_proxmox(dades, config)

    return legacy
