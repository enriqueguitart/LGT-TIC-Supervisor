"""Proves unitàries de l'avaluador global del Supervisor."""

import pytest

from lgt_tic_supervisor.evaluators.supervisor import (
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
