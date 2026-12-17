# Fita 01.6.2 — Model comú d'avaluació

**Projecte:** LGT-TIC-Supervisor  
**Data:** 17 de desembre de 2026  
**Estat:** implementació validada; pendent de commit.

## 1. Objectiu i abast

Incorporar la base del model de cinc nivells d'acord amb el disseny de la Fita 01.6 i amb el model de referència de LagaliaNET. Separar severitat, qualitat, estat d'avaluació i disponibilitat, sense modificar encara els avaluadors existents ni les publicacions MQTT.

## 2. Estructura incorporada

```text
software/
├── src/lgt_tic_supervisor/evaluation/
│   ├── __init__.py
│   ├── models.py
│   └── summary.py
└── tests/
    ├── test_evaluation_models.py
    └── test_evaluation_summary.py
```

El paquet és independent dels collectors, avaluadors específics i publishers. No requereix noves dependències.

## 3. Enumeracions comunes

| Severity | Valor |
|---|---:|
| NORMAL | 0 |
| LOW | 1 |
| MEDIUM | 2 |
| HIGH | 3 |
| CRITICAL | 4 |

`None` representa una severitat no determinada, no un estat NORMAL.

| EvaluationQuality | Valor |
|---|---:|
| GOOD | 0 |
| PARTIAL | 1 |
| INSUFFICIENT | 2 |

`EvaluationStatus` és una StrEnum amb EVALUATED (`evaluated`), NO_RULE (`no_rule`), INVALID_DATA (`invalid_data`), PENDING (`pending`) i NOT_APPLICABLE (`not_applicable`).

`DataStatus` és una StrEnum amb UNKNOWN (`unknown`), AVAILABLE (`available`), STALE (`stale`) i UNAVAILABLE (`unavailable`). No s'ha implementat encara la gestió temporal de disponibilitat.

## 4. Models de resultats

Els tres models són dataclasses amb `frozen=True` i `slots=True`.

### 4.1. EvaluationResult

Camps: `metric`, `value`, `status`, `severity`, `instance`, `unit`, `message`. Els quatre darrers camps són opcionals i tenen valor inicial None.

| Estat | Severitat admesa |
|---|---|
| EVALUATED | NORMAL–CRITICAL obligatòria |
| NO_RULE | None |
| NOT_APPLICABLE | None |
| INVALID_DATA | None o severitat anterior |
| PENDING | None o severitat anterior |

Es valida el tipus de l'estat i de la severitat. `evaluated` és cert únicament per a EVALUATED; `abnormal` és cert únicament per a un resultat EVALUATED amb severitat superior a NORMAL. La possibilitat de conservar una severitat anterior prepara una futura integració temporal, però no implica que aquesta ja estigui implementada.

### 4.2. Incident

Camps: `severity`, `message`, `metric` i `instance` (els dos darrers opcionals). Només admet severitats LOW–CRITICAL del tipus Severity.

`to_dict()` genera una incidència estructurada amb els camps `nivell` (enter) i `missatge`, i opcionalment `metrica` i `instancia`.

Exemple il·lustratiu:

```json
{"nivell": 3, "missatge": "Ocupació elevada", "metrica": "storage.usage", "instancia": "hddpool"}
```

Es mantenen els noms dels camps existents; el canvi de tipus de nivell requerirà adaptar i validar els consumidors MQTT/HA.

### 4.3. EvaluationSummary

Camps: `severity`, `quality`, `available` i `incidents` (tupla buida per defecte). Encara no incorpora serialització del resum ni restriccions creuades entre camps: es concretaran durant la integració.

## 5. Operacions d'agregació

### 5.1. Severitat

`aggregate_severity()` retorna el màxim dels valors diferents de None. Si no hi ha cap severitat determinada, retorna None. Accepta iterables, inclosos generadors.

### 5.2. Qualitat

`aggregate_quality()` compta EVALUATED i PENDING com a vàlids, INVALID_DATA com a invàlid, i exclou NO_RULE i NOT_APPLICABLE.

| Condició | Qualitat |
|---|---|
| Cap avaluació vàlida | INSUFFICIENT |
| Almenys una vàlida i una invàlida | PARTIAL |
| Almenys una vàlida i cap invàlida | GOOD |

PENDING pot contribuir a GOOD sense severitat confirmada. La qualitat no equival a la severitat ni garanteix que totes les mètriques tinguin una severitat determinada. L'agregació entre serveis queda pendent.

## 6. Revisió dels avaluadors existents

S'han revisat Proxmox, ZFS, RRE i PC Asterix. Es conservaran els diccionaris jeràrquics de mètriques i els camps específics, inclòs `informacio` de PC Asterix. Durant la migració caldrà distingir mètriques informatives, deshabilitades, dades absents i anomalies reals; evitar convertir dades absents en zeros normals; i revisar els estats operatius deliberats. Docker, VPN i eines es revisaran durant la seva adaptació.

## 7. Validació

Resultats comunicats des de l'entorn de desenvolupament:

| Fase | Proves noves | Total acumulat |
|---|---:|---:|
| Base anterior | — | 286 |
| Enumeracions | 24 | 310 |
| Agregació | 26 | 336 |
| Models de resultats | 20 | 356 |
| Validació de coherència | 10 | 366 |

Resultat final: **366 passed in 0.47s**, 80 proves incorporades i cap regressió detectada per pytest. Els fitxers nous encara no estaven seguits per Git; cal comprovar el diff després d'incorporar-los a l'índex. No s'ha validat encara el nou model en producció ni amb Home Assistant.

## 8. Treball pendent

- Fita 01.6.3: motor comú de regles i llindars UPPER, LOWER i DISCRETE.
- Adaptació progressiva dels avaluadors i configuracions.
- Agregació entre serveis, tractament de fallades i disponibilitat.
- Adaptació MQTT i Discovery, preservació dels set dispositius i les 50 definicions d'entitats existents.
- Validació integral i migració a Home Assistant.

El motor temporal genèric queda fora de l'abast inicial. La supervisió existent continua utilitzant el model anterior fins a la seva adaptació.
