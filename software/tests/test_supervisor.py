"""Proves unitàries de l'avaluador global del Supervisor."""

import pytest

from lgt_tic_supervisor.evaluation.models import (
    EvaluationResult,
    EvaluationStatus,
    Severity,
)
from lgt_tic_supervisor.evaluation.summary import build_service_evaluation
from lgt_tic_supervisor.evaluation.models import EvaluationQuality

from lgt_tic_supervisor.evaluators.supervisor import (
    agregar_avaluacions,
    calcular_estat_global,
)


@pytest.mark.parametrize(
    "estats,esperat",
    [
        pytest.param(
            ["verd"] * 6,
            "verd",
            id="funcionament_normal",
        ),
        pytest.param(
            ["verd", "groc", "verd"],
            "groc",
            id="advertencia",
        ),
        pytest.param(
            ["verd", "vermell", "verd"],
            "vermell",
            id="incidencia_critica",
        ),
        pytest.param(
            ["verd", "groc", "vermell"],
            "vermell",
            id="severitats_combinades",
        ),
        pytest.param(
            ["vermell", "groc", "verd"],
            "vermell",
            id="ordre_invers",
        ),
        pytest.param(
            ["groc", "groc"],
            "groc",
            id="tots_groc",
        ),
        pytest.param(
            ["vermell", "vermell"],
            "vermell",
            id="tots_vermell",
        ),
        pytest.param(
            ["verd", "none"],
            "verd",
            id="servei_deshabilitat",
        ),
        pytest.param(
            ["verd", "desconegut"],
            "verd",
            id="estat_desconegut",
        ),
        pytest.param(
            [],
            "verd",
            id="llista_buida",
        ),
        pytest.param(
            ["none", "desconegut"],
            "verd",
            id="sense_estats_valids",
        ),
        pytest.param(
            ["none", "vermell", "desconegut"],
            "vermell",
            id="incidencia_amb_estats_desconeguts",
        ),
    ],
)
def test_calcular_estat_global(estats, esperat):
    assert calcular_estat_global(estats) == esperat


def crear_avaluacio(
    servei,
    severitat=Severity.NORMAL,
    *,
    parcial=False,
    disponible=True,
):
    resultats = []
    if severitat is not None:
        resultats.append(EvaluationResult(
            metric=f"{servei}.metrica",
            value=42,
            status=EvaluationStatus.EVALUATED,
            severity=severitat,
        ))
    if parcial:
        resultats.append(EvaluationResult(
            metric=f"{servei}.invalida",
            value=None,
            status=EvaluationStatus.INVALID_DATA,
        ))
    return build_service_evaluation(
        service=servei,
        results=resultats,
        available=disponible,
    )


@pytest.mark.parametrize("severitat", tuple(Severity))
def test_agregacio_severitat(severitat):
    serveis = (
        crear_avaluacio("a"),
        crear_avaluacio("b", severitat),
    )
    resum = agregar_avaluacions(iter(serveis))
    assert resum.severity is severitat
    assert resum.quality is EvaluationQuality.GOOD
    assert resum.available is True
    assert resum.incidents == serveis[1].incidents


@pytest.mark.parametrize(
    "serveis,qualitat,disponible,severitat",
    [
        (
            (crear_avaluacio("a", parcial=True), crear_avaluacio("b")),
            EvaluationQuality.PARTIAL, True, Severity.NORMAL,
        ),
        (
            (crear_avaluacio("a"), crear_avaluacio("b", None)),
            EvaluationQuality.PARTIAL, True, Severity.NORMAL,
        ),
        (
            (crear_avaluacio("a"), crear_avaluacio("b", None, disponible=False)),
            EvaluationQuality.PARTIAL, False, Severity.NORMAL,
        ),
        (
            (crear_avaluacio("a", None, disponible=False),
             crear_avaluacio("b", None, disponible=False)),
            EvaluationQuality.INSUFFICIENT, False, None,
        ),
        (
            (crear_avaluacio("a", None), crear_avaluacio("b", None)),
            EvaluationQuality.INSUFFICIENT, True, None,
        ),
        ((), EvaluationQuality.INSUFFICIENT, False, None),
    ],
)
def test_agregacio_qualitat(serveis, qualitat, disponible, severitat):
    resum = agregar_avaluacions(serveis)
    assert resum.quality is qualitat
    assert resum.available is disponible
    assert resum.severity is severitat
    assert resum.incidents == ()


def test_agregacio_incidencies():
    serveis = (
        crear_avaluacio("a", Severity.LOW),
        crear_avaluacio("b", Severity.CRITICAL, parcial=True),
    )
    resum = agregar_avaluacions(serveis)
    assert resum.severity is Severity.CRITICAL
    assert resum.quality is EvaluationQuality.PARTIAL
    assert resum.incidents == serveis[0].incidents + serveis[1].incidents
