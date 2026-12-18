"""Avaluació dels backups Kopia del PC Asterix."""

from dataclasses import dataclass, replace
from datetime import datetime, timezone

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)
from lgt_tic_supervisor.evaluation import (
    DataStatus,
    EvaluationResult,
    EvaluationStatus,
    Evaluator,
    calculate_age_hours,
    parse_timestamp,
)
from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_metric_state,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_KOPIA_STATUS,
    METRIC_KOPIA_AGE,
)


# -------------------------------------------------------------
# MODEL DE VALIDACIÓ
# -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SnapshotKopia:
    """Snapshot estructuralment vàlid."""

    snapshot_id: str
    path: str
    start_time: str
    index: int = 0


@dataclass(frozen=True, slots=True)
class ErrorSnapshotKopia:
    """Error de validació d'un snapshot."""

    index: int
    path: str | None
    snapshot_id: str | None
    message: str


@dataclass(frozen=True, slots=True)
class ValidacioKopia:
    """Resultat de la validació estructural."""

    disponible: bool
    snapshots: tuple[SnapshotKopia, ...] = ()
    errors: tuple[ErrorSnapshotKopia, ...] = ()
    total: int = 0
    error: str | None = None


# -------------------------------------------------------------
# VALIDACIÓ INDIVIDUAL
# -------------------------------------------------------------


def _text_valid(valor: object) -> bool:
    """Comprova si un valor és una cadena no buida."""

    return (
        isinstance(valor, str)
        and bool(valor.strip())
    )


def _validar_snapshot(
    snapshot: object,
    index: int,
) -> SnapshotKopia | ErrorSnapshotKopia:
    """Valida l'estructura individual d'un snapshot."""

    if not isinstance(snapshot, dict):
        return ErrorSnapshotKopia(
            index=index,
            path=None,
            snapshot_id=None,
            message="Snapshot no vàlid",
        )

    snapshot_id = snapshot.get("id")

    if not _text_valid(snapshot_id):
        snapshot_id = None

    source = snapshot.get("source")

    path = (
        source.get("path")
        if isinstance(source, dict)
        else None
    )

    if not _text_valid(path):
        path = None

    start_time = snapshot.get("startTime")

    errors = []

    if snapshot_id is None:
        errors.append("id invàlid o absent")

    if not isinstance(source, dict):
        errors.append("source no vàlid")

    elif path is None:
        errors.append("source.path invàlid o absent")

    if not _text_valid(start_time):
        errors.append("startTime invàlid o absent")

    if errors:
        return ErrorSnapshotKopia(
            index=index,
            path=path,
            snapshot_id=snapshot_id,
            message="; ".join(errors),
        )

    return SnapshotKopia(
        snapshot_id=snapshot_id,
        path=path,
        start_time=start_time,
        index=index,
    )


# -------------------------------------------------------------
# VALIDACIÓ GLOBAL
# -------------------------------------------------------------


def validar_dades_kopia(
    dades: object,
) -> ValidacioKopia:
    """Valida les dades de Kopia sense perdre registres vàlids."""

    if not isinstance(dades, dict):
        return ValidacioKopia(
            disponible=False,
            error="Document Kopia no vàlid",
        )

    snapshots = dades.get("snapshots")

    if not isinstance(snapshots, list):
        return ValidacioKopia(
            disponible=False,
            error="Llista de snapshots no vàlida",
        )

    valids = []
    errors = []

    for index, snapshot in enumerate(snapshots):

        resultat = _validar_snapshot(
            snapshot,
            index,
        )

        if isinstance(resultat, SnapshotKopia):
            valids.append(resultat)

        else:
            errors.append(resultat)

    return ValidacioKopia(
        disponible=True,
        snapshots=tuple(valids),
        errors=tuple(errors),
        total=len(snapshots),
    )


# -------------------------------------------------------------
# MODEL TEMPORAL
# -------------------------------------------------------------


FUTURE_TOLERANCE_HOURS = 0.0


@dataclass(frozen=True, slots=True)
class OrigenKopia:
    """Snapshot vàlid més recent d'un origen."""

    path: str
    snapshot_id: str
    moment: datetime
    age_hours: float


@dataclass(frozen=True, slots=True)
class SeleccioKopia:
    """Resultat de la selecció temporal dels snapshots."""

    disponible: bool
    origens: tuple[OrigenKopia, ...] = ()
    origens_invalids: tuple[str, ...] = ()
    errors: tuple[ErrorSnapshotKopia, ...] = ()
    total: int = 0
    valids: int = 0
    error: str | None = None


# -------------------------------------------------------------
# SELECCIÓ I TRACTAMENT TEMPORAL
# -------------------------------------------------------------


def seleccionar_snapshots_kopia(
    validacio: ValidacioKopia,
    *,
    now: datetime | None = None,
) -> SeleccioKopia:
    """Selecciona el snapshot vàlid més recent de cada origen."""

    if not validacio.disponible:
        return SeleccioKopia(
            disponible=False,
            total=validacio.total,
            errors=validacio.errors,
            error=validacio.error,
        )

    referencia = (
        datetime.now(timezone.utc)
        if now is None
        else parse_timestamp(now)
    )

    seleccionats = {}
    errors = list(validacio.errors)
    valids = 0

    for snapshot in validacio.snapshots:

        try:
            moment = parse_timestamp(
                snapshot.start_time
            )

            antiguitat = calculate_age_hours(
                moment,
                now=referencia,
                future_tolerance_hours=FUTURE_TOLERANCE_HOURS,
            )

        except ValueError as exc:

            errors.append(
                ErrorSnapshotKopia(
                    index=snapshot.index,
                    path=snapshot.path,
                    snapshot_id=snapshot.snapshot_id,
                    message=f"startTime invàlid: {exc}",
                )
            )

            continue

        valids += 1

        actual = seleccionats.get(
            snapshot.path
        )

        if actual is None or moment > actual.moment:

            seleccionats[snapshot.path] = OrigenKopia(
                path=snapshot.path,
                snapshot_id=snapshot.snapshot_id,
                moment=moment,
                age_hours=antiguitat,
            )

    errors.sort(
        key=lambda error: error.index
    )

    origens_invalids = tuple(
        dict.fromkeys(
            error.path
            for error in errors
            if (
                error.path is not None
                and error.path not in seleccionats
            )
        )
    )

    return SeleccioKopia(
        disponible=True,
        origens=tuple(seleccionats.values()),
        origens_invalids=origens_invalids,
        errors=tuple(errors),
        total=validacio.total,
        valids=valids,
    )


# -------------------------------------------------------------
# RESULTAT COMÚ D'AVALUACIÓ
# -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ResultatKopia:
    """Resultat de l'avaluació comuna de Kopia."""

    results: tuple[EvaluationResult, ...]
    disponible: bool
    seleccio: SeleccioKopia | None = None


# -------------------------------------------------------------
# AVALUACIÓ MITJANÇANT EL MOTOR COMÚ
# -------------------------------------------------------------


def avaluar_kopia_comu(
    dades: object,
    motor: Evaluator,
    *,
    enabled: bool,
    now: datetime | None = None,
) -> ResultatKopia:
    """Avalua els backups Kopia mitjançant el model comú."""

    if type(enabled) is not bool:
        raise ErrorConfiguracio(
            "kopia.enabled ha de ser booleà"
        )

    if not enabled:

        resultat = motor.evaluate(
            METRIC_KOPIA_STATUS,
            None,
            applicable=False,
        )

        return ResultatKopia(
            results=(resultat,),
            disponible=False,
        )

    validacio = validar_dades_kopia(
        dades
    )

    seleccio = seleccionar_snapshots_kopia(
        validacio,
        now=now,
    )

    resultats = []

    # ---------------------------------------------------------
    # ESTAT GLOBAL
    # ---------------------------------------------------------

    if not seleccio.disponible:

        resultat = motor.evaluate(
            METRIC_KOPIA_STATUS,
            None,
            data_status=DataStatus.UNAVAILABLE,
        )

        resultat = replace(
            resultat,
            message=(
                seleccio.error
                or "Dades Kopia no disponibles"
            ),
        )

        return ResultatKopia(
            results=(resultat,),
            disponible=False,
            seleccio=seleccio,
        )

    if seleccio.total == 0:

        resultat = motor.evaluate(
            METRIC_KOPIA_STATUS,
            "empty",
        )

        resultat = replace(
            resultat,
            message="Kopia no ha retornat cap snapshot",
        )

    elif seleccio.errors:

        resultat = motor.evaluate(
            METRIC_KOPIA_STATUS,
            None,
        )

        resultat = replace(
            resultat,
            message=(
                "Kopia: "
                f"{len(seleccio.errors)} "
                "snapshots invàlids de "
                f"{seleccio.total}"
            ),
        )

    else:

        resultat = motor.evaluate(
            METRIC_KOPIA_STATUS,
            "ok",
        )

    resultats.append(resultat)

    # ---------------------------------------------------------
    # ORÍGENS AMB SNAPSHOTS VÀLIDS
    # ---------------------------------------------------------

    for origen in seleccio.origens:

        resultat = motor.evaluate(
            METRIC_KOPIA_AGE,
            origen.age_hours,
            instance=origen.path,
            unit="h",
        )

        if resultat.abnormal:

            resultat = replace(
                resultat,
                message=(
                    f"Backup Kopia de {origen.path} "
                    f"fa {origen.age_hours:.1f} hores"
                ),
            )

        resultats.append(resultat)

    # ---------------------------------------------------------
    # ORÍGENS SENSE SNAPSHOTS VÀLIDS
    # ---------------------------------------------------------

    for path in seleccio.origens_invalids:

        resultat = motor.evaluate(
            METRIC_KOPIA_AGE,
            None,
            instance=path,
            unit="h",
        )

        resultat = replace(
            resultat,
            message=(
                f"Kopia: {path} "
                "sense snapshots vàlids"
            ),
        )

        resultats.append(resultat)

    return ResultatKopia(
        results=tuple(resultats),
        disponible=True,
        seleccio=seleccio,
    )


# -------------------------------------------------------------
# COMPATIBILITAT LEGACY
# -------------------------------------------------------------


def convertir_kopia_legacy(
    resultat: ResultatKopia,
    marcar,
) -> dict:
    """Converteix l'avaluació comuna al contracte legacy."""

    informacio = {}

    index = {
        (r.metric, r.instance): r
        for r in resultat.results
    }

    estat_global = index[
        (METRIC_KOPIA_STATUS, None)
    ]

    # ---------------------------------------------------------
    # KOPIA DESHABILITAT
    # ---------------------------------------------------------

    if estat_global.status is (
        EvaluationStatus.NOT_APPLICABLE
    ):
        return informacio

    seleccio = resultat.seleccio

    # ---------------------------------------------------------
    # COHERÈNCIA DE LES REGLES
    # ---------------------------------------------------------

    if estat_global.status is EvaluationStatus.NO_RULE:

        marcar(
            "vermell",
            "Kopia: regla d'estat no disponible",
        )

    # ---------------------------------------------------------
    # DOCUMENT NO DISPONIBLE
    # ---------------------------------------------------------

    if not resultat.disponible:

        marcar(
            "vermell",
            estat_global.message
            or "Dades Kopia no disponibles",
        )

        return informacio

    # ---------------------------------------------------------
    # LLISTA BUIDA
    # ---------------------------------------------------------

    if estat_global.abnormal:

        marcar(
            to_legacy_metric_state(estat_global),
            estat_global.message
            or "Estat Kopia anòmal",
        )

    # ---------------------------------------------------------
    # QUALITAT DE LES DADES
    # ---------------------------------------------------------

    elif estat_global.status is (
        EvaluationStatus.INVALID_DATA
    ):

        nivell = (
            "groc"
            if seleccio.valids > 0
            else "vermell"
        )

        marcar(
            nivell,
            estat_global.message
            or "Dades Kopia invàlides",
        )

    # ---------------------------------------------------------
    # ORÍGENS AMB SNAPSHOTS VÀLIDS
    # ---------------------------------------------------------

    for origen in seleccio.origens:

        r = index[
            (METRIC_KOPIA_AGE, origen.path)
        ]

        estat = to_legacy_metric_state(r)

        if r.status is EvaluationStatus.NO_RULE:

            estat = "vermell"

            marcar(
                "vermell",
                (
                    f"Kopia: {origen.path} "
                    "sense regla de frescor"
                ),
            )

        informacio[origen.path] = {
            "estat": estat,
            "antiguitat_hores": round(
                origen.age_hours,
                2,
            ),
            "snapshot_id": origen.snapshot_id,
        }

        if r.abnormal:

            marcar(
                estat,
                r.message
                or (
                    f"Backup Kopia de {origen.path} "
                    f"fa {origen.age_hours:.1f} hores"
                ),
            )

    # ---------------------------------------------------------
    # ORÍGENS SENSE SNAPSHOTS VÀLIDS
    # ---------------------------------------------------------

    for path in seleccio.origens_invalids:

        r = index[
            (METRIC_KOPIA_AGE, path)
        ]

        informacio[path] = {
            "estat": "vermell",
            "antiguitat_hores": None,
            "snapshot_id": None,
        }

        marcar(
            "vermell",
            r.message
            or f"Kopia: {path} sense snapshots vàlids",
        )

    return informacio
