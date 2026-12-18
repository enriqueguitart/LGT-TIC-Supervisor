"""Avaluació de temperatures del PC Asterix."""

from dataclasses import replace
from math import isfinite

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationResult,
    EvaluationStatus,
    Evaluator,
    Severity,
)

from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_metric_state,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_CPU,
    METRIC_NVME,
    METRIC_ACPI,
)


# -------------------------------------------------------------
# DEFINICIÓ DELS SENSORS
# -------------------------------------------------------------


SENSORS_TEMPERATURA = (
    (
        "cpu",
        METRIC_CPU,
        "CPU",
        (
            "coretemp-isa-0000",
            "Package id 0",
            "temp1_input",
        ),
    ),
    (
        "nvme",
        METRIC_NVME,
        "NVMe",
        (
            "nvme-pci-0100",
            "Composite",
            "temp1_input",
        ),
    ),
    (
        "acpi",
        METRIC_ACPI,
        "ACPI",
        (
            "acpitz-acpi-0",
            "temp1",
            "temp1_input",
        ),
    ),
)


# -------------------------------------------------------------
# EXTRACCIÓ SEGURA
# -------------------------------------------------------------


def _extreure_valor(
    dades: object,
    ruta: tuple[str, ...],
) -> object:
    """Recorre una ruta sense assumir una estructura vàlida."""

    valor = dades

    for clau in ruta:

        if not isinstance(valor, dict):
            return None

        if clau not in valor:
            return None

        valor = valor[clau]

    return valor


def extreure_temperatures(
    dades: object,
) -> dict[str, object]:
    """Extreu les temperatures originals dels sensors."""

    temperatures = _extreure_valor(
        dades,
        ("temperatures",),
    )

    return {
        metric: _extreure_valor(
            temperatures,
            ruta,
        )
        for _, metric, _, ruta
        in SENSORS_TEMPERATURA
    }


# -------------------------------------------------------------
# AVALUACIÓ COMUNA
# -------------------------------------------------------------


def _obtenir_aplicabilitat(
    config: dict,
) -> dict[str, bool]:
    """Determina l'aplicabilitat de cada sensor."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio(
            "Configuració de temperatures no vàlida"
        )

    enabled = config.get("enabled")

    if type(enabled) is not bool:
        raise ErrorConfiguracio(
            "temperatura.enabled ha de ser booleà"
        )

    aplicabilitat = {}

    for clau, metric, _, _ in SENSORS_TEMPERATURA:

        seccio = config.get(clau)

        if not isinstance(seccio, dict):
            raise ErrorConfiguracio(
                f"Configuració de temperatura.{clau} "
                "no vàlida"
            )

        sensor_enabled = seccio.get("enabled")

        if type(sensor_enabled) is not bool:
            raise ErrorConfiguracio(
                f"temperatura.{clau}.enabled "
                "ha de ser booleà"
            )

        aplicabilitat[metric] = (
            enabled and sensor_enabled
        )

    return aplicabilitat


def avaluar_temperatures_comu(
    dades: object,
    config: dict,
    motor: Evaluator,
) -> tuple[EvaluationResult, ...]:
    """Avalua les temperatures mitjançant el model comú."""

    aplicabilitat = _obtenir_aplicabilitat(
        config
    )

    temperatures = extreure_temperatures(
        dades
    )

    resultats = []

    for _, metric, nom, _ in SENSORS_TEMPERATURA:

        valor = temperatures[metric]

        resultat = motor.evaluate(
            metric,
            valor,
            unit="°C",
            applicable=aplicabilitat[metric],
        )

        if resultat.status is EvaluationStatus.INVALID_DATA:

            missatge = (
                f"No s'ha pogut obtenir la temperatura {nom}"
                if valor is None
                else f"Temperatura {nom}: valor invàlid"
            )

            resultat = replace(
                resultat,
                message=missatge,
            )

        elif resultat.abnormal:

            descripcio = {
                Severity.LOW: "elevada",
                Severity.MEDIUM: "molt elevada",
                Severity.HIGH: "crítica",
                Severity.CRITICAL: "extremadament elevada",
            }[resultat.severity]

            resultat = replace(
                resultat,
                message=(
                    f"Temperatura {nom} {descripcio}: "
                    f"{valor:.1f} °C"
                ),
            )

        resultats.append(resultat)

    return tuple(resultats)


# -------------------------------------------------------------
# COMPATIBILITAT LEGACY
# -------------------------------------------------------------


_METRIQUES_LEGACY = {
    METRIC_CPU: "cpu_package",
    METRIC_NVME: "nvme",
    METRIC_ACPI: "acpi",
}


def convertir_temperatures_legacy(
    resultats: tuple[EvaluationResult, ...],
    marcar,
) -> tuple[dict, dict]:
    """Converteix les temperatures al contracte legacy."""

    index = {
        resultat.metric: resultat
        for resultat in resultats
    }

    metriques = {}
    informacio = {}

    for _, metric, nom, _ in SENSORS_TEMPERATURA:

        resultat = index[metric]

        clau = _METRIQUES_LEGACY[metric]

        estat = to_legacy_metric_state(
            resultat
        )

        valor = resultat.value

        # Una dada invàlida no s'ha de publicar
        # com una temperatura numèrica vàlida.

        if resultat.status is EvaluationStatus.INVALID_DATA:

            valor = None

            marcar(
                "vermell",
                resultat.message
                or f"Temperatura {nom}: valor invàlid",
            )

        elif resultat.abnormal:

            descripcio = (
                "crítica"
                if estat == "vermell"
                else "elevada"
            )

            marcar(
                estat,
                f"Temperatura {nom} {descripcio}: "
                f"{valor:.1f} °C",
            )

        # El contracte de publicació només admet
        # temperatures numèriques finites o None.

        if (
            type(valor) not in (int, float)
            or (
                type(valor) is float
                and not isfinite(valor)
            )
        ):
            valor = None

        metriques[clau] = {
            "valor": valor,
            "estat": estat,
        }

        informacio[f"{clau}_c"] = valor

    return metriques, informacio
