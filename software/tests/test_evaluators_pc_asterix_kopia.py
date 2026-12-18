"""Proves de l'avaluació de Kopia del PC Asterix."""

from copy import deepcopy
from dataclasses import FrozenInstanceError

import pytest

from lgt_tic_supervisor.evaluators.pc_asterix_kopia import (
    SnapshotKopia,
    ErrorSnapshotKopia,
    ValidacioKopia,
    validar_dades_kopia,
)


# -------------------------------------------------------------
# DADES DE PROVA
# -------------------------------------------------------------


def crear_snapshot(
    snapshot_id="snapshot-01",
    path="/home/enric/Personal",
    start_time="2026-12-18T08:00:00.02168954Z",
):
    return {
        "id": snapshot_id,
        "source": {
            "host": "asterix",
            "userName": "enric",
            "path": path,
        },
        "startTime": start_time,
        "endTime": "2026-12-18T08:00:01Z",
        "description": "",
        "stats": {
            "errorCount": 0,
            "ignoredErrorCount": 0,
        },
        "rootEntry": {
            "summ": {
                "numFailed": 0,
            },
        },
        "retentionReason": ["latest-1"],
    }


def crear_dades():
    return {
        "versio": "0.23.1",
        "snapshots": [
            crear_snapshot(),
            crear_snapshot(
                snapshot_id="snapshot-02",
                path="/home/enric/Projectes",
            ),
        ],
    }


@pytest.fixture
def dades():
    return crear_dades()


# -------------------------------------------------------------
# VALIDACIÓ CORRECTA
# -------------------------------------------------------------


def test_validacio_correcta(dades):
    resultat = validar_dades_kopia(dades)

    assert isinstance(resultat, ValidacioKopia)

    assert resultat.disponible is True
    assert resultat.total == 2
    assert len(resultat.snapshots) == 2
    assert not resultat.errors
    assert resultat.error is None


def test_contingut_snapshot(dades):
    resultat = validar_dades_kopia(dades)

    assert resultat.snapshots[0] == SnapshotKopia(
        snapshot_id="snapshot-01",
        path="/home/enric/Personal",
        start_time="2026-12-18T08:00:00.02168954Z",
    )


def test_llista_buida():
    resultat = validar_dades_kopia({
        "snapshots": [],
    })

    assert resultat.disponible is True
    assert resultat.total == 0
    assert not resultat.snapshots
    assert not resultat.errors
    assert resultat.error is None


def test_camps_minims():
    resultat = validar_dades_kopia({
        "snapshots": [
            {
                "id": "snapshot-01",
                "source": {
                    "path": "/backup",
                },
                "startTime": "2026-12-18T08:00:00Z",
            },
        ],
    })

    assert resultat.disponible
    assert len(resultat.snapshots) == 1
    assert not resultat.errors


@pytest.mark.parametrize(
    "versio",
    [None, "", 42, [], {}, "0.23.1"],
)
def test_versio_informativa(dades, versio):
    dades["versio"] = versio

    resultat = validar_dades_kopia(dades)

    assert resultat.disponible
    assert len(resultat.snapshots) == 2
    assert not resultat.errors


def test_preserva_ordre(dades):
    resultat = validar_dades_kopia(dades)

    assert tuple(
        s.snapshot_id
        for s in resultat.snapshots
    ) == (
        "snapshot-01",
        "snapshot-02",
    )


def test_no_modifica_dades(dades):
    originals = deepcopy(dades)

    validar_dades_kopia(dades)

    assert dades == originals


# -------------------------------------------------------------
# DOCUMENT GLOBAL INCORRECTE
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [None, [], (), "", "invalid", 42, True, False],
)
def test_document_invalid(dades):
    resultat = validar_dades_kopia(dades)

    assert not resultat.disponible
    assert resultat.total == 0
    assert not resultat.snapshots
    assert not resultat.errors
    assert resultat.error


@pytest.mark.parametrize(
    "snapshots",
    [None, {}, (), "", "invalid", 42, True, False],
)
def test_llista_invalida(snapshots):
    resultat = validar_dades_kopia({
        "snapshots": snapshots,
    })

    assert not resultat.disponible
    assert resultat.total == 0
    assert not resultat.snapshots
    assert not resultat.errors
    assert resultat.error


def test_llista_absent():
    resultat = validar_dades_kopia({})

    assert not resultat.disponible
    assert resultat.error


# -------------------------------------------------------------
# SNAPSHOTS INCORRECTES
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "snapshot",
    [None, [], (), "", "invalid", 42, True, False],
)
def test_snapshot_invalid(snapshot):
    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert resultat.disponible
    assert resultat.total == 1
    assert not resultat.snapshots
    assert len(resultat.errors) == 1

    error = resultat.errors[0]

    assert isinstance(error, ErrorSnapshotKopia)
    assert error.index == 0
    assert error.path is None
    assert error.snapshot_id is None
    assert error.message


VALORS_INVALIDS = [
    None,
    "",
    "   ",
    "\t\n",
    0,
    42,
    True,
    False,
    [],
    {},
    (),
]


@pytest.mark.parametrize(
    "valor",
    VALORS_INVALIDS,
)
def test_id_invalid(valor):
    snapshot = crear_snapshot()
    snapshot["id"] = valor

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1

    error = resultat.errors[0]

    assert error.snapshot_id is None
    assert error.path == "/home/enric/Personal"
    assert "id" in error.message


@pytest.mark.parametrize(
    "valor",
    VALORS_INVALIDS,
)
def test_path_invalid(valor):
    snapshot = crear_snapshot()
    snapshot["source"]["path"] = valor

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1

    error = resultat.errors[0]

    assert error.path is None
    assert error.snapshot_id == "snapshot-01"
    assert "source.path" in error.message


@pytest.mark.parametrize(
    "valor",
    VALORS_INVALIDS,
)
def test_start_time_invalid(valor):
    snapshot = crear_snapshot()
    snapshot["startTime"] = valor

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1

    error = resultat.errors[0]

    assert error.path == "/home/enric/Personal"
    assert error.snapshot_id == "snapshot-01"
    assert "startTime" in error.message


@pytest.mark.parametrize(
    "source",
    [None, [], (), "", "invalid", 42, True, False],
)
def test_source_invalid(source):
    snapshot = crear_snapshot()
    snapshot["source"] = source

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1

    error = resultat.errors[0]

    assert error.path is None
    assert error.snapshot_id == "snapshot-01"
    assert "source" in error.message


@pytest.mark.parametrize(
    "camp",
    ["id", "source", "startTime"],
)
def test_camp_obligatori_absent(camp):
    snapshot = crear_snapshot()

    del snapshot[camp]

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1
    assert camp in resultat.errors[0].message


def test_path_absent():
    snapshot = crear_snapshot()

    del snapshot["source"]["path"]

    resultat = validar_dades_kopia({
        "snapshots": [snapshot],
    })

    assert not resultat.snapshots
    assert len(resultat.errors) == 1
    assert "source.path" in resultat.errors[0].message


def test_errors_simultanis():
    resultat = validar_dades_kopia({
        "snapshots": [{}],
    })

    error = resultat.errors[0]

    assert "id" in error.message
    assert "source" in error.message
    assert "startTime" in error.message


# -------------------------------------------------------------
# VALIDACIÓ PARCIAL
# -------------------------------------------------------------


def test_validacio_parcial(dades):
    dades["snapshots"].insert(1, None)

    resultat = validar_dades_kopia(dades)

    assert resultat.disponible
    assert resultat.total == 3
    assert len(resultat.snapshots) == 2
    assert len(resultat.errors) == 1
    assert resultat.errors[0].index == 1
    assert resultat.error is None


def test_tots_snapshots_invalids():
    resultat = validar_dades_kopia({
        "snapshots": [None, {}, False],
    })

    assert resultat.disponible
    assert resultat.total == 3
    assert not resultat.snapshots
    assert len(resultat.errors) == 3


def test_origen_amb_snapshots_invalids(dades):
    dades["snapshots"][1]["startTime"] = None

    resultat = validar_dades_kopia(dades)

    assert len(resultat.snapshots) == 1
    assert len(resultat.errors) == 1

    assert resultat.errors[0].path == (
        "/home/enric/Projectes"
    )


def test_diversos_snapshots_mateix_origen():
    resultat = validar_dades_kopia({
        "snapshots": [
            crear_snapshot("snapshot-01"),
            crear_snapshot("snapshot-02"),
            crear_snapshot("snapshot-03"),
        ],
    })

    assert resultat.total == 3
    assert len(resultat.snapshots) == 3
    assert not resultat.errors


def test_preserva_index_errors(dades):
    dades["snapshots"].insert(0, None)
    dades["snapshots"].append({})

    resultat = validar_dades_kopia(dades)

    assert tuple(
        error.index
        for error in resultat.errors
    ) == (0, 3)


def test_comptabilitat_snapshots(dades):
    dades["snapshots"].extend([
        None,
        {},
        crear_snapshot("snapshot-03"),
    ])

    resultat = validar_dades_kopia(dades)

    assert resultat.total == (
        len(resultat.snapshots)
        + len(resultat.errors)
    )


# -------------------------------------------------------------
# SEPARACIÓ DE LA VALIDACIÓ TEMPORAL
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "timestamp",
    [
        "invalid",
        "2026-12-18",
        "2026-12-18T08:00:00",
        "2099-01-01T00:00:00Z",
        "2026-12-18T08:00:00.123456789Z",
        "2026-12-18T09:00:00+01:00",
    ],
)
def test_timestamp_pendent_validacio_temporal(
    timestamp,
):
    resultat = validar_dades_kopia({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp,
            ),
        ],
    })

    assert len(resultat.snapshots) == 1
    assert not resultat.errors

    assert resultat.snapshots[0].start_time == timestamp


# -------------------------------------------------------------
# IMMUTABILITAT
# -------------------------------------------------------------


def test_snapshot_immutable(dades):
    resultat = validar_dades_kopia(dades)

    with pytest.raises(FrozenInstanceError):
        resultat.snapshots[0].path = "/altre"


def test_error_immutable():
    resultat = validar_dades_kopia({
        "snapshots": [None],
    })

    with pytest.raises(FrozenInstanceError):
        resultat.errors[0].index = 42


def test_validacio_immutable(dades):
    resultat = validar_dades_kopia(dades)

    with pytest.raises(FrozenInstanceError):
        resultat.total = 42


def test_resultats_independents(dades):
    resultat = validar_dades_kopia(dades)

    dades["snapshots"][0]["source"]["path"] = "/altre"

    assert resultat.snapshots[0].path == (
        "/home/enric/Personal"
    )


# -------------------------------------------------------------
# SELECCIÓ I TRACTAMENT TEMPORAL
# -------------------------------------------------------------


from datetime import datetime, timezone, timedelta

from lgt_tic_supervisor.evaluators.pc_asterix_kopia import (
    OrigenKopia,
    SeleccioKopia,
    seleccionar_snapshots_kopia,
)


NOW = datetime(
    2026, 12, 18, 12, 0,
    tzinfo=timezone.utc,
)

PERSONAL = "/home/enric/Personal"
PROJECTES = "/home/enric/Projectes"


def timestamp(hores):
    return (
        NOW - timedelta(hours=hores)
    ).isoformat()


def seleccionar(dades, *, now=NOW):
    return seleccionar_snapshots_kopia(
        validar_dades_kopia(dades),
        now=now,
    )



def indexar_origens(resultat):
    return {
        origen.path: origen
        for origen in resultat.origens
    }


# -------------------------------------------------------------
# SELECCIÓ CORRECTA
# -------------------------------------------------------------


def test_seleccio_correcta(dades):
    resultat = seleccionar(dades)

    assert isinstance(resultat, SeleccioKopia)
    assert resultat.disponible
    assert resultat.total == 2
    assert resultat.valids == 2
    assert len(resultat.origens) == 2
    assert not resultat.errors
    assert not resultat.origens_invalids
    assert resultat.error is None


def test_contingut_origen():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(4),
            ),
        ],
    })

    assert resultat.origens[0] == OrigenKopia(
        path=PERSONAL,
        snapshot_id="snapshot-01",
        moment=NOW - timedelta(hours=4),
        age_hours=4.0,
    )


@pytest.mark.parametrize(
    "hores",
    [
        0,
        0.001,
        1,
        5.999,
        6,
        6.999,
        7,
        7.999,
        8,
        11.999,
        12,
        24,
        168,
        720,
    ],
)
def test_precisio_antiguitat(hores):
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(hores),
            ),
        ],
    })

    assert resultat.origens[0].age_hours == (
        pytest.approx(hores, abs=1e-9)
    )


def test_snapshot_mes_recent():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "antic",
                start_time=timestamp(12),
            ),
            crear_snapshot(
                "recent",
                start_time=timestamp(2),
            ),
            crear_snapshot(
                "intermedi",
                start_time=timestamp(6),
            ),
        ],
    })

    assert resultat.total == 3
    assert resultat.valids == 3
    assert len(resultat.origens) == 1

    assert resultat.origens[0].snapshot_id == (
        "recent"
    )

    assert resultat.origens[0].age_hours == 2


def test_seleccio_independent_ordre():
    snapshots = [
        crear_snapshot(
            "antic",
            start_time=timestamp(12),
        ),
        crear_snapshot(
            "recent",
            start_time=timestamp(2),
        ),
    ]

    primer = seleccionar({
        "snapshots": snapshots,
    })

    segon = seleccionar({
        "snapshots": list(reversed(snapshots)),
    })

    assert primer == segon


def test_seleccio_diversos_origens():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "personal-antic",
                PERSONAL,
                timestamp(12),
            ),
            crear_snapshot(
                "projectes-antic",
                PROJECTES,
                timestamp(24),
            ),
            crear_snapshot(
                "personal-recent",
                PERSONAL,
                timestamp(3),
            ),
            crear_snapshot(
                "projectes-recent",
                PROJECTES,
                timestamp(5),
            ),
        ],
    })

    origens = indexar_origens(resultat)

    assert resultat.valids == 4
    assert len(origens) == 2

    assert origens[PERSONAL].snapshot_id == (
        "personal-recent"
    )

    assert origens[PERSONAL].age_hours == 3

    assert origens[PROJECTES].snapshot_id == (
        "projectes-recent"
    )

    assert origens[PROJECTES].age_hours == 5


def test_timestamps_identics():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "primer",
                start_time=timestamp(4),
            ),
            crear_snapshot(
                "segon",
                start_time=timestamp(4),
            ),
        ],
    })

    assert resultat.valids == 2

    assert resultat.origens[0].snapshot_id == (
        "primer"
    )


# -------------------------------------------------------------
# ZONES HORÀRIES I PRECISIÓ
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        "2026-12-18T08:00:00Z",
        "2026-12-18T08:00:00+00:00",
        "2026-12-18T09:00:00+01:00",
        "2026-12-18T10:00:00+02:00",
        "2026-12-18T03:00:00-05:00",
        "2026-12-18T13:30:00+05:30",
    ],
)
def test_normalitzacio_utc(valor):
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=valor,
            ),
        ],
    })

    origen = resultat.origens[0]

    assert origen.age_hours == 4
    assert origen.moment.tzinfo == timezone.utc

    assert origen.moment == (
        NOW - timedelta(hours=4)
    )


@pytest.mark.parametrize(
    "fraccio,microsegons",
    [
        ("1", 100000),
        ("123", 123000),
        ("123456", 123456),
        ("12345678", 123456),
        ("123456789", 123456),
    ],
)
def test_precisio_timestamp_kopia(
    fraccio, microsegons,
):
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=(
                    "2026-12-18T08:00:00."
                    f"{fraccio}Z"
                ),
            ),
        ],
    })

    assert resultat.valids == 1

    assert resultat.origens[0].moment.microsecond == (
        microsegons
    )


def test_seleccio_comparacio_utc():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "antic",
                start_time="2026-12-18T10:00:00+03:00",
            ),
            crear_snapshot(
                "recent",
                start_time="2026-12-18T08:00:00Z",
            ),
        ],
    })

    assert resultat.origens[0].snapshot_id == (
        "recent"
    )


# -------------------------------------------------------------
# TIMESTAMPS INVALIDS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "valor",
    [
        "invalid",
        "2026-12-18",
        "2026-12-18T08:00:00",
        "2026-13-18T08:00:00Z",
        "2026-12-32T08:00:00Z",
        "2026-12-18T25:00:00Z",
        "2026-12-18T08:70:00Z",
        "2026-12-18T08:00:70Z",
        "2026-12-18T08:00:00+25:00",
        "2099-01-01T00:00:00Z",
    ],
)
def test_timestamp_temporal_invalid(valor):
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=valor,
            ),
        ],
    })

    assert resultat.disponible
    assert resultat.total == 1
    assert resultat.valids == 0
    assert not resultat.origens
    assert len(resultat.errors) == 1

    assert resultat.origens_invalids == (
        PERSONAL,
    )

    assert resultat.errors[0].path == PERSONAL
    assert resultat.errors[0].snapshot_id == "snapshot-01"
    assert "startTime" in resultat.errors[0].message


@pytest.mark.parametrize(
    "segons",
    [0.000001, 0.1, 1, 60, 3600, 86400],
)
def test_timestamp_futur(segons):
    futur = (
        NOW + timedelta(seconds=segons)
    ).isoformat()

    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=futur,
            ),
        ],
    })

    assert resultat.valids == 0
    assert not resultat.origens
    assert len(resultat.errors) == 1


def test_timestamp_exactament_now():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                start_time=NOW.isoformat(),
            ),
        ],
    })

    assert resultat.valids == 1
    assert resultat.origens[0].age_hours == 0


# -------------------------------------------------------------
# VALIDACIÓ PARCIAL
# -------------------------------------------------------------


def test_recupera_snapshot_valid():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "valid",
                start_time=timestamp(4),
            ),
            crear_snapshot(
                "invalid",
                start_time="invalid",
            ),
        ],
    })

    assert resultat.total == 2
    assert resultat.valids == 1
    assert len(resultat.errors) == 1

    assert resultat.origens[0].snapshot_id == (
        "valid"
    )

    assert not resultat.origens_invalids


def test_snapshot_futur_no_substitueix_valid():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "valid",
                start_time=timestamp(4),
            ),
            crear_snapshot(
                "futur",
                start_time=timestamp(-1),
            ),
        ],
    })

    assert resultat.valids == 1
    assert len(resultat.errors) == 1

    assert resultat.origens[0].snapshot_id == (
        "valid"
    )


def test_origen_exclusivament_invalid():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "valid",
                PERSONAL,
                timestamp(4),
            ),
            crear_snapshot(
                "invalid",
                PROJECTES,
                "invalid",
            ),
        ],
    })

    assert len(resultat.origens) == 1

    assert resultat.origens_invalids == (
        PROJECTES,
    )


def test_origens_invalids_sense_duplicats():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "invalid-01",
                PROJECTES,
                "invalid",
            ),
            crear_snapshot(
                "invalid-02",
                PROJECTES,
                None,
            ),
        ],
    })

    assert resultat.valids == 0
    assert len(resultat.errors) == 2

    assert resultat.origens_invalids == (
        PROJECTES,
    )


def test_combina_errors_estructurals_temporals():
    resultat = seleccionar({
        "snapshots": [
            None,
            crear_snapshot(
                "invalid-temporal",
                start_time="invalid",
            ),
            crear_snapshot(
                "valid",
                start_time=timestamp(4),
            ),
            {},
        ],
    })

    assert resultat.total == 4
    assert resultat.valids == 1
    assert len(resultat.errors) == 3

    assert tuple(
        error.index
        for error in resultat.errors
    ) == (0, 1, 3)


def test_comptabilitat_temporal():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "valid-01",
                start_time=timestamp(8),
            ),
            crear_snapshot(
                "valid-02",
                start_time=timestamp(4),
            ),
            crear_snapshot(
                "invalid",
                start_time="invalid",
            ),
            None,
        ],
    })

    assert resultat.total == (
        resultat.valids
        + len(resultat.errors)
    )

    assert len(resultat.origens) == 1


def test_error_sense_origen():
    resultat = seleccionar({
        "snapshots": [None, {}],
    })

    assert resultat.valids == 0
    assert len(resultat.errors) == 2
    assert not resultat.origens
    assert not resultat.origens_invalids


# -------------------------------------------------------------
# DISPONIBILITAT I LLISTA BUIDA
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [None, {}, [], {"snapshots": None}],
)
def test_seleccio_document_invalid(dades):
    resultat = seleccionar(dades)

    assert not resultat.disponible
    assert resultat.error
    assert resultat.total == 0
    assert resultat.valids == 0
    assert not resultat.origens


def test_seleccio_llista_buida():
    resultat = seleccionar({
        "snapshots": [],
    })

    assert resultat.disponible
    assert resultat.total == 0
    assert resultat.valids == 0
    assert not resultat.origens
    assert not resultat.errors
    assert resultat.error is None


# -------------------------------------------------------------
# REFERÈNCIA TEMPORAL I INTEGRITAT
# -------------------------------------------------------------


def test_referencia_temporal_injectable():
    dades = {
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(4),
            ),
        ],
    }

    primer = seleccionar(
        dades,
        now=NOW,
    )

    segon = seleccionar(
        dades,
        now=NOW + timedelta(hours=2),
    )

    assert primer.origens[0].age_hours == 4
    assert segon.origens[0].age_hours == 6


def test_referencia_sense_zona_horaria(dades):
    with pytest.raises(ValueError):
        seleccionar(
            dades,
            now=NOW.replace(tzinfo=None),
        )


def test_mateixa_referencia_tots_origens():
    resultat = seleccionar({
        "snapshots": [
            crear_snapshot(
                "personal",
                PERSONAL,
                timestamp(4),
            ),
            crear_snapshot(
                "projectes",
                PROJECTES,
                timestamp(4),
            ),
        ],
    })

    assert all(
        origen.age_hours == 4
        for origen in resultat.origens
    )


def test_index_original_snapshots(dades):
    dades["snapshots"].insert(0, None)

    resultat = validar_dades_kopia(dades)

    assert tuple(
        snapshot.index
        for snapshot in resultat.snapshots
    ) == (1, 2)


def test_seleccio_no_modifica_validacio(dades):
    validacio = validar_dades_kopia(dades)
    original = deepcopy(validacio)

    seleccionar_snapshots_kopia(
        validacio,
        now=NOW,
    )

    assert validacio == original


def test_origen_immutable(dades):
    resultat = seleccionar(dades)

    with pytest.raises(FrozenInstanceError):
        resultat.origens[0].age_hours = 42


def test_seleccio_immutable(dades):
    resultat = seleccionar(dades)

    with pytest.raises(FrozenInstanceError):
        resultat.valids = 42


# -------------------------------------------------------------
# AVALUACIÓ MITJANÇANT EL MOTOR COMÚ
# -------------------------------------------------------------


from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)
from lgt_tic_supervisor.evaluation import (
    EvaluationQuality,
    EvaluationStatus,
    Evaluator,
    Severity,
    build_service_evaluation,
)
from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_KOPIA_STATUS,
    METRIC_KOPIA_AGE,
    construir_regles_pc_asterix,
)
from lgt_tic_supervisor.evaluators.pc_asterix_kopia import (
    ResultatKopia,
    avaluar_kopia_comu,
)


@pytest.fixture
def config_pc():
    return {
        "servei": "pc-asterix",
        "temperatura": {
            "enabled": True,
            "cpu": {
                "enabled": True,
                "low": 80,
                "medium": 90,
                "high": 100,
                "critical": 105,
            },
            "nvme": {
                "enabled": True,
                "low": 60,
                "medium": 65,
                "high": 70,
                "critical": 80,
            },
            "acpi": {
                "enabled": True,
                "low": 50,
                "medium": 55,
                "high": 60,
                "critical": 70,
            },
        },
        "kopia": {
            "enabled": True,
            "freshness": {
                "low_hours": 6,
                "medium_hours": 7,
                "high_hours": 8,
                "critical_hours": 12,
            },
        },
        "eines": {
            "enabled": True,
            "freshness": {
                "low_hours": 30,
                "medium_hours": 36,
                "high_hours": 48,
                "critical_hours": 72,
            },
        },
    }


@pytest.fixture
def motor(config_pc):
    return Evaluator(
        construir_regles_pc_asterix(
            config_pc
        )
    )


def avaluar(
    dades,
    motor,
    *,
    enabled=True,
    now=NOW,
):
    return avaluar_kopia_comu(
        dades,
        motor,
        enabled=enabled,
        now=now,
    )


def indexar_resultats(resultat):
    return {
        (r.metric, r.instance): r
        for r in resultat.results
    }


def resumir(resultat):
    return build_service_evaluation(
        service="kopia",
        results=resultat.results,
        available=resultat.disponible,
    )


# -------------------------------------------------------------
# AVALUACIÓ CORRECTA
# -------------------------------------------------------------


def test_avaluacio_comuna_correcta(dades, motor):
    resultat = avaluar(dades, motor)

    assert isinstance(resultat, ResultatKopia)
    assert resultat.disponible
    assert len(resultat.results) == 3
    assert resultat.seleccio is not None

    assert all(
        r.status is EvaluationStatus.EVALUATED
        for r in resultat.results
    )

    assert all(
        r.severity is Severity.NORMAL
        for r in resultat.results
    )


def test_estat_global_correcte(dades, motor):
    resultat = avaluar(dades, motor)

    estat = indexar_resultats(resultat)[
        (METRIC_KOPIA_STATUS, None)
    ]

    assert estat.value == "ok"
    assert estat.severity is Severity.NORMAL
    assert estat.instance is None


def test_instancies_dinamiques(dades, motor):
    resultat = avaluar(dades, motor)

    index = indexar_resultats(resultat)

    assert set(index) == {
        (METRIC_KOPIA_STATUS, None),
        (METRIC_KOPIA_AGE, PERSONAL),
        (METRIC_KOPIA_AGE, PROJECTES),
    }

    assert index[
        (METRIC_KOPIA_AGE, PERSONAL)
    ].unit == "h"


def test_resum_correcte(dades, motor):
    resum = resumir(
        avaluar(dades, motor)
    )

    assert resum.available
    assert resum.quality is EvaluationQuality.GOOD
    assert resum.severity is Severity.NORMAL
    assert not resum.incidents


# -------------------------------------------------------------
# LLINDARS DE FRESCOR
# -------------------------------------------------------------


CASOS_FRESCOR = [
    (0, Severity.NORMAL),
    (1, Severity.NORMAL),
    (5.999, Severity.NORMAL),
    (6, Severity.LOW),
    (6.999, Severity.LOW),
    (7, Severity.MEDIUM),
    (7.999, Severity.MEDIUM),
    (8, Severity.HIGH),
    (11.999, Severity.HIGH),
    (12, Severity.CRITICAL),
    (24, Severity.CRITICAL),
    (168, Severity.CRITICAL),
]


@pytest.mark.parametrize(
    "path",
    [PERSONAL, PROJECTES],
)
@pytest.mark.parametrize(
    "hores,severitat",
    CASOS_FRESCOR,
)
def test_llindars_frescor(
    motor, path, hores, severitat,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                path=path,
                start_time=timestamp(hores),
            ),
        ],
    }, motor)

    r = indexar_resultats(resultat)[
        (METRIC_KOPIA_AGE, path)
    ]

    assert r.status is EvaluationStatus.EVALUATED
    assert r.severity is severitat
    assert r.value == pytest.approx(hores)
    assert r.unit == "h"

    resum = resumir(resultat)

    assert resum.severity is severitat
    assert resum.quality is EvaluationQuality.GOOD

    assert len(resum.incidents) == (
        0 if severitat is Severity.NORMAL
        else 1
    )


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (6, Severity.LOW),
        (7, Severity.MEDIUM),
        (8, Severity.HIGH),
        (12, Severity.CRITICAL),
    ],
)
def test_missatge_incidencia(
    motor, hores, severitat,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(hores),
            ),
        ],
    }, motor)

    incidencia = resumir(resultat).incidents[0]

    assert incidencia.severity is severitat
    assert incidencia.metric == METRIC_KOPIA_AGE
    assert incidencia.instance == PERSONAL

    assert incidencia.message == (
        f"Backup Kopia de {PERSONAL} "
        f"fa {hores:.1f} hores"
    )


def test_agregacio_diversos_origens(motor):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "personal",
                PERSONAL,
                timestamp(6),
            ),
            crear_snapshot(
                "projectes",
                PROJECTES,
                timestamp(12),
            ),
        ],
    }, motor)

    resum = resumir(resultat)

    assert resum.severity is Severity.CRITICAL
    assert resum.quality is EvaluationQuality.GOOD
    assert len(resum.incidents) == 2


def test_avaluacio_snapshot_mes_recent(motor):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "antic",
                start_time=timestamp(24),
            ),
            crear_snapshot(
                "recent",
                start_time=timestamp(2),
            ),
        ],
    }, motor)

    assert resumir(resultat).severity is Severity.NORMAL

    assert resultat.seleccio.valids == 2

    assert resultat.seleccio.origens[
        0
    ].snapshot_id == "recent"


# -------------------------------------------------------------
# LLISTA BUIDA
# -------------------------------------------------------------


def test_llista_buida_avaluacio(motor):
    resultat = avaluar({
        "snapshots": [],
    }, motor)

    assert resultat.disponible
    assert len(resultat.results) == 1

    r = resultat.results[0]

    assert r.metric == METRIC_KOPIA_STATUS
    assert r.value == "empty"
    assert r.status is EvaluationStatus.EVALUATED
    assert r.severity is Severity.HIGH

    resum = resumir(resultat)

    assert resum.quality is EvaluationQuality.GOOD
    assert resum.severity is Severity.HIGH

    assert len(resum.incidents) == 1

    assert resum.incidents[0].message == (
        "Kopia no ha retornat cap snapshot"
    )


# -------------------------------------------------------------
# DOCUMENT INCORRECTE
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [
        None,
        {},
        [],
        (),
        "",
        42,
        True,
        {"snapshots": None},
        {"snapshots": {}},
        {"snapshots": "invalid"},
    ],
)
def test_document_invalid_avaluacio(dades, motor):
    resultat = avaluar(dades, motor)

    assert not resultat.disponible
    assert len(resultat.results) == 1

    r = resultat.results[0]

    assert r.status is EvaluationStatus.INVALID_DATA
    assert r.severity is None
    assert r.message

    resum = resumir(resultat)

    assert not resum.available

    assert resum.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert resum.severity is None
    assert not resum.incidents


# -------------------------------------------------------------
# QUALITAT PARCIAL
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (4, Severity.NORMAL),
        (6, Severity.LOW),
        (7, Severity.MEDIUM),
        (8, Severity.HIGH),
        (12, Severity.CRITICAL),
    ],
)
def test_qualitat_parcial(
    motor, hores, severitat,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "valid",
                start_time=timestamp(hores),
            ),
            crear_snapshot(
                "invalid",
                start_time="invalid",
            ),
        ],
    }, motor)

    index = indexar_resultats(resultat)

    estat = index[
        (METRIC_KOPIA_STATUS, None)
    ]

    assert estat.status is EvaluationStatus.INVALID_DATA
    assert estat.severity is None

    assert "1 snapshots invàlids de 2" in (
        estat.message
    )

    assert index[
        (METRIC_KOPIA_AGE, PERSONAL)
    ].severity is severitat

    resum = resumir(resultat)

    assert resum.available
    assert resum.quality is EvaluationQuality.PARTIAL
    assert resum.severity is severitat

    assert len(resum.incidents) == (
        0 if severitat is Severity.NORMAL
        else 1
    )


def test_origen_sense_snapshots_valids(motor):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "valid",
                PERSONAL,
                timestamp(4),
            ),
            crear_snapshot(
                "invalid",
                PROJECTES,
                "invalid",
            ),
        ],
    }, motor)

    index = indexar_resultats(resultat)

    r = index[
        (METRIC_KOPIA_AGE, PROJECTES)
    ]

    assert r.status is EvaluationStatus.INVALID_DATA
    assert r.severity is None
    assert r.value is None
    assert r.unit == "h"
    assert PROJECTES in r.message

    resum = resumir(resultat)

    assert resum.quality is EvaluationQuality.PARTIAL
    assert resum.severity is Severity.NORMAL
    assert not resum.incidents


@pytest.mark.parametrize(
    "snapshot",
    [
        None,
        {},
        crear_snapshot(start_time=None),
        crear_snapshot(start_time="invalid"),
        crear_snapshot(
            start_time="2099-01-01T00:00:00Z",
        ),
    ],
)
def test_tots_snapshots_invalids_avaluacio(
    motor, snapshot,
):
    resultat = avaluar({
        "snapshots": [snapshot],
    }, motor)

    assert resultat.disponible

    assert all(
        r.status is EvaluationStatus.INVALID_DATA
        for r in resultat.results
    )

    resum = resumir(resultat)

    assert resum.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert resum.severity is None
    assert not resum.incidents


def test_errors_historics_preservats(motor):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "invalid-01",
                start_time="invalid",
            ),
            crear_snapshot(
                "invalid-02",
                start_time=None,
            ),
            crear_snapshot(
                "valid",
                start_time=timestamp(4),
            ),
        ],
    }, motor)

    assert len(resultat.results) == 2

    assert len(
        resultat.seleccio.errors
    ) == 2

    assert resumir(
        resultat
    ).quality is EvaluationQuality.PARTIAL


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [
        None,
        {},
        {"snapshots": []},
        {"snapshots": [None]},
        crear_dades(),
    ],
)
def test_kopia_deshabilitat(dades, motor):
    resultat = avaluar(
        dades,
        motor,
        enabled=False,
    )

    assert not resultat.disponible
    assert resultat.seleccio is None
    assert len(resultat.results) == 1

    r = resultat.results[0]

    assert r.status is (
        EvaluationStatus.NOT_APPLICABLE
    )

    assert r.severity is None

    resum = resumir(resultat)

    assert resum.severity is None

    assert resum.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert not resum.incidents


@pytest.mark.parametrize(
    "enabled",
    [None, 0, 1, "", "true", [], {}],
)
def test_enabled_invalid(dades, motor, enabled):
    with pytest.raises(ErrorConfiguracio):
        avaluar(
            dades,
            motor,
            enabled=enabled,
        )


# -------------------------------------------------------------
# LLINDARS PERSONALITZATS
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (0.999, Severity.NORMAL),
        (1, Severity.LOW),
        (1.999, Severity.LOW),
        (2, Severity.MEDIUM),
        (2.999, Severity.MEDIUM),
        (3, Severity.HIGH),
        (3.999, Severity.HIGH),
        (4, Severity.CRITICAL),
    ],
)
def test_frescor_personalitzada(
    config_pc, hores, severitat,
):
    config_pc["kopia"]["freshness"].update({
        "low_hours": 1,
        "medium_hours": 2,
        "high_hours": 3,
        "critical_hours": 4,
    })

    motor = Evaluator(
        construir_regles_pc_asterix(
            config_pc
        )
    )

    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(hores),
            ),
        ],
    }, motor)

    assert resumir(
        resultat
    ).severity is severitat


# -------------------------------------------------------------
# INTEGRITAT
# -------------------------------------------------------------


def test_avaluacio_no_modifica_dades(
    dades, motor,
):
    originals = deepcopy(dades)

    avaluar(dades, motor)

    assert dades == originals


def test_avaluacio_repetible(dades, motor):
    assert avaluar(
        dades, motor
    ) == avaluar(
        dades, motor
    )


def test_resultat_kopia_immutable(dades, motor):
    resultat = avaluar(dades, motor)

    with pytest.raises(FrozenInstanceError):
        resultat.disponible = False


def test_avaluacio_referencia_injectable(motor):
    dades = {
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(5),
            ),
        ],
    }

    primer = avaluar(
        dades,
        motor,
        now=NOW,
    )

    segon = avaluar(
        dades,
        motor,
        now=NOW + timedelta(hours=3),
    )

    assert resumir(primer).severity is Severity.NORMAL
    assert resumir(segon).severity is Severity.HIGH


# -------------------------------------------------------------
# COMPATIBILITAT LEGACY
# -------------------------------------------------------------


import json

from lgt_tic_supervisor.evaluators.pc_asterix_kopia import (
    convertir_kopia_legacy,
)


def convertir(resultat):
    incidencies = []

    def marcar(nivell, missatge):
        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    informacio = convertir_kopia_legacy(
        resultat,
        marcar,
    )

    return informacio, incidencies


def avaluar_legacy(
    dades,
    motor,
    *,
    enabled=True,
    now=NOW,
):
    return convertir(
        avaluar(
            dades,
            motor,
            enabled=enabled,
            now=now,
        )
    )


COLORS_LEGACY = {
    Severity.NORMAL: "verd",
    Severity.LOW: "groc",
    Severity.MEDIUM: "groc",
    Severity.HIGH: "vermell",
    Severity.CRITICAL: "vermell",
}


# -------------------------------------------------------------
# CONTRACTE CORRECTE
# -------------------------------------------------------------


def test_contracte_kopia_legacy(motor):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "personal",
                PERSONAL,
                timestamp(4.25),
            ),
            crear_snapshot(
                "projectes",
                PROJECTES,
                timestamp(3.5),
            ),
        ],
    }, motor)

    assert informacio == {
        PERSONAL: {
            "estat": "verd",
            "antiguitat_hores": 4.25,
            "snapshot_id": "personal",
        },
        PROJECTES: {
            "estat": "verd",
            "antiguitat_hores": 3.5,
            "snapshot_id": "projectes",
        },
    }

    assert not incidencies


@pytest.mark.parametrize(
    "path",
    [PERSONAL, PROJECTES],
)
@pytest.mark.parametrize(
    "hores,severitat",
    CASOS_FRESCOR,
)
def test_colors_kopia_legacy(
    motor, path, hores, severitat,
):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "snapshot-01",
                path,
                timestamp(hores),
            ),
        ],
    }, motor)

    estat = COLORS_LEGACY[severitat]

    assert informacio[path] == {
        "estat": estat,
        "antiguitat_hores": round(hores, 2),
        "snapshot_id": "snapshot-01",
    }

    if severitat is Severity.NORMAL:
        assert not incidencies

    else:
        assert incidencies == [
            {
                "nivell": estat,
                "missatge": (
                    f"Backup Kopia de {path} "
                    f"fa {hores:.1f} hores"
                ),
            },
        ]


def test_snapshot_recent_legacy(motor):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "antic",
                start_time=timestamp(24),
            ),
            crear_snapshot(
                "recent",
                start_time=timestamp(4),
            ),
        ],
    }, motor)

    assert informacio[PERSONAL] == {
        "estat": "verd",
        "antiguitat_hores": 4,
        "snapshot_id": "recent",
    }

    assert not incidencies


# -------------------------------------------------------------
# ARRODONIMENT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores,esperat",
    [
        (4.1234, 4.12),
        (4.1267, 4.13),
        (5.999, 6.00),
        (7.999, 8.00),
        (11.999, 12.00),
    ],
)
def test_arrodoniment_kopia_legacy(
    motor, hores, esperat,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(hores),
            ),
        ],
    }, motor)

    informacio, _ = convertir(resultat)

    assert informacio[PERSONAL][
        "antiguitat_hores"
    ] == esperat

    r = indexar_resultats(resultat)[
        (METRIC_KOPIA_AGE, PERSONAL)
    ]

    assert r.value == pytest.approx(hores)

    assert informacio[PERSONAL]["estat"] == (
        COLORS_LEGACY[r.severity]
    )


# -------------------------------------------------------------
# DISPONIBILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [
        None,
        {},
        [],
        (),
        "",
        42,
        True,
        {"snapshots": None},
        {"snapshots": {}},
        {"snapshots": "invalid"},
    ],
)
def test_document_invalid_legacy(dades, motor):
    informacio, incidencies = avaluar_legacy(
        dades,
        motor,
    )

    assert informacio == {}
    assert len(incidencies) == 1

    assert incidencies[0]["nivell"] == "vermell"
    assert incidencies[0]["missatge"]


def test_llista_buida_legacy(motor):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [],
    }, motor)

    assert informacio == {}

    assert incidencies == [
        {
            "nivell": "vermell",
            "missatge": (
                "Kopia no ha retornat cap snapshot"
            ),
        },
    ]


# -------------------------------------------------------------
# QUALITAT PARCIAL
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores,severitat",
    [
        (4, Severity.NORMAL),
        (6, Severity.LOW),
        (7, Severity.MEDIUM),
        (8, Severity.HIGH),
        (12, Severity.CRITICAL),
    ],
)
def test_qualitat_parcial_legacy(
    motor, hores, severitat,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "valid",
                start_time=timestamp(hores),
            ),
            crear_snapshot(
                "invalid",
                start_time="invalid",
            ),
        ],
    }, motor)

    informacio, incidencies = convertir(resultat)

    assert informacio[PERSONAL] == {
        "estat": COLORS_LEGACY[severitat],
        "antiguitat_hores": hores,
        "snapshot_id": "valid",
    }

    assert incidencies[0] == {
        "nivell": "groc",
        "missatge": (
            "Kopia: 1 snapshots invàlids de 2"
        ),
    }

    assert len(incidencies) == (
        1 if severitat is Severity.NORMAL
        else 2
    )

    assert resumir(resultat).quality is (
        EvaluationQuality.PARTIAL
    )

    assert resumir(resultat).severity is severitat


def test_origen_invalid_legacy(motor):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "valid",
                PERSONAL,
                timestamp(4),
            ),
            crear_snapshot(
                "invalid",
                PROJECTES,
                "invalid",
            ),
        ],
    }, motor)

    assert informacio == {
        PERSONAL: {
            "estat": "verd",
            "antiguitat_hores": 4,
            "snapshot_id": "valid",
        },
        PROJECTES: {
            "estat": "vermell",
            "antiguitat_hores": None,
            "snapshot_id": None,
        },
    }

    assert incidencies == [
        {
            "nivell": "groc",
            "missatge": (
                "Kopia: 1 snapshots invàlids de 2"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                f"Kopia: {PROJECTES} "
                "sense snapshots vàlids"
            ),
        },
    ]


@pytest.mark.parametrize(
    "snapshot",
    [None, {}, False],
)
def test_invalid_sense_origen_legacy(
    motor, snapshot,
):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [snapshot],
    }, motor)

    assert informacio == {}
    assert len(incidencies) == 1

    assert incidencies[0]["nivell"] == "vermell"


@pytest.mark.parametrize(
    "valor",
    [
        None,
        "",
        "invalid",
        "2099-01-01T00:00:00Z",
    ],
)
def test_tots_invalids_amb_origen_legacy(
    motor, valor,
):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                start_time=valor,
            ),
        ],
    }, motor)

    assert informacio == {
        PERSONAL: {
            "estat": "vermell",
            "antiguitat_hores": None,
            "snapshot_id": None,
        },
    }

    assert len(incidencies) == 2

    assert all(
        i["nivell"] == "vermell"
        for i in incidencies
    )


def test_origen_invalid_sense_duplicats_legacy(
    motor,
):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "invalid-01",
                start_time=None,
            ),
            crear_snapshot(
                "invalid-02",
                start_time="invalid",
            ),
        ],
    }, motor)

    assert len(informacio) == 1
    assert len(incidencies) == 2


# -------------------------------------------------------------
# APLICABILITAT
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "dades",
    [
        None,
        {},
        {"snapshots": []},
        {"snapshots": [None]},
        crear_dades(),
    ],
)
def test_kopia_deshabilitat_legacy(
    dades, motor,
):
    informacio, incidencies = avaluar_legacy(
        dades,
        motor,
        enabled=False,
    )

    assert informacio == {}
    assert not incidencies


# -------------------------------------------------------------
# ORDRE I INTEGRITAT
# -------------------------------------------------------------


def test_ordre_incidencies_kopia_legacy(motor):
    informacio, incidencies = avaluar_legacy({
        "snapshots": [
            crear_snapshot(
                "personal",
                PERSONAL,
                timestamp(7),
            ),
            crear_snapshot(
                "projectes",
                PROJECTES,
                "invalid",
            ),
        ],
    }, motor)

    assert incidencies == [
        {
            "nivell": "groc",
            "missatge": (
                "Kopia: 1 snapshots invàlids de 2"
            ),
        },
        {
            "nivell": "groc",
            "missatge": (
                f"Backup Kopia de {PERSONAL} "
                "fa 7.0 hores"
            ),
        },
        {
            "nivell": "vermell",
            "missatge": (
                f"Kopia: {PROJECTES} "
                "sense snapshots vàlids"
            ),
        },
    ]


def test_conversio_kopia_reutilitzable(
    dades, motor,
):
    resultat = avaluar(dades, motor)

    primera = convertir(resultat)
    segona = convertir(resultat)

    assert primera == segona

    assert primera[0] is not segona[0]
    assert primera[1] is not segona[1]

    assert primera[0][PERSONAL] is not (
        segona[0][PERSONAL]
    )


def test_conversio_no_modifica_resultat(
    dades, motor,
):
    resultat = avaluar(dades, motor)
    original = deepcopy(resultat)

    convertir(resultat)

    assert resultat == original


@pytest.mark.parametrize(
    "dades",
    [
        None,
        {},
        {"snapshots": []},
        {"snapshots": [None]},
        crear_dades(),
        {
            "snapshots": [
                crear_snapshot(
                    start_time="invalid",
                ),
            ],
        },
    ],
)
def test_serialitzacio_json_kopia_legacy(
    dades, motor,
):
    informacio, incidencies = avaluar_legacy(
        dades,
        motor,
    )

    payload = {
        "informacio": informacio,
        "incidencies": incidencies,
    }

    serialitzat = json.dumps(
        payload,
        allow_nan=False,
    )

    assert json.loads(serialitzat) == payload


# -------------------------------------------------------------
# VALIDACIÓ INTEGRAL
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "regles_enabled,avaluacio_enabled",
    [
        (True, True),
        (True, False),
        (False, True),
        (False, False),
    ],
)
def test_coherencia_habilitacio_kopia(
    dades,
    config_pc,
    regles_enabled,
    avaluacio_enabled,
):
    config_pc["kopia"]["enabled"] = (
        regles_enabled
    )

    motor = Evaluator(
        construir_regles_pc_asterix(
            config_pc
        )
    )

    resultat = avaluar(
        dades,
        motor,
        enabled=avaluacio_enabled,
    )

    informacio, incidencies = convertir(
        resultat
    )

    if not avaluacio_enabled:

        assert all(
            r.status is EvaluationStatus.NOT_APPLICABLE
            for r in resultat.results
        )

        assert informacio == {}
        assert not incidencies

    elif regles_enabled:

        assert all(
            r.status is EvaluationStatus.EVALUATED
            for r in resultat.results
        )

        assert len(informacio) == 2
        assert not incidencies

    else:

        assert all(
            r.status is EvaluationStatus.NO_RULE
            for r in resultat.results
        )

        assert resumir(resultat).severity is None

        assert len(informacio) == 2
        assert len(incidencies) == 3

        assert all(
            origen["estat"] == "vermell"
            for origen in informacio.values()
        )

        assert all(
            i["nivell"] == "vermell"
            for i in incidencies
        )


@pytest.mark.parametrize(
    "metrica_absent",
    [
        METRIC_KOPIA_STATUS,
        METRIC_KOPIA_AGE,
    ],
)
def test_regla_kopia_absent(
    dades,
    config_pc,
    metrica_absent,
):
    regles = tuple(
        regla
        for regla in construir_regles_pc_asterix(
            config_pc
        )
        if regla.metric != metrica_absent
    )

    resultat = avaluar(
        dades,
        Evaluator(regles),
    )

    informacio, incidencies = convertir(
        resultat
    )

    assert len(informacio) == 2

    assert any(
        r.status is EvaluationStatus.NO_RULE
        for r in resultat.results
    )

    assert incidencies

    assert all(
        i["nivell"] == "vermell"
        for i in incidencies
    )


# -------------------------------------------------------------
# COMBINACIÓ DE SEVERITATS
# -------------------------------------------------------------


CASOS_AGREGACIO = [
    (4, Severity.NORMAL),
    (6, Severity.LOW),
    (7, Severity.MEDIUM),
    (8, Severity.HIGH),
    (12, Severity.CRITICAL),
]


@pytest.mark.parametrize(
    "hores_personal,severitat_personal",
    CASOS_AGREGACIO,
)
@pytest.mark.parametrize(
    "hores_projectes,severitat_projectes",
    CASOS_AGREGACIO,
)
def test_combinacions_severitats(
    motor,
    hores_personal,
    severitat_personal,
    hores_projectes,
    severitat_projectes,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "personal",
                PERSONAL,
                timestamp(hores_personal),
            ),
            crear_snapshot(
                "projectes",
                PROJECTES,
                timestamp(hores_projectes),
            ),
        ],
    }, motor)

    resum = resumir(resultat)

    assert resum.quality is (
        EvaluationQuality.GOOD
    )

    assert resum.severity is max(
        severitat_personal,
        severitat_projectes,
    )

    informacio, incidencies = convertir(
        resultat
    )

    assert informacio[PERSONAL]["estat"] == (
        COLORS_LEGACY[severitat_personal]
    )

    assert informacio[PROJECTES]["estat"] == (
        COLORS_LEGACY[severitat_projectes]
    )

    assert len(incidencies) == sum(
        severitat is not Severity.NORMAL
        for severitat in (
            severitat_personal,
            severitat_projectes,
        )
    )


# -------------------------------------------------------------
# VOLUM REPRESENTATIU DE SNAPSHOTS
# -------------------------------------------------------------


def crear_historial_kopia():
    snapshots = []

    for path, prefix, total, edat in (
        (PERSONAL, "personal", 35, 4),
        (PROJECTES, "projectes", 36, 5),
    ):
        for index in range(total):

            snapshots.append(
                crear_snapshot(
                    snapshot_id=f"{prefix}-{index}",
                    path=path,
                    start_time=timestamp(
                        edat + index * 24
                    ),
                )
            )

    return {
        "versio": "0.23.1",
        "snapshots": snapshots,
    }


@pytest.mark.parametrize(
    "ordre",
    ["original", "invers", "intercalat"],
)
def test_historial_representatiu(
    motor,
    ordre,
):
    dades = crear_historial_kopia()

    snapshots = dades["snapshots"]

    if ordre == "invers":

        snapshots.reverse()

    elif ordre == "intercalat":

        dades["snapshots"] = (
            snapshots[::2]
            + snapshots[1::2]
        )

    resultat = avaluar(dades, motor)

    assert resultat.seleccio.total == 71
    assert resultat.seleccio.valids == 71

    assert not resultat.seleccio.errors
    assert len(resultat.seleccio.origens) == 2
    assert len(resultat.results) == 3

    resum = resumir(resultat)

    assert resum.quality is EvaluationQuality.GOOD
    assert resum.severity is Severity.NORMAL

    informacio, incidencies = convertir(
        resultat
    )

    assert informacio[PERSONAL] == {
        "estat": "verd",
        "antiguitat_hores": 4,
        "snapshot_id": "personal-0",
    }

    assert informacio[PROJECTES] == {
        "estat": "verd",
        "antiguitat_hores": 5,
        "snapshot_id": "projectes-0",
    }

    assert not incidencies


@pytest.mark.parametrize(
    "index",
    [0, 1, 34, 35, 36, 70],
)
def test_historial_amb_error(
    motor,
    index,
):
    dades = crear_historial_kopia()

    dades["snapshots"][index]["startTime"] = (
        "invalid"
    )

    resultat = avaluar(dades, motor)

    assert resultat.seleccio.total == 71
    assert resultat.seleccio.valids == 70
    assert len(resultat.seleccio.errors) == 1

    assert resultat.seleccio.errors[0].index == (
        index
    )

    assert len(resultat.seleccio.origens) == 2
    assert len(resultat.results) == 3

    resum = resumir(resultat)

    assert resum.quality is EvaluationQuality.PARTIAL

    esperada = (
        Severity.CRITICAL
        if index in (0, 35)
        else Severity.NORMAL
    )

    assert resum.severity is esperada

    informacio, incidencies = convertir(
        resultat
    )

    assert len(informacio) == 2

    assert incidencies[0]["nivell"] == "groc"


def test_historial_origen_complet_invalid(
    motor,
):
    dades = crear_historial_kopia()

    for snapshot in dades["snapshots"]:

        if snapshot["source"]["path"] == PROJECTES:

            snapshot["startTime"] = "invalid"

    resultat = avaluar(dades, motor)

    assert resultat.seleccio.total == 71
    assert resultat.seleccio.valids == 35

    assert len(resultat.seleccio.errors) == 36

    assert resultat.seleccio.origens_invalids == (
        PROJECTES,
    )

    resum = resumir(resultat)

    assert resum.quality is EvaluationQuality.PARTIAL
    assert resum.severity is Severity.NORMAL

    informacio, incidencies = convertir(
        resultat
    )

    assert informacio[PERSONAL]["estat"] == "verd"

    assert informacio[PROJECTES] == {
        "estat": "vermell",
        "antiguitat_hores": None,
        "snapshot_id": None,
    }

    assert len(incidencies) == 2

    assert incidencies[0]["nivell"] == "groc"
    assert incidencies[1]["nivell"] == "vermell"


def test_historial_complet_invalid(motor):
    dades = crear_historial_kopia()

    for snapshot in dades["snapshots"]:
        snapshot["startTime"] = "invalid"

    resultat = avaluar(dades, motor)

    assert resultat.seleccio.total == 71
    assert resultat.seleccio.valids == 0

    assert len(resultat.seleccio.errors) == 71
    assert len(resultat.results) == 3

    resum = resumir(resultat)

    assert resum.quality is (
        EvaluationQuality.INSUFFICIENT
    )

    assert resum.severity is None
    assert not resum.incidents

    informacio, incidencies = convertir(
        resultat
    )

    assert len(informacio) == 2
    assert len(incidencies) == 3

    assert all(
        i["nivell"] == "vermell"
        for i in incidencies
    )


# -------------------------------------------------------------
# INDEPENDÈNCIA DEL MODEL COMÚ I LEGACY
# -------------------------------------------------------------


@pytest.mark.parametrize(
    "hores",
    [4, 6, 7, 8, 12],
)
def test_conversio_preserva_model_comu(
    motor,
    hores,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                "valid",
                PERSONAL,
                timestamp(hores),
            ),
            crear_snapshot(
                "invalid",
                PROJECTES,
                "invalid",
            ),
        ],
    }, motor)

    original = deepcopy(resultat)

    resum_abans = resumir(resultat)

    convertir(resultat)

    resum_despres = resumir(resultat)

    assert resultat == original
    assert resum_abans == resum_despres


@pytest.mark.parametrize(
    "hores,severitat,arrodonida",
    [
        (5.9999, Severity.NORMAL, 6.0),
        (6.9999, Severity.LOW, 7.0),
        (7.9999, Severity.MEDIUM, 8.0),
        (11.9999, Severity.HIGH, 12.0),
    ],
)
def test_llindars_sense_arrodoniment(
    motor,
    hores,
    severitat,
    arrodonida,
):
    resultat = avaluar({
        "snapshots": [
            crear_snapshot(
                start_time=timestamp(hores),
            ),
        ],
    }, motor)

    assert resumir(resultat).severity is severitat

    informacio, _ = convertir(resultat)

    assert informacio[PERSONAL][
        "antiguitat_hores"
    ] == arrodonida

    assert informacio[PERSONAL]["estat"] == (
        COLORS_LEGACY[severitat]
    )
