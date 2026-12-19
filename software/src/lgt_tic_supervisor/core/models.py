"""Models del nucli del Supervisor LagaliaTIC."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from lgt_tic_supervisor.evaluation.models import ServiceEvaluation


type Dades = dict[str, Any]
type Configuracio = dict[str, Any]
type Avaluacio = dict[str, Any]
type Payload = dict[str, Any]

type Collector = Callable[[], Dades]
type ResultatAvaluacio = tuple[ServiceEvaluation, Avaluacio]
type Avaluador = Callable[[Dades, Configuracio], ResultatAvaluacio]
type Discovery = Callable[[], None]
type ConstructorPayload = Callable[[Dades, Avaluacio], Payload]


@dataclass(frozen=True, slots=True)
class Servei:
    """Definició d'un servei supervisat."""

    id: str
    nom: str
    fitxer_config: str
    collector: Collector
    avaluador: Avaluador
    discovery: Discovery
    constructor_payload: ConstructorPayload | None = None
