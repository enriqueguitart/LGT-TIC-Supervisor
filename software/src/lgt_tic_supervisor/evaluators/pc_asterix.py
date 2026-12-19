"""Avaluació del servei PC Asterix."""

from dataclasses import dataclass
from datetime import datetime, timezone

from lgt_tic_supervisor.evaluation import (
    EvaluationResult,
    Evaluator,
    ServiceEvaluation,
    build_service_evaluation,
    parse_timestamp,
)

from lgt_tic_supervisor.evaluation.compatibility import (
    to_legacy_service_state,
)

from lgt_tic_supervisor.evaluators.eines import (
    ResultatEines,
    avaluar_eines_comu,
    convertir_eines_legacy,
)

from lgt_tic_supervisor.evaluators.pc_asterix_kopia import (
    ResultatKopia,
    avaluar_kopia_comu,
    convertir_kopia_legacy,
)

from lgt_tic_supervisor.evaluators.pc_asterix_rules import (
    construir_regles_pc_asterix,
)

from lgt_tic_supervisor.evaluators.pc_asterix_temperatures import (
    avaluar_temperatures_comu,
    convertir_temperatures_legacy,
)

def avaluar_complet_pc(
    dades: object,
    config: dict,
    *,
    now: datetime | None = None,
) -> tuple[ServiceEvaluation, dict]:
    """Retorna l'avaluació comuna i el resultat legacy."""

    resultat = _avaluar_pc_complet(
        dades,
        config,
        now=now,
    )

    return resultat.evaluation, convertir_pc_legacy(resultat)


def avaluar_pc(
    dades: object,
    config: dict,
    *,
    now: datetime | None = None,
) -> dict:
    """Avalua PC Asterix i retorna el contracte legacy."""

    _, legacy = avaluar_complet_pc(
        dades,
        config,
        now=now,
    )

    return legacy



# -------------------------------------------------------------
# AVALUACIÓ COMUNA
# -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ResultatPCAsterix:
    """Resultat complet de l'avaluació de PC Asterix."""

    evaluation: ServiceEvaluation
    temperatures: tuple[EvaluationResult, ...]
    kopia: ResultatKopia
    eines: ResultatEines


def _avaluar_pc_complet(
    dades: object,
    config: dict,
    *,
    now: datetime | None = None,
) -> ResultatPCAsterix:
    """Orquestra els components d'avaluació de PC Asterix."""

    # ---------------------------------------------------------
    # CONFIGURACIÓ I MOTOR COMÚ
    # ---------------------------------------------------------

    regles = construir_regles_pc_asterix(config)

    motor = Evaluator(regles)

    # ---------------------------------------------------------
    # REFERÈNCIA TEMPORAL ÚNICA
    # ---------------------------------------------------------

    referencia = (
        datetime.now(timezone.utc)
        if now is None
        else parse_timestamp(now)
    )

    # ---------------------------------------------------------
    # DISPONIBILITAT GLOBAL
    # ---------------------------------------------------------

    available = (
        isinstance(dades, dict)
        and bool(dades)
    )

    dades_dict = (
        dades
        if isinstance(dades, dict)
        else {}
    )

    # ---------------------------------------------------------
    # TEMPERATURES
    # ---------------------------------------------------------

    temperatures = avaluar_temperatures_comu(
        dades_dict,
        config["temperatura"],
        motor,
    )

    # ---------------------------------------------------------
    # KOPIA
    # ---------------------------------------------------------

    kopia = avaluar_kopia_comu(
        dades_dict.get("kopia"),
        motor,
        enabled=config["kopia"]["enabled"],
        now=referencia,
    )

    # ---------------------------------------------------------
    # EINES
    # ---------------------------------------------------------

    eines = avaluar_eines_comu(
        dades_dict.get("eines"),
        motor,
        enabled=config["eines"]["enabled"],
        now=referencia,
    )

    # ---------------------------------------------------------
    # AGREGACIÓ COMUNA
    # ---------------------------------------------------------

    resultats = (
        *temperatures,
        *kopia.results,
        *eines.results,
    )

    evaluation = build_service_evaluation(
        service="pc-asterix",
        results=resultats,
        available=available,
    )

    return ResultatPCAsterix(
        evaluation=evaluation,
        temperatures=temperatures,
        kopia=kopia,
        eines=eines,
    )


def avaluar_servei_pc(
    dades: object,
    config: dict,
    *,
    now: datetime | None = None,
) -> ServiceEvaluation:
    """Avalua PC Asterix mitjançant el model comú."""

    return _avaluar_pc_complet(
        dades,
        config,
        now=now,
    ).evaluation


# -------------------------------------------------------------
# COMPATIBILITAT LEGACY
# -------------------------------------------------------------


def convertir_pc_legacy(
    resultat: ResultatPCAsterix,
) -> dict:
    """Projecta l'avaluació comuna al contracte legacy."""

    estat = to_legacy_service_state(
        resultat.evaluation
    )

    incidencies = []

    prioritats = {
        "verd": 0,
        "groc": 1,
        "vermell": 2,
    }

    def marcar(nivell, missatge):
        nonlocal estat

        if prioritats[nivell] > prioritats[estat]:
            estat = nivell

        incidencies.append({
            "nivell": nivell,
            "missatge": missatge,
        })

    # ---------------------------------------------------------
    # TEMPERATURES
    # ---------------------------------------------------------

    metriques, informacio = (
        convertir_temperatures_legacy(
            resultat.temperatures,
            marcar,
        )
    )

    # ---------------------------------------------------------
    # KOPIA
    # ---------------------------------------------------------

    informacio["kopia"] = convertir_kopia_legacy(
        resultat.kopia,
        marcar,
    )

    # ---------------------------------------------------------
    # EINES
    # ---------------------------------------------------------

    eines = convertir_eines_legacy(
        resultat.eines,
        marcar,
    )

    informacio["eines"] = eines

    metriques["eines"] = {
        "valor": eines["total"],
        "estat": eines["estat"],
    }

    # ---------------------------------------------------------
    # ESTAT GLOBAL I INCIDÈNCIES
    # ---------------------------------------------------------

    metriques["incidencies"] = {
        "valor": len(incidencies),
        "estat": estat,
    }

    return {
        "estat": estat,
        "incidencies": incidencies,
        "metriques": metriques,
        "informacio": informacio,
    }
