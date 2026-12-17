# Fita 01.6.3 — Motor comú de regles i llindars d'avaluació

**Projecte:** LGT-TIC-Supervisor  
**Data:** 17 de desembre de 2026  
**Estat:** Implementació i validació completades; commit pendent.

## 1. Objectiu i abast

Implementar un motor comú, independent dels serveis, que permeti avaluar mètriques segons el model de cinc severitats de la Fita 01.6.2: NORMAL, LOW, MEDIUM, HIGH i CRITICAL. La interpretació del domini continua essent responsabilitat dels avaluadors específics.

La fita parteix del commit `224e245` i de 366 proves correctes. Es pren LagaliaNET com a referència conceptual, sense incorporar dependències entre projectes ni traslladar el seu motor temporal.

## 2. Decisions aprovades

| ID | Decisió |
|---|---|
| D40 | Conjunt independent de regles per servei, sense catàleg global ni selectors de dispositiu, servei o origen. |
| D41 | Model simplificat i immutable de regles UPPER, LOWER i DISCRETE, sense durada ni histèresi. |
| D42 | Selecció per mètrica i instància opcional; la regla específica activa preval sobre la general. |
| D43 | Llindars numèrics finits, estrictament ordenats per severitat, sense duplicats ni llindar NORMAL; es permet ometre nivells. |
| D44 | Correspondències discretes immutables de tipus str, int i bool, amb comparació estricta de tipus. Els valors no previstos són invàlids. |
| D45 | Prioritat: aplicabilitat, selecció de regla, disponibilitat, validesa i avaluació. Sense generació de PENDING. |
| D46 | Motor Evaluator amb entrada directa de mètrica i valor i sortida EvaluationResult; sense estat temporal ni publicació. |
| D47 | Interpretació de diccionaris de configuració; es mantenen els YAML per servei. L'estructura operativa definitiva es decidirà a la Fita 01.6.4. |
| D48 | Errors de configuració detectats mitjançant excepcions abans de l'avaluació; dades invàlides representades mitjançant INVALID_DATA. |
| D49 | Implementació del motor i proves sense modificar els avaluadors existents, configuració operativa, orquestració ni MQTT. |

## 3. Arquitectura i fitxers

```text
src/lgt_tic_supervisor/evaluation/
├── __init__.py
├── evaluator.py
├── models.py
├── rules.py
└── summary.py
```

- `models.py` i `summary.py`: es preserven els contractes de la Fita 01.6.2.
- `rules.py`: RuleType, Threshold, DiscreteValue, EvaluationRule, interpretació i validació de regles.
- `evaluator.py`: selecció i aplicació de regles, validació de dades i generació de resultats.
- `__init__.py`: interfície pública explícita de 19 components.

Flux previst: collector → interpretació específica del servei → motor comú → resultat d'avaluació → agregació. La integració efectiva amb els serveis queda fora d'aquesta fita.

## 4. Semàntica de les regles

UPPER aplica els llindars quan el valor és major o igual al llindar; LOWER quan és menor o igual. Si coincideixen diversos llindars, preval la severitat màxima. Si no se supera cap llindar, el resultat és NORMAL. Els llindars poden ometre nivells intermedis. Els enters i reals finits són admesos, però no els booleans com a valors numèrics.

DISCRETE aplica correspondències explícites amb igualtat de tipus i valor. Per exemple, `True`, `1` i `"1"` són diferents. Un valor no configurat genera INVALID_DATA, sense severitat.

Les regles desactivades no participen en la selecció. Una regla específica activa amb dades invàlides no provoca una segona avaluació amb la regla general. Els identificadors duplicats i els selectors actius duplicats es rebutgen abans de l'avaluació.

## 5. Contracte del motor

```python
Evaluator(rules: tuple[EvaluationRule, ...])

Evaluator.evaluate(
    metric: str,
    value: Any,
    *,
    instance: str | None = None,
    unit: str | None = None,
    data_status: DataStatus = DataStatus.AVAILABLE,
    applicable: bool = True,
) -> EvaluationResult
```

| Condició, en ordre de prioritat | Estat | Severitat |
|---|---|---|
| Mètrica no aplicable | NOT_APPLICABLE | None |
| Sense regla activa coincident | NO_RULE | None |
| Disponibilitat diferent d'AVAILABLE | INVALID_DATA | None |
| Valor absent o incompatible | INVALID_DATA | None |
| Valor vàlid amb regla | EVALUATED | NORMAL–CRITICAL |

El resultat conserva mètrica, valor original, instància i unitat. El motor és determinista i no conserva estat temporal entre avaluacions. Els errors del contracte d'entrada i de configuració es comuniquen mitjançant excepcions.

## 6. Configuració i interfície pública

`parse_rules()` interpreta una llista de diccionaris i retorna una tupla validada. Exemple il·lustratiu, no configuració operativa aprovada:

```yaml
- rule_id: cpu-usage
  metric: cpu.usage
  type: upper
  thresholds:
    low: 70
    medium: 80
    high: 90
    critical: 95
- rule_id: service-health
  metric: service.healthy
  type: discrete
  values:
    - value: true
      severity: normal
    - value: false
      severity: critical
```

Exportacions públiques:

- Models: DataStatus, EvaluationQuality, EvaluationResult, EvaluationStatus, EvaluationSummary, Incident, Severity.
- Regles: DiscreteValue, EvaluationRule, RuleType, Threshold, parse_rule, parse_rules, parse_severity, validate_rule, validate_rules.
- Motor: Evaluator.
- Agregació: aggregate_quality, aggregate_severity.

```python
from lgt_tic_supervisor.evaluation import (
    Evaluator, parse_rules, aggregate_severity, aggregate_quality,
)

engine = Evaluator(parse_rules([{
    "rule_id": "cpu-usage",
    "metric": "cpu.usage",
    "type": "upper",
    "thresholds": {"low": 70, "medium": 80, "high": 90, "critical": 95},
}]))
result = engine.evaluate("cpu.usage", 85, unit="%")
severity = aggregate_severity([result.severity])  # MEDIUM
quality = aggregate_quality([result.status])    # GOOD
```

L'agregació de severitat rep severitats (incloent None); l'agregació de qualitat rep estats d'avaluació. No reben directament objectes EvaluationResult.

## 7. Validació

| Fase | Proves noves | Acumulades |
|---|---:|---:|
| Model comú inicial | — | 366 |
| Model de regles | 148 | 514 |
| Motor comú | 185 | 699 |
| Interfície pública | 22 | 721 |
| Total incorporat | 355 | 721 |

Resultat final comunicat des de l'entorn de desenvolupament: **721 passed in 0.65s**. Validació de sintaxi i git diff --check correctes; dependències verificades durant la validació integral.

Cobertura funcional: límits inclusius, nivells omesos, ordre de llindars, valors no finits, tipus discrets estrictes, disponibilitat, aplicabilitat, selecció general/específica, regles desactivades, conflictes, metadades, independència entre serveis, determinisme i interfície pública.

Durant la prova d'integració es van corregir els arguments de les dues funcions d'agregació i una incidència d'indentació de la prova. No va caldre modificar el motor ni els models preexistents. La regressió final és satisfactòria.

## 8. Fitxers afectats

| Fitxer (relatiu a software/) | Actuació |
|---|---|
| src/lgt_tic_supervisor/evaluation/__init__.py | Modificat |
| src/lgt_tic_supervisor/evaluation/rules.py | Nou |
| src/lgt_tic_supervisor/evaluation/evaluator.py | Nou |
| tests/test_evaluation_rules.py | Nou |
| tests/test_evaluation_evaluator.py | Nou |
| tests/test_evaluation_api.py | Nou |

## 9. Continuïtat: Fita 01.6.4

Cal adaptar progressivament els avaluadors específics i revisar els criteris operatius de cada servei. No s'han aprovat encara els llindars definitius ni s'ha modificat la configuració de producció.

Observacions de la revisió prèvia pendents de tractar durant la integració:

- OBS01–OBS04: estat verd sense avaluacions vàlides, dades absents substituïdes per zero, confusió entre indisponibilitat i severitat crítica, i ambigüitat dels valors None.
- OBS05–OBS07: duplicació de llindars i agregacions, i nomenclatura inconsistent.
- OBS08–OBS09: latència VPN i reinicis Docker configurats però no implementats.
- OBS10–OBS11: activació de mètriques de PC Asterix i tractament inconsistent de dates futures.

La interpretació de casos de domini (estats de màquines, còpies de seguretat, inventaris i altres condicions compostes) continuarà als avaluadors específics. La histèresi i la persistència temporal genèrica queden ajornades.

## 10. Conclusió

El motor comú de regles i llindars està implementat i validat. Es mantenen l'aïllament de desenvolupament, la compatibilitat amb el model comú anterior i l'abast acordat. Queda pendent el commit i la sincronització del repositori abans del tancament formal.
