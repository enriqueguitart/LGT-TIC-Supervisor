# Fita 01.6 — Disseny del model d'avaluació de cinc nivells

**Projecte:** LGT-TIC-Supervisor  
**Data:** 17 de desembre de 2026  
**Estat:** Disseny aprovat; implementació pendent

## 1. Objectiu i situació de partida

Migrar el model verd/groc/vermell a cinc nivells, alineat amb LagaliaNET, sense perdre informació operativa ni la separació dels dispositius MQTT de Home Assistant.

Referències de partida: LGT-TIC-Supervisor `c222745`, 286 proves superades en 0,48 s, repositori net i sincronitzat; LGT-Net-Supervisor `0491f6e`. S'han revisat el nucli, l'agregació, el model de referència de LagaliaNET, el publicador MQTT i els set mòduls de Discovery. No s'ha modificat el codi.

## 2. Model comú

```python
from enum import IntEnum

class Severity(IntEnum):
    NORMAL = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4
```

La severitat és independent de l'estat operatiu i de la disponibilitat de les dades. `None` representa una severitat no determinada; no és un sisè nivell. L'agregació selecciona la màxima severitat determinada, amb resultat `None` si no n'hi ha cap.

| Camp | Valors | Significat |
|---|---|---|
| estat | 0–4 o null | Severitat determinada |
| qualitat | 0, 1, 2 | Correcta, parcial, insuficient |
| disponibilitat | true/false | Disponibilitat de l'adquisició |

Una adquisició fallida implica disponibilitat falsa, qualitat 2 i severitat actual no determinada. Una adquisició correcta sense avaluacions vàlides implica qualitat 2 i severitat no determinada. Una anomalia crítica confirmada pot tenir qualitat 0. Cal definir explícitament l'agregació de qualitat i disponibilitat globals i el tractament dels errors interns i de publicació.

Les regles UPPER i LOWER utilitzen límits inclusius i la màxima severitat aplicable. DISCRETE associa valors operatius a severitats. Els llindars han de ser coherents, finits i configurables quan correspongui. No cal utilitzar tots els nivells en cada regla. Els llindars concrets es revisaran servei per servei. No s'aplicarà una conversió automàtica de groc o vermell a una severitat nova sense justificació.

## 3. Arquitectura

```text
src/lgt_tic_supervisor/
├── acquisition/
├── collectors/
├── configuration/
├── core/
├── evaluation/             # nou
│   ├── __init__.py
│   ├── models.py
│   ├── rules.py
│   ├── evaluator.py
│   └── summary.py
├── evaluators/             # específics de cada servei
├── publishers/
│   └── discovery.py        # nou, operacions comunes
└── main.py
```

Es conserva el catàleg de serveis i l'estructura del motor d'execució. El model comú concentra severitat, regles, avaluació genèrica i agregació. Els avaluadors específics mantenen el coneixement del domini. No s'incorpora encara el motor temporal complet ni una biblioteca compartida entre projectes.

## 4. Contracte MQTT i Home Assistant

Es manté el transport MQTT amb QoS 1, retenció, confirmació, validació de topics i timestamp UTC. Els topics de dades del Discovery es construiran a partir de la configuració MQTT. Es preservaran els identificadors interns, unique_id i topics de configuració Discovery en la migració de producció, amb validació prèvia a Home Assistant. Els noms visibles adoptaran LagaliaTIC.

El payload conceptual incorpora `estat`, `qualitat`, `disponibilitat`, `incidencies` (llista estructurada), `timestamp` i, quan correspongui, `entitats`. Es preserven `metriques`, `dades` i els camps particulars, incloent `informacio` i `kopia` de PC Asterix. El format definitiu i els tipus dels camps es validaran amb les plantilles existents.

Cal publicar informació de supervisió quan falla l'adquisició o l'avaluació, evitar que les dades retingudes semblin actuals i conservar les últimes dades vàlides identificant-ne la frescor. El mecanisme concret de caducitat, timestamps de mostra i disponibilitat de Home Assistant queda pendent de disseny detallat. Un error de publicació no s'ha de confondre amb una anomalia del servei.

### 4.1. Inventari de regressió

| Dispositiu (prefix identificador) | Entitats existents | Noves previstes | Total previst |
|---|---:|---:|---:|
| homenetwork_supervisor | 2 | 4 | 6 |
| homenetwork_proxmox | 7 | 2 | 9 |
| homenetwork_docker | 7 | 3 | 10 |
| homenetwork_zfs | 11 | 4 | 15 |
| homenetwork_rre | 5 | 3 | 8 |
| homenetwork_vpn | 5 | 4 | 9 |
| homenetwork_pc_asterix | 13 | 2 | 15 |
| **Total** | **50** | **22** | **72** |

Inventari dels sufixos dels unique_id existents:

- Supervisor: estat, uptime.
- Proxmox: estat, cpu, memoria, temperatura, uptime, incidencies, detall_incidencies.
- Docker: estat, cpu, memoria, memoria_usada, memoria_total, contenidors, incidencies.
- ZFS: estat, hddpool_capacitat, rpool_capacitat, hddpool_errors_read, hddpool_errors_write, hddpool_errors_checksum, hddpool_scrub, rpool_errors_read, rpool_errors_write, rpool_errors_checksum, rpool_scrub.
- RRE: estat, incidencies, exit_code, motiu, timestamp.
- VPN: estat, headscale, versio, nodes_actius, nodes_no_actius.
- PC Asterix: eines_estat, eines_darrera_execucio, eines_antiguitat, eines_total, eines_errors, estat, cpu_temperatura, nvme_temperatura, acpi_temperatura, kopia_versio, kopia_fonts, incidencies, detall_incidencies.

Cinc entitats comunes: estat, qualitat, disponibilitat, incidencies i detall_incidencies. El resum dels serveis es pot publicar com a atribut del sensor global. Les 72 entitats són una previsió, no un recompte de producció. L'inventari de 50 prové del codi, no del registre real de Home Assistant.

## 5. Decisions aprovades

| ID | Decisió |
|---|---|
| D01 | Enumeració numèrica de cinc nivells. |
| D02 | Agregació per màxima severitat. |
| D03 | Disponibilitat independent de severitat. |
| D04 | Avaluació específica de cada servei. |
| D05 | Llindars configurables quan correspongui. |
| D06 | Alineació semàntica amb LagaliaNET. |
| D07 | Adaptació del contracte MQTT. |
| D08 | Retirada del model antic un cop migrat. |
| D09 | Dispositiu MQTT independent per element supervisat. |
| D10 | Preservació de dades operatives i entitats. |
| D11 | Dispositiu Supervisor global dedicat. |
| D12 | Cinc nivells individuals i globals. |
| D13 | Homogeneïtzació de l'arquitectura de publicació dels Supervisors. |
| D14 | Conservació del motor d'execució i catàleg de serveis. |
| D15 | Separació dels errors de supervisió i anomalies supervisades. |
| D16 | Absència d'avaluacions vàlides no implica NORMAL. |
| D17 | Enumeració Severity idèntica a LagaliaNET. |
| D18 | Camps estat, qualitat i disponibilitat homogenis. |
| D19 | Severitat no determinada representada per None. |
| D20 | Criteris UPPER, LOWER i DISCRETE. |
| D21 | No exigir tots els nivells en cada mètrica. |
| D22 | Ajornar l'avaluació temporal genèrica. |
| D23 | Projectes independents sense biblioteca compartida encara. |
| D24 | Preservar camps específics dels dispositius. |
| D25 | Homogeneïtzar nomenclatura dels mòduls d'avaluació. |
| D26 | Conservar el transport MQTT actual. |
| D27 | Eliminar topics de dades fixos al Discovery. |
| D28 | Adoptar nomenclatura visible LagaliaTIC. |
| D29 | Preservar identificadors interns de Home Assistant. |
| D30 | Incorporar disponibilitat i caducitat. |
| D31 | Conservar incidències estructurades. |
| D32 | Adaptar atributs de severitat als cinc nivells. |
| D33 | Ampliar el resum global de supervisió. |
| D34 | Conservar les 50 entitats existents. |
| D35 | Cinc entitats comunes per dispositiu. |
| D36 | Centralitzar operacions comunes de Discovery. |
| D37 | Conservar valors, unitats i tipus operatius. |
| D38 | Proves de regressió MQTT i Discovery. |
| D39 | Mantenir aïllament desenvolupament/producció. |

## 6. Pla d'implementació

1. Documentar i aprovar el disseny (completat).
2. Implementar el model comú i les seves proves sense alterar encara el comportament existent.
3. Implementar regles, validació i avaluació per llindars.
4. Revisar i adaptar progressivament els avaluadors i configuracions de cada servei.
5. Adaptar el motor, l'agregació i el tractament d'errors.
6. Consolidar MQTT Discovery i verificar els identificadors i plantilles.
7. Integrar amb Home Assistant en un entorn aïllat i planificar el canvi a producció.
8. Validar integralment i documentar els resultats.

## 7. Validació i criteris d'acceptació

- Proves de severitat, límits inclusius, regles discretes, dades invàlides i agregacions buides o parcials.
- Proves específiques dels serveis, preservant els criteris operatius justificats.
- Revisió de les 286 proves de partida: adaptar les expectatives del contracte que canvia i preservar la cobertura de regressió; totes les proves finals han de superar-se.
- Validar errors d'adquisició, avaluació, construcció i publicació, recuperació i frescor.
- Verificar els 50 identificadors existents, valors, unitats, atributs i plantilles; contrastar el registre real de Home Assistant i les dependències de pantalles i automatitzacions.
- Validar l'aïllament MQTT de desenvolupament (`lagaliatic/dev/supervisio`, Discovery desactivat i proteccions contra publicacions de producció).
- No desplegar a producció fins a completar la validació i acordar la migració i reversió.

## 8. Treball pendent de concretar

Llindars i severitats per servei; estructura exacta dels resultats i incidències; política d'agregació de qualitat i disponibilitat; conservació i caducitat de dades; tractament d'errors de publicació; compatibilitat de plantilles i pantalles; procediment de migració de producció. La possible extensió de l'arquitectura de dispositius individuals a LagaliaNET es tractarà en una fita independent.
