"""Proves unitàries de l'avaluador de sincronització d'eines."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta

from lgt_tic_supervisor.evaluators.eines import avaluar_eines


CONFIG = {
    "enabled": True,
    "freshness": {
        "warning_hours": 30,
        "critical_hours": 48,
    },
}


def data(hores=0):
    return (datetime.now(timezone.utc) - timedelta(hours=hores)).isoformat()


def crear_eina(hores=1, resultat="ok"):
    return {
        "nom": "Antigravity IDE",
        "versio": "2.8.0",
        "resultat": resultat,
        "darrera_copia_correcta": data(hores),
        "canvis": True,
        "errors": [],
    }


def crear_dades(hores=1):
    return {
        "disponible": True,
        "error": None,
        "dades": {
            "schema_version": 1,
            "equip": "asterix",
            "resultat": "ok",
            "darrera_execucio": data(hores),
            "resum": {
                "total": 1,
                "correctes": 1,
                "errors": 0,
            },
            "eines": {
                "antigravity": crear_eina(hores),
            },
        },
    }


def crear_error_parcial():
    dades = crear_dades()

    dades["dades"]["eines"]["freecad"] = crear_eina(2, "error")

    dades["dades"]["eines"]["freecad"]["nom"] = "FreeCAD"
    dades["dades"]["resultat"] = "parcial"
    dades["dades"]["resum"]["total"] = 2
    dades["dades"]["resum"]["errors"] = 1

    return dades


def avaluar(dades, config=None):
    incidencies = []

    def marcar(nivell, missatge):
        incidencies.append((nivell, missatge))

    resultat = avaluar_eines(
        dades,
        deepcopy(CONFIG if config is None else config),
        marcar,
    )

    return resultat, incidencies


def test_sincronitzacio_correcta():
    resultat, incidencies = avaluar(crear_dades(1))

    assert resultat["estat"] == "verd"
    assert resultat["disponible"] is True
    assert resultat["resultat"] == "ok"

    assert resultat["total"] == 1
    assert resultat["correctes"] == 1
    assert resultat["errors"] == 0

    assert resultat["eines"]["antigravity"]["estat"] == "verd"

    assert not incidencies


def test_antiguitat_elevada():
    resultat, incidencies = avaluar(crear_dades(35))

    assert resultat["estat"] == "groc"
    assert resultat["disponible"] is True
    assert resultat["antiguitat_hores"] >= 35

    assert resultat["eines"]["antigravity"]["estat"] == "groc"

    assert any(nivell == "groc" for nivell, _ in incidencies)


def test_antiguitat_critica():
    resultat, incidencies = avaluar(crear_dades(50))

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is True
    assert resultat["antiguitat_hores"] >= 50

    assert resultat["eines"]["antigravity"]["estat"] == "vermell"

    assert any(nivell == "vermell" for nivell, _ in incidencies)


def test_error_global():
    dades = crear_dades()

    dades["dades"]["resultat"] = "error"
    dades["dades"]["eines"]["antigravity"]["resultat"] = "error"
    dades["dades"]["resum"]["correctes"] = 0
    dades["dades"]["resum"]["errors"] = 1

    resultat, incidencies = avaluar(dades)

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is True
    assert resultat["resultat"] == "error"

    assert resultat["total"] == 1
    assert resultat["correctes"] == 0
    assert resultat["errors"] == 1

    assert any(nivell == "vermell" for nivell, _ in incidencies)


def test_error_parcial():
    resultat, incidencies = avaluar(crear_error_parcial())

    assert resultat["estat"] == "groc"
    assert resultat["disponible"] is True
    assert resultat["resultat"] == "parcial"

    assert resultat["total"] == 2
    assert resultat["correctes"] == 1
    assert resultat["errors"] == 1

    assert resultat["eines"]["antigravity"]["estat"] == "verd"
    assert resultat["eines"]["freecad"]["estat"] == "groc"

    assert any(nivell == "groc" for nivell, _ in incidencies)


def test_eina_sense_copia_correcta():
    dades = crear_error_parcial()

    dades["dades"]["eines"]["freecad"]["darrera_copia_correcta"] = None

    resultat, incidencies = avaluar(dades)

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is True

    eina = resultat["eines"]["freecad"]

    assert eina["estat"] == "vermell"
    assert eina["darrera_copia_correcta"] is None
    assert eina["antiguitat_hores"] is None

    assert any(nivell == "vermell" for nivell, _ in incidencies)


def test_fitxer_inaccessible():
    resultat, incidencies = avaluar(
        {
            "disponible": False,
        }
    )

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is False
    assert resultat["resultat"] is None
    assert resultat["total"] == 0
    assert resultat["eines"] == {}

    assert len(incidencies) == 1
    assert incidencies[0][0] == "vermell"


def test_dades_invalides():
    resultat, incidencies = avaluar(
        {
            "disponible": True,
            "dades": {},
        }
    )

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is False
    assert resultat["resultat"] is None

    assert resultat["total"] == 0
    assert resultat["correctes"] == 0
    assert resultat["errors"] == 0
    assert resultat["eines"] == {}

    assert len(incidencies) == 1
    assert incidencies[0][0] == "vermell"


def test_supervisio_deshabilitada():
    resultat, incidencies = avaluar(
        crear_dades(),
        {"enabled": False},
    )

    assert resultat["estat"] == "none"
    assert resultat["disponible"] is False
    assert resultat["total"] == 0

    assert not incidencies


def test_copia_antiga_amb_execucio_recent():
    dades = crear_dades(1)

    dades["dades"]["eines"]["antigravity"] = crear_eina(50)

    resultat, incidencies = avaluar(dades)

    assert resultat["estat"] == "vermell"
    assert resultat["disponible"] is True

    assert resultat["antiguitat_hores"] < 30

    eina = resultat["eines"]["antigravity"]

    assert eina["estat"] == "vermell"
    assert eina["antiguitat_hores"] >= 50

    assert any(nivell == "vermell" for nivell, _ in incidencies)
