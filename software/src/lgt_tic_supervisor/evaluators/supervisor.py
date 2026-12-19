"""Avaluació de l'estat global del Supervisor LagaliaTIC."""

from collections.abc import Iterable

from lgt_tic_supervisor.evaluation.models import (
    EvaluationQuality,
    EvaluationSummary,
    ServiceEvaluation,
)
from lgt_tic_supervisor.evaluation.summary import aggregate_severity

PRIORITATS = {
    "verd": 0,
    "groc": 1,
    "vermell": 2,
}


def calcular_estat_global(estats):
    """
    Calcula l'estat global de LGT-TIC-Supervisor a partir
    dels estats dels serveis supervisats.
    """

    estat_global = "verd"

    for estat in estats:
        if estat not in PRIORITATS:
            continue

        if PRIORITATS[estat] > PRIORITATS[estat_global]:
            estat_global = estat

    return estat_global


def agregar_avaluacions(
    avaluacions: Iterable[ServiceEvaluation],
) -> EvaluationSummary:
    """Agrega els resultats comuns dels serveis supervisats."""

    serveis = tuple(avaluacions)

    if not serveis or all(
        servei.quality is EvaluationQuality.INSUFFICIENT
        for servei in serveis
    ):
        qualitat = EvaluationQuality.INSUFFICIENT
    elif all(
        servei.quality is EvaluationQuality.GOOD
        for servei in serveis
    ):
        qualitat = EvaluationQuality.GOOD
    else:
        qualitat = EvaluationQuality.PARTIAL

    return EvaluationSummary(
        severity=aggregate_severity(servei.severity for servei in serveis),
        quality=qualitat,
        available=bool(serveis) and all(servei.available for servei in serveis),
        incidents=tuple(
            incidencia
            for servei in serveis
            for incidencia in servei.incidents
        ),
    )
