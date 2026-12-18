"""Models comuns d'avaluació del Supervisor LagaliaTIC."""

from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import Any


class Severity(IntEnum):
    """Nivells de severitat compatibles amb LagaliaNET."""

    NORMAL = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class EvaluationQuality(IntEnum):
    """Qualitat del procés d'avaluació."""

    GOOD = 0
    PARTIAL = 1
    INSUFFICIENT = 2


class EvaluationStatus(StrEnum):
    """Estat del procés d'avaluació."""

    EVALUATED = "evaluated"
    NO_RULE = "no_rule"
    INVALID_DATA = "invalid_data"
    PENDING = "pending"
    NOT_APPLICABLE = "not_applicable"


class DataStatus(StrEnum):
    """Estat de disponibilitat de les dades."""

    UNKNOWN = "unknown"
    AVAILABLE = "available"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    """Resultat individual de l'avaluació d'una mètrica."""

    metric: str
    value: Any
    status: EvaluationStatus
    severity: Severity | None = None
    instance: str | None = None
    unit: str | None = None
    message: str | None = None

    def __post_init__(self) -> None:
        """Valida la coherència del resultat d'avaluació."""

        if not isinstance(self.status, EvaluationStatus):
            raise TypeError("Estat d'avaluació no vàlid")

        if self.severity is not None and not isinstance(
            self.severity,
            Severity,
        ):
            raise TypeError("Severitat no vàlida")

        if self.status is EvaluationStatus.EVALUATED and self.severity is None:
            raise ValueError("Una mètrica avaluada ha de tenir severitat")

        if (
            self.status
            in (
                EvaluationStatus.NO_RULE,
                EvaluationStatus.NOT_APPLICABLE,
            )
            and self.severity is not None
        ):
            raise ValueError("Una mètrica no avaluable no pot tenir severitat")

    @property
    def evaluated(self) -> bool:
        """Indica si la mètrica ha estat avaluada."""

        return self.status is EvaluationStatus.EVALUATED

    @property
    def abnormal(self) -> bool:
        """Indica si existeix una anomalia avaluada."""

        return (
            self.evaluated
            and self.severity is not None
            and self.severity > Severity.NORMAL
        )


@dataclass(frozen=True, slots=True)
class Incident:
    """Incidència associada a una anomalia detectada."""

    severity: Severity
    message: str
    metric: str | None = None
    instance: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.severity, Severity):
            raise TypeError("Severitat no vàlida")

        if self.severity is Severity.NORMAL:
            raise ValueError("Una incidència no pot tenir severitat NORMAL")

    def to_dict(self) -> dict[str, Any]:
        """Genera una incidència compatible amb MQTT."""

        result = {
            "nivell": self.severity.value,
            "missatge": self.message,
        }

        if self.metric is not None:
            result["metrica"] = self.metric

        if self.instance is not None:
            result["instancia"] = self.instance

        return result


@dataclass(frozen=True, slots=True)
class EvaluationSummary:
    """Resum del resultat d'avaluació d'un servei."""

    severity: Severity | None
    quality: EvaluationQuality
    available: bool

    incidents: tuple[Incident, ...] = ()


@dataclass(frozen=True, slots=True)
class ServiceEvaluation:
    """Resultat complet de l'avaluació d'un servei."""

    service: str
    results: tuple[EvaluationResult, ...]
    summary: EvaluationSummary

    def __post_init__(self) -> None:
        """Valida el contracte del resultat del servei."""

        if not isinstance(self.service, str):
            raise TypeError("Identificador de servei no vàlid")

        if not self.service.strip():
            raise ValueError("Identificador de servei buit")

        if not isinstance(self.results, tuple):
            raise TypeError("Els resultats han de formar una tupla")

        if any(
            not isinstance(result, EvaluationResult)
            for result in self.results
        ):
            raise TypeError("Resultat d'avaluació no vàlid")

        if not isinstance(self.summary, EvaluationSummary):
            raise TypeError("Resum d'avaluació no vàlid")

    @property
    def severity(self) -> Severity | None:
        """Retorna la severitat del servei."""
        return self.summary.severity

    @property
    def quality(self) -> EvaluationQuality:
        """Retorna la qualitat de l'avaluació."""
        return self.summary.quality

    @property
    def available(self) -> bool:
        """Indica la disponibilitat del servei."""
        return self.summary.available

    @property
    def incidents(self) -> tuple[Incident, ...]:
        """Retorna les incidències detectades."""
        return self.summary.incidents
