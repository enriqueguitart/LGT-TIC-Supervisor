"""Avaluació de ZFS mitjançant el model comú."""

from dataclasses import replace
from math import isfinite

from lgt_tic_supervisor.evaluation import (
    DiscreteValue,
    EvaluationRule,
    EvaluationStatus,
    Evaluator,
    RuleType,
    ServiceEvaluation,
    Severity,
    Threshold,
    aggregate_severity,
    build_service_evaluation,
)
from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_evaluation,
    to_legacy_metric_state,
    to_legacy_severity,
)


def construir_regles_zfs(config):
    """Construeix les regles d'avaluació de ZFS."""

    cfg = config["metriques"]["capacitat"]

    regles = [
        EvaluationRule(
            rule_id="zfs.capacitat",
            metric="zfs.capacitat",
            rule_type=RuleType.UPPER,
            thresholds=tuple(
                Threshold(nivell, cfg[nivell.name.lower()])
                for nivell in Severity
                if nivell is not Severity.NORMAL
            ),
        ),
    ]

    estats_pools = {
        "ONLINE": Severity.NORMAL,
        "DEGRADED": Severity.HIGH,
        "OFFLINE": Severity.CRITICAL,
        "FAULTED": Severity.CRITICAL,
        "UNAVAIL": Severity.CRITICAL,
        "REMOVED": Severity.CRITICAL,
        "SUSPENDED": Severity.CRITICAL,
    }

    estats_vdevs = {
        "ONLINE": Severity.NORMAL,
        "DEGRADED": Severity.HIGH,
        "OFFLINE": Severity.HIGH,
        "FAULTED": Severity.HIGH,
        "UNAVAIL": Severity.HIGH,
        "REMOVED": Severity.HIGH,
    }

    estats_scrub = {
        "FINISHED": Severity.NORMAL,
        "SCANNING": Severity.NORMAL,
        "CANCELED": Severity.LOW,
    }

    for nom, estats in (
        ("estat", estats_pools),
        ("vdev", estats_vdevs),
        ("scrub", estats_scrub),
    ):
        regles.append(
            EvaluationRule(
                rule_id=f"zfs.{nom}",
                metric=f"zfs.{nom}",
                rule_type=RuleType.DISCRETE,
                discrete_values=tuple(
                    DiscreteValue(valor, nivell)
                    for valor, nivell in estats.items()
                ),
            )
        )

    for nom, nivell in (
        ("errors.read", Severity.HIGH),
        ("errors.write", Severity.HIGH),
        ("errors.checksum", Severity.HIGH),
        ("scrub.errors", Severity.CRITICAL),
    ):
        regles.append(
            EvaluationRule(
                rule_id=f"zfs.{nom}",
                metric=f"zfs.{nom}",
                rule_type=RuleType.UPPER,
                thresholds=(Threshold(nivell, 1),),
            )
        )

    return tuple(regles)


def valor_numeric(valor):
    """Retorna un valor numèric finit o None."""

    if type(valor) is int:
        return valor

    if type(valor) is float and isfinite(valor):
        return valor

    return None


def valor_comptador(valor):
    """Valida un comptador enter no negatiu."""

    if type(valor) is int and valor >= 0:
        return valor

    return None


def recorrer_vdevs(vdevs, prefix=""):
    """Recorre la jerarquia de vdevs amb el seu camí."""

    for nom, vdev in vdevs.items():
        cami = f"{prefix}/{nom}" if prefix else nom

        yield cami, vdev

        if isinstance(vdev, dict):
            fills = vdev.get("vdevs")

            if isinstance(fills, dict):
                yield from recorrer_vdevs(fills, cami)


def avaluar_complet_zfs(
    dades, config,
) -> tuple[ServiceEvaluation, dict]:
    """Genera l'avaluació comuna i les mètriques legacy."""

    cfg = config["metriques"]
    motor = Evaluator(construir_regles_zfs(config))

    resultats = []
    incidencies_invalides = []
    metriques = {"pools": {}}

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
            f"zfs.{nom}",
            valor,
            instance=instancia,
            unit=unitat,
            applicable=aplicable,
        )

        if resultat.abnormal:
            resultat = replace(resultat, message=missatge)

        if resultat.status is EvaluationStatus.INVALID_DATA:
            incidencies_invalides.append({
                "nivell": "vermell",
                "missatge": f"Dada invàlida: {instancia}/{nom}",
            })

        resultats.append(resultat)

        return resultat

    def metrica(resultat):
        return {
            "valor": resultat.value,
            "unitat": resultat.unit,
            "estat": to_legacy_metric_state(resultat),
        }

    dades = dades if isinstance(dades, dict) else {}

    pools = dades.get("pools")

    if not isinstance(pools, dict):
        pools = {}

    for nom, pool in pools.items():
        pool = pool if isinstance(pool, dict) else {}

        pool_metriques = {}
        metriques["pools"][nom] = pool_metriques

        # Estat del pool.
        if cfg["estat"]["enabled"]:
            estat = pool.get("estat")

            resultat = avaluar(
                "estat",
                estat,
                nom,
                f"Pool {nom} en estat {estat}",
            )

            pool_metriques["estat"] = metrica(resultat)

        # Capacitat.
        if cfg["capacitat"]["enabled"]:
            capacitat = pool.get("capacitat")

            if not isinstance(capacitat, dict):
                capacitat = {}

            us = valor_numeric(capacitat.get("us_pct"))

            if us is not None and not 0 <= us <= 100:
                us = None

            resultat = avaluar(
                "capacitat",
                us,
                nom,
                f"Pool {nom} al {us}%",
                unitat=cfg["capacitat"].get("unitat", "%"),
            )

            pool_metriques["capacitat"] = metrica(resultat)

        # Errors del pool.
        if cfg["errors"]["enabled"]:
            errors = pool.get("errors")

            if not isinstance(errors, dict):
                errors = {}

            errors_metriques = {}

            for tipus in ("read", "write", "checksum"):
                valor = valor_comptador(errors.get(tipus))

                resultat = avaluar(
                    f"errors.{tipus}",
                    valor,
                    nom,
                    f"Pool {nom}: {valor} errors de {tipus}",
                )

                errors_metriques[tipus] = metrica(resultat)

            pool_metriques["errors"] = errors_metriques

        # Scrub i resilver.
        if cfg["scrub"]["enabled"]:
            scrub = pool.get("scrub")
            scrub_disponible = isinstance(scrub, dict)

            if not scrub_disponible:
                scrub = {}

            estat = scrub.get("estat")
            funcio = scrub.get("funcio")
            errors = valor_comptador(scrub.get("errors"))

            sense_operacio = (
                scrub_disponible
                and pool.get("status_disponible") is True
                and (estat == "NONE" or funcio == "NONE")
                and errors in (None, 0)
            )

            resultat_estat = avaluar(
                "scrub",
                estat,
                nom,
                f"Pool {nom}: scrub/resilver en estat {estat}",
                aplicable=not sense_operacio,
            )

            resultat_errors = avaluar(
                "scrub.errors",
                errors,
                nom,
                f"Pool {nom}: scrub amb {errors} errors",
                aplicable=not sense_operacio,
            )

            resultats_scrub = (
                resultat_estat,
                resultat_errors,
            )

            if any(
                r.status is EvaluationStatus.INVALID_DATA
                for r in resultats_scrub
            ):
                estat_legacy = "vermell"

            elif sense_operacio:
                estat_legacy = "none"

            else:
                severitat = aggregate_severity(
                    r.severity for r in resultats_scrub
                )

                estat_legacy = to_legacy_severity(severitat)

            pool_metriques["scrub"] = {
                "valor": estat,
                "unitat": None,
                "estat": estat_legacy,
                "errors": errors,
                "funcio": funcio,
                "inici": scrub.get("inici"),
                "final": scrub.get("final"),
            }

        # Vdevs i dispositius subordinats.
        if cfg["vdevs"]["enabled"]:
            vdevs = pool.get("vdevs")
            vdevs_metriques = {}

            if not isinstance(vdevs, dict) or not vdevs:
                avaluar(
                    "vdev",
                    None,
                    nom,
                    f"Pool {nom}: vdevs no disponibles",
                )

            else:
                for cami, vdev in recorrer_vdevs(vdevs):
                    estat = (
                        vdev.get("state")
                        if isinstance(vdev, dict)
                        else None
                    )

                    resultat = avaluar(
                        "vdev",
                        estat,
                        f"{nom}/{cami}",
                        f"Pool {nom}: vdev {cami} en estat {estat}",
                    )

                    vdevs_metriques[cami] = metrica(resultat)

            pool_metriques["vdevs"] = vdevs_metriques

    # Datasets exclusivament informatius.
    if cfg["datasets"]["enabled"]:
        datasets = dades.get("datasets")
        datasets_metriques = {}

        if isinstance(datasets, dict):
            for nom, dataset in datasets.items():
                if not isinstance(dataset, dict):
                    continue

                datasets_metriques[nom] = {
                    "valor": dataset.get("usats_bytes"),
                    "unitat": "bytes",
                    "estat": "none",
                    "usats_bytes": dataset.get("usats_bytes"),
                    "disponibles_bytes": dataset.get(
                        "disponibles_bytes"
                    ),
                    "refer_bytes": dataset.get("refer_bytes"),
                    "mountpoint": dataset.get("mountpoint"),
                }

        metriques["datasets"] = datasets_metriques

    evaluation = build_service_evaluation(
        service="zfs",
        results=resultats,
        available=bool(pools),
    )

    legacy = to_legacy_evaluation(
        evaluation,
        metrics=metriques,
    )

    if incidencies_invalides:
        legacy["incidencies"].extend(incidencies_invalides)
        legacy["estat"] = "vermell"

    if not pools:
        legacy["incidencies"].append({
            "nivell": "vermell",
            "missatge": "No hi ha pools ZFS disponibles",
        })

    return evaluation, legacy


def avaluar_servei_zfs(dades, config) -> ServiceEvaluation:
    """Retorna l'avaluació segons el model comú."""

    evaluation, _ = avaluar_complet_zfs(dades, config)

    return evaluation


def avaluar_zfs(dades, config):
    """Retorna l'avaluació compatible amb el Supervisor actual."""

    _, legacy = avaluar_complet_zfs(dades, config)

    return legacy
