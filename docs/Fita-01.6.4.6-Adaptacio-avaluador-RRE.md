# Fita 01.6.4.6 — Adaptació de l'avaluador RRE al model comú

**Projecte:** LGT-TIC-Supervisor  
**Data:** 18 de desembre de 2026  
**Estat:** Implementació i validació local completades; commit pendent.

## 1. Objectiu i abast

Migrar l'avaluació del repositori de recuperació extern (RRE) al model comú de cinc severitats, mantenint la interfície de tres colors consumida pel Supervisor actual. El backup té periodicitat diària. No es modifica el col·lector MQTT, el registre de serveis, l'orquestració ni els publicadors.

## 2. Decisions de disseny

| Decisió | Implementació |
|---|---|
| D01 | Mantenir el col·lector RRE existent. |
| D02 | Classificar els codis de sortida i separar errors operatius de dades invàlides. |
| D03 | Aplicar quatre llindars temporals per obtenir cinc severitats. |
| D04 | Validar tipus, zona horària, timestamps futurs i configuració. |
| D05 | Preservar el contracte legacy mitjançant l'adaptador comú i les particularitats RRE. |
| D06 | Permetre injectar el rellotge de referència per a proves deterministes. |
| D07 | Incorporar un component temporal comú reutilitzable. |
| D08 | Actualitzar la configuració YAML amb regles habilitables i llindars explícits. |

## 3. Arquitectura resultant

El registre de serveis continua invocant `avaluar_rre(dades, config)`. Aquesta funció delega en `avaluar_servei_rre()`, que construeix les regles amb `construir_regles_rre()`, prepara les dades i utilitza `Evaluator` i `build_service_evaluation()` per obtenir un `ServiceEvaluation`. L'adaptador converteix aquest resultat al contracte anterior.

```text
Col·lector MQTT RRE (sense canvis)
  → avaluar_rre() [interfície existent]
      → avaluar_servei_rre()
          → construcció de regles + component temporal
          → Evaluator + agregació comuna
          → ServiceEvaluation
      → conversió legacy
  → Supervisor i publicadors existents
```

## 4. Mètriques i regles

| Mètrica | Funció |
|---|---|
| `rre.backup.exit_code` | Resultat tècnic del backup; conserva el codi original. |
| `rre.backup.age_hours` | Antiguitat del resultat en hores, sense arrodonir. |
| `rre.backup.exit_reason` | Motiu informatiu, sense regla ni contribució a la severitat. |

### 4.1. Resultat tècnic

| Codi | Classificació | Severitat | Legacy |
|---|---|---|---|
| 0 | success | NORMAL | verd |
| 70, 130 | incomplete | MEDIUM | groc |
| Altres enters | error | HIGH | vermell |
| Absent o tipus invàlid (inclosos booleans) | INVALID_DATA | Sense severitat | vermell |

Els codis 70 i 130 es mantenen agrupats com a backup no completat; no s'atribueix una semàntica individual no confirmada.

### 4.2. Frescor

| Antiguitat (h) | Severitat | Legacy |
|---|---|---|
| 0 ≤ h < 26 | NORMAL | verd |
| 26 ≤ h < 38 | LOW | groc |
| 38 ≤ h < 50 | MEDIUM | groc |
| 50 ≤ h < 74 | HIGH | vermell |
| h ≥ 74 | CRITICAL | vermell |

Els llindars són inclusius en el límit inferior. Es conserva el comportament legacy per a antiguitats vàlides: groc a partir de 26 hores i vermell a partir de 50 hores. L'arrodoniment a un decimal només s'aplica a la presentació legacy.

## 5. Component temporal comú

Fitxer: `software/src/lgt_tic_supervisor/evaluation/temporal.py`.

- `parse_timestamp(value)`: accepta timestamps ISO o objectes datetime amb zona horària i els normalitza a UTC.
- `calculate_age_hours(value, *, now=None, future_tolerance_hours=0.0)`: calcula l'antiguitat sense arrodonir; permet injectar una referència temporal i una tolerància futura no negativa i finita.
- Rebutja timestamps absents, invàlids, sense zona horària o futurs fora de la tolerància. RRE utilitza tolerància zero.
- Les dates extremes que desborden el rang UTC es converteixen en `ValueError`, evitant una excepció no controlada a RRE.
- Les dues funcions formen part de la interfície pública d'avaluació.

El component no incorpora regles de severitat ni llindars específics de serveis. La reutilització en PC Asterix i Eines queda pendent de les seves respectives migracions.

## 6. Qualitat, disponibilitat i incidències

La severitat global és la màxima severitat de les mètriques avaluades. Les dades invàlides no generen severitat operativa en el model comú. La qualitat és GOOD quan les dades avaluables són correctes, PARTIAL quan conviuen resultats vàlids i invàlids, i INSUFFICIENT quan no hi ha resultats avaluats. Un diccionari no buit indica disponibilitat del servei; les dades absents o de tipus incorrecte indiquen indisponibilitat.

Les mètriques sense regla no penalitzen la qualitat. Les incidències comunes corresponen a anomalies operatives; l'adaptador legacy afegeix incidències vermelles per dades invàlides i força l'estat global vermell. Les mètriques deshabilitades no es publiquen al contracte legacy. Si totes dues regles estan deshabilitades, la qualitat és INSUFFICIENT i l'estat legacy és vermell.

## 7. Configuració definitiva

`software/conf/serveis/rre.yaml`:

```yaml
servei: rre
metriques:
  backup:
    enabled: true
freshness:
  enabled: true
  # Antiguitat del resultat de la còpia, en hores.
  low_hours: 26
  medium_hours: 38
  high_hours: 50
  critical_hours: 74
```

Es validen les seccions obligatòries, els indicadors booleans i els llindars numèrics positius, finits i estrictament creixents, fins i tot quan la regla està deshabilitada. La configuració anterior no és compatible amb el nou constructor: cal desplegar el codi i el YAML conjuntament.

## 8. Compatibilitat legacy

Es manté l'estructura `estat`, `incidencies` i `metriques`, amb les mètriques `backup`, `frescor` i `estat`. Es conserven el codi original, el motiu, el timestamp original quan és present i el format de l'antiguitat. Les dades invàlides es tracten explícitament com a vermell en aquesta capa, sense modificar el comportament comú dels altres serveis.

Els missatges de dades invàlides són més específics que els antics. L'ordre d'incidències pot variar en combinacions de dades invàlides i anomalies operatives, ja que les incidències de dades invàlides s'afegeixen després de les comunes. No s'ha establert que l'ordre sigui un requisit del consumidor.

## 9. Fitxers afectats

Tots els camins següents són relatius a `software/`.

| Fitxer | Actuació |
|---|---|
| `conf/serveis/rre.yaml` | Modificat |
| `src/lgt_tic_supervisor/evaluation/__init__.py` | Modificat |
| `src/lgt_tic_supervisor/evaluation/temporal.py` | Nou |
| `src/lgt_tic_supervisor/evaluators/rre.py` | Modificat |
| `tests/test_evaluation_api.py` | Modificat |
| `tests/test_evaluation_temporal.py` | Nou |
| `tests/test_evaluators_rre.py` | Nou |
| `tests/test_evaluators_rre_legacy.py` | Nou |

## 10. Validació final

| Bloc | Proves superades |
|---|---:|
| Component temporal | 75 |
| Configuració i regles RRE | 127 |
| Avaluador comú RRE | 119 |
| Compatibilitat legacy RRE | 100 |
| Total específic RRE i temporal | 421 |
| Compatibilitat comuna (bloc existent, validat abans de la correcció final) | 88 |
| Total global | 1935 |

Resultat global final: **1935 passed in 1.30s**. Increment respecte de les 1512 proves inicials: 423 proves (421 específiques i dues de la interfície pública). Dependències: 16 paquets resolts, `uv lock --check` correcte. Compilació i `git diff --check` correctes.

## 11. Conclusions i tancament

La migració RRE al model comú i el component temporal reutilitzable estan implementats i validats localment. No s'han detectat regressions en les proves executades. No s'ha fet una validació amb el servei MQTT real de producció en aquesta fita. Queden pendents la incorporació del document al repositori, el commit i la publicació. La migració de PC Asterix i Eines queda fora de l'abast actual.
