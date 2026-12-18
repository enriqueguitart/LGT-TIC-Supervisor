from dataclasses import dataclass, replace
from datetime import datetime, timezone
from math import isfinite

from lgt_tic_supervisor.configuration.loader import (
    ErrorConfiguracio,
)

from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_severity,
    to_legacy_service_state,
)

from lgt_tic_supervisor.evaluation import (
    EvaluationStatus,
    Threshold,
    build_service_evaluation,
)

from lgt_tic_supervisor.evaluation import (
    DataStatus,
    EvaluationResult,
    Evaluator,
    Severity,
    calculate_age_hours,
    parse_timestamp,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    METRIC_EINES_STATUS,
    METRIC_EINES_AGE,
    METRIC_TOOL_STATUS,
    METRIC_TOOL_COPY_STATUS,
    METRIC_TOOL_COPY_AGE,
    construir_regles_eines,
)


# -------------------------------------------------------------
# VALIDACIÓ COMUNA DE LES DADES
# -------------------------------------------------------------


class ErrorDadesEines(ValueError):
    """Les dades del sincronitzador no compleixen el contracte."""


class ErrorDisponibilitatEines(ErrorDadesEines):
    """No s'han pogut obtenir les dades del sincronitzador."""


def _validar_text_eines(valor, camp):
    """Valida una cadena obligatòria no buida."""

    if not isinstance(valor, str) or not valor.strip():
        raise ErrorDadesEines(
            f"Camp {camp} invàlid o absent"
        )


def validar_dades_eines(recollida: dict) -> dict:
    """Valida l'estructura i la consistència del document."""

    if not isinstance(recollida, dict):
        raise ErrorDadesEines(
            "Recollida d'eines no vàlida"
        )

    disponible = recollida.get("disponible")

    if type(disponible) is not bool:
        raise ErrorDadesEines(
            "Indicador de disponibilitat invàlid"
        )

    if not disponible:
        raise ErrorDisponibilitatEines(
            "No es pot llegir l'estat de les eines"
        )

    dades = recollida.get("dades")

    if not isinstance(dades, dict):
        raise ErrorDadesEines(
            "Document d'estat no vàlid"
        )

    versio = dades.get("schema_version")

    if type(versio) is not int or versio != 1:
        raise ErrorDadesEines(
            "Versió de l'esquema no suportada"
        )

    resultat = dades.get("resultat")

    if resultat not in ("ok", "parcial", "error"):
        raise ErrorDadesEines(
            "Resultat global desconegut"
        )

    _validar_text_eines(
        dades.get("darrera_execucio"),
        "darrera_execucio",
    )

    eines = dades.get("eines")

    if not isinstance(eines, dict) or not eines:
        raise ErrorDadesEines(
            "Inventari d'eines incorrecte"
        )

    correctes = 0
    errors = 0

    for identificador, eina in eines.items():

        _validar_text_eines(
            identificador,
            "identificador d'eina",
        )

        if not isinstance(eina, dict):
            raise ErrorDadesEines(
                f"Eina {identificador}: estructura invàlida"
            )

        _validar_text_eines(
            eina.get("nom"),
            f"{identificador}.nom",
        )

        resultat_eina = eina.get("resultat")

        if resultat_eina not in ("ok", "error"):
            raise ErrorDadesEines(
                f"Eina {identificador}: resultat invàlid"
            )

        if resultat_eina == "ok":
            correctes += 1
        else:
            errors += 1

        darrera_copia = eina.get(
            "darrera_copia_correcta"
        )

        if darrera_copia is not None:
            _validar_text_eines(
                darrera_copia,
                f"{identificador}.darrera_copia_correcta",
            )

    if errors == 0:
        resultat_calculat = "ok"

    elif correctes == 0:
        resultat_calculat = "error"

    else:
        resultat_calculat = "parcial"

    if resultat != resultat_calculat:
        raise ErrorDadesEines(
            "Resultat global inconsistent"
        )

    resum = dades.get("resum")

    if not isinstance(resum, dict):
        raise ErrorDadesEines(
            "Resum d'eines no vàlid"
        )

    esperats = {
        "total": len(eines),
        "correctes": correctes,
        "errors": errors,
    }

    for camp, esperat in esperats.items():
        valor = resum.get(camp)

        if type(valor) is not int or valor < 0:
            raise ErrorDadesEines(
                f"Comptador {camp} invàlid"
            )

        if valor != esperat:
            raise ErrorDadesEines(
                f"Comptador {camp} inconsistent"
            )

    return dades


# -------------------------------------------------------------
# TRACTAMENT TEMPORAL COMÚ
# -------------------------------------------------------------


FUTURE_TOLERANCE_HOURS = 0.1


@dataclass(frozen=True, slots=True)
class AntiguitatsEines:
    """Antiguitats validades del sincronitzador."""

    execution_age_hours: float

    copy_ages: tuple[
        tuple[str, float | None], ...
    ]


def calcular_antiguitats_eines(
    dades: dict,
    *,
    now: datetime | None = None,
) -> AntiguitatsEines:
    """Calcula les antiguitats d'un document validat."""

    referencia = (
        datetime.now(timezone.utc)
        if now is None
        else parse_timestamp(now)
    )

    def calcular(valor, camp):
        try:
            return calculate_age_hours(
                valor,
                now=referencia,
                future_tolerance_hours=(
                    FUTURE_TOLERANCE_HOURS
                ),
            )

        except ValueError as exc:
            raise ErrorDadesEines(
                f"Timestamp invàlid a {camp}: {exc}"
            ) from exc

    antiguitat_execucio = calcular(
        dades["darrera_execucio"],
        "darrera_execucio",
    )

    antiguitats_copies = []

    for identificador, eina in dades["eines"].items():

        timestamp = eina.get(
            "darrera_copia_correcta"
        )

        antiguitat = (
            None
            if timestamp is None
            else calcular(
                timestamp,
                f"{identificador}.darrera_copia_correcta",
            )
        )

        antiguitats_copies.append((
            identificador,
            antiguitat,
        ))

    return AntiguitatsEines(
        execution_age_hours=antiguitat_execucio,
        copy_ages=tuple(antiguitats_copies),
    )


# -------------------------------------------------------------
# AVALUACIÓ COMUNA DE LES EINES
# -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ResultatEines:
    """Resultat comú i informació complementària."""

    results: tuple[EvaluationResult, ...]

    disponible: bool

    dades: dict | None = None

    antiguitats: AntiguitatsEines | None = None

    error: str | None = None


def avaluar_eines_comu(
    recollida: dict,
    motor: Evaluator,
    *,
    enabled: bool,
    now: datetime | None = None,
) -> ResultatEines:
    """Avalua les eines mitjançant el model comú."""

    if type(enabled) is not bool:
        raise TypeError(
            "El camp enabled ha de ser booleà"
        )

    # ---------------------------------------------------------
    # APLICABILITAT
    # ---------------------------------------------------------

    if not enabled:
        return ResultatEines(
            results=(
                motor.evaluate(
                    METRIC_EINES_STATUS,
                    None,
                    applicable=False,
                ),
                motor.evaluate(
                    METRIC_EINES_AGE,
                    None,
                    unit="h",
                    applicable=False,
                ),
            ),
            disponible=False,
        )

    # ---------------------------------------------------------
    # VALIDACIÓ COMPLETA DEL DOCUMENT
    # ---------------------------------------------------------

    try:
        dades = validar_dades_eines(recollida)

        antiguitats = calcular_antiguitats_eines(
            dades,
            now=now,
        )

    except ErrorDadesEines as exc:
        missatge = str(exc)

        resultat = motor.evaluate(
            METRIC_EINES_STATUS,
            None,
            data_status=(
                DataStatus.UNAVAILABLE
                if isinstance(
                    exc,
                    ErrorDisponibilitatEines,
                )
                else DataStatus.AVAILABLE
            ),
        )

        return ResultatEines(
            results=(
                replace(
                    resultat,
                    message=missatge,
                ),
            ),
            disponible=False,
            error=missatge,
        )

    resultats = []

    # ---------------------------------------------------------
    # RESULTAT GLOBAL
    # ---------------------------------------------------------

    resultat_global = motor.evaluate(
        METRIC_EINES_STATUS,
        dades["resultat"],
    )

    if resultat_global.abnormal:
        resultat_global = replace(
            resultat_global,
            message=(
                "Sincronització de les eines: "
                f"{dades['resultat']}"
            ),
        )

    resultats.append(resultat_global)

    # ---------------------------------------------------------
    # FRESCOR DE L'EXECUCIÓ
    # ---------------------------------------------------------

    resultat_execucio = motor.evaluate(
        METRIC_EINES_AGE,
        antiguitats.execution_age_hours,
        unit="h",
    )

    if resultat_execucio.abnormal:
        resultat_execucio = replace(
            resultat_execucio,
            message=(
                "Darrera execució de les eines "
                f"fa {resultat_execucio.value:.1f} hores"
            ),
        )

    resultats.append(resultat_execucio)

    # ---------------------------------------------------------
    # AVALUACIÓ INDIVIDUAL
    # ---------------------------------------------------------

    antiguitats_copies = dict(
        antiguitats.copy_ages
    )

    for identificador, eina in dades["eines"].items():

        nom = eina["nom"]

        # Resultat de la sincronització.

        resultat_eina = motor.evaluate(
            METRIC_TOOL_STATUS,
            eina["resultat"],
            instance=identificador,
        )

        if resultat_eina.abnormal:
            resultat_eina = replace(
                resultat_eina,
                message=(
                    f"{nom}: error de sincronització"
                ),
            )

        resultats.append(resultat_eina)

        # Existència d'una còpia correcta.

        antiguitat = antiguitats_copies[
            identificador
        ]

        existeix_copia = antiguitat is not None

        resultat_copia = motor.evaluate(
            METRIC_TOOL_COPY_STATUS,
            existeix_copia,
            instance=identificador,
        )

        if resultat_copia.abnormal:
            resultat_copia = replace(
                resultat_copia,
                message=(
                    f"{nom}: sense cap còpia correcta"
                ),
            )

        resultats.append(resultat_copia)

        # Frescor de la darrera còpia correcta.

        resultat_frescor = motor.evaluate(
            METRIC_TOOL_COPY_AGE,
            antiguitat,
            instance=identificador,
            unit="h",
            applicable=existeix_copia,
        )

        if resultat_frescor.abnormal:
            resultat_frescor = replace(
                resultat_frescor,
                message=(
                    f"{nom}: darrera còpia correcta "
                    f"fa {antiguitat:.1f} hores"
                ),
            )

        resultats.append(resultat_frescor)

    return ResultatEines(
        results=tuple(resultats),
        disponible=True,
        dades=dades,
        antiguitats=antiguitats,
    )


# -------------------------------------------------------------
# COMPATIBILITAT DE CONFIGURACIÓ LEGACY
# -------------------------------------------------------------


def _construir_motor_eines_legacy(
    config: dict,
) -> Evaluator:
    """Admet la configuració antiga i la nova."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio(
            "Configuració d'eines no vàlida"
        )

    enabled = config.get("enabled", True)

    if type(enabled) is not bool:
        raise ErrorConfiguracio(
            "eines.enabled ha de ser booleà"
        )

    freshness = config.get("freshness", {})

    if not isinstance(freshness, dict):
        raise ErrorConfiguracio(
            "eines.freshness no vàlid"
        )

    camps_nous = {
        "low_hours",
        "medium_hours",
        "high_hours",
        "critical_hours",
    }

    # El camp critical_hours és compartit pels dos formats.

    format_nou = bool(
        camps_nous.difference(
            {"critical_hours"}
        ).intersection(freshness)
    )

    if format_nou:

        if "warning_hours" in freshness:
            raise ErrorConfiguracio(
                "Formats de llindars d'eines barrejats"
            )

        return Evaluator(
            construir_regles_eines({
                "enabled": enabled,
                "freshness": freshness,
            })
        )

    warning = freshness.get(
        "warning_hours", 30
    )

    critical = freshness.get(
        "critical_hours", 48
    )

    for valor in (warning, critical):
        if (
            type(valor) not in (int, float)
            or (
                type(valor) is float
                and not isfinite(valor)
            )
            or valor <= 0
        ):
            raise ErrorConfiguracio(
                "Llindar legacy d'eines no vàlid"
            )

    if warning >= critical:
        raise ErrorConfiguracio(
            "Els llindars legacy han de ser creixents"
        )

    # Reutilitzem les regles discretes comunes.
    # Substituïm exclusivament els llindars temporals.

    regles = construir_regles_eines({
        "enabled": enabled,
        "freshness": {
            "low_hours": 30,
            "medium_hours": 36,
            "high_hours": 48,
            "critical_hours": 72,
        },
    })

    llindars = (
        Threshold(
            severity=Severity.LOW,
            value=warning,
        ),
        Threshold(
            severity=Severity.HIGH,
            value=critical,
        ),
    )

    return Evaluator(
        tuple(
            replace(regla, thresholds=llindars)
            if regla.metric in (
                METRIC_EINES_AGE,
                METRIC_TOOL_COPY_AGE,
            )
            else regla
            for regla in regles
        )
    )


# -------------------------------------------------------------
# CONVERSIÓ AL CONTRACTE LEGACY
# -------------------------------------------------------------


def convertir_eines_legacy(
    resultat: ResultatEines,
    marcar,
) -> dict:
    """Converteix un resultat comú al contracte antic."""

    informacio = {
        "estat": "verd",
        "disponible": False,
        "resultat": None,
        "darrera_execucio": None,
        "antiguitat_hores": None,
        "total": 0,
        "correctes": 0,
        "errors": 0,
        "eines": {},
    }

    if all(
        r.status is EvaluationStatus.NOT_APPLICABLE
        for r in resultat.results
    ):
        informacio["estat"] = "none"
        return informacio

    if not resultat.disponible:

        informacio["estat"] = "vermell"

        missatge = (
            "No es pot llegir l'estat de les eines"
            if resultat.error
            == "No es pot llegir l'estat de les eines"
            else "Fitxer d'estat de les eines invalid"
        )

        marcar("vermell", missatge)

        return informacio

    dades = resultat.dades
    antiguitats = resultat.antiguitats

    resultats = {
        (r.metric, r.instance): r
        for r in resultat.results
    }

    avaluacio = build_service_evaluation(
        service="pc-asterix",
        results=resultat.results,
        available=True,
    )

    informacio.update({
        "estat": to_legacy_service_state(avaluacio),
        "disponible": True,
        "resultat": dades["resultat"],
        "darrera_execucio": dades["darrera_execucio"],
        "antiguitat_hores": round(
            antiguitats.execution_age_hours, 2
        ),
        "total": dades["resum"]["total"],
        "correctes": dades["resum"]["correctes"],
        "errors": dades["resum"]["errors"],
    })

    # Frescor global de l'execució.

    execucio = resultats[
        (METRIC_EINES_AGE, None)
    ]

    if execucio.abnormal:
        marcar(
            to_legacy_severity(execucio.severity),
            "Sincronitzador d'eines: "
            f"darrera execucio fa {execucio.value:.1f} hores",
        )

    # Informació i incidències individuals.

    for identificador, eina in dades["eines"].items():

        nom = eina["nom"]

        estat = resultats[
            (METRIC_TOOL_STATUS, identificador)
        ]

        copia = resultats[
            (METRIC_TOOL_COPY_STATUS, identificador)
        ]

        frescor = resultats[
            (METRIC_TOOL_COPY_AGE, identificador)
        ]

        severitat = max(
            r.severity
            for r in (estat, copia, frescor)
            if r.severity is not None
        )

        nivell = to_legacy_severity(severitat)

        if copia.abnormal:
            marcar(
                to_legacy_severity(copia.severity),
                f"{nom}: sense cap copia correcta",
            )

        elif frescor.abnormal:
            marcar(
                to_legacy_severity(frescor.severity),
                f"{nom}: darrera copia correcta "
                f"fa {frescor.value:.1f} hores",
            )

        if estat.abnormal:
            marcar(
                nivell,
                f"{nom}: error de sincronitzacio",
            )

        versio = eina.get("versio")
        canvis = eina.get("canvis")

        informacio["eines"][identificador] = {
            "nom": nom,
            "versio": versio if isinstance(versio, str) else None,
            "resultat": eina["resultat"],
            "estat": nivell,
            "darrera_copia_correcta": eina.get(
                "darrera_copia_correcta"
            ),
            "antiguitat_hores": (
                round(frescor.value, 2)
                if frescor.value is not None
                else None
            ),
            "canvis": canvis if isinstance(canvis, bool) else None,
        }

    # Resultat global de la sincronització.
    # Es publica al final per preservar l'ordre legacy.

    global_eines = resultats[
        (METRIC_EINES_STATUS, None)
    ]

    if global_eines.abnormal:

        missatge = (
            "Error global de sincronitzacio d'eines"
            if global_eines.value == "error"
            else "Sincronitzacio parcial de les eines"
        )

        marcar(
            to_legacy_severity(global_eines.severity),
            missatge,
        )

    return informacio


def avaluar_eines(recollida, config, marcar):
    """Adaptador compatible amb el Supervisor legacy."""

    if not isinstance(config, dict):
        raise ErrorConfiguracio(
            "Configuració d'eines no vàlida"
        )

    enabled = config.get("enabled", True)

    if type(enabled) is not bool:
        raise ErrorConfiguracio(
            "eines.enabled ha de ser booleà"
        )

    if enabled:
        motor = _construir_motor_eines_legacy(
            config
        )
    else:
        motor = Evaluator(())

    resultat = avaluar_eines_comu(
        recollida,
        motor,
        enabled=enabled,
    )

    return convertir_eines_legacy(
        resultat,
        marcar,
    )
