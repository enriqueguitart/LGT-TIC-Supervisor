# Fita 01.6.4.5 — Adaptació de l’avaluador Docker al model comú d’avaluació

**Projecte:** LGT-TIC-Supervisor  
**Data:** 18 de desembre de 2026  
**Estat:** validació tècnica completada; commit pendent.

## 1. Objectiu i abast

Migrar l’avaluador Docker al model comú de cinc severitats (NORMAL, LOW, MEDIUM, HIGH, CRITICAL), mantenint el contracte de tres nivells consumit pel Supervisor i Home Assistant. No es modifica el collector, el motor comú, l’orquestrador, els publishers ni Home Assistant.

## 2. Decisions de disseny

| ID | Decisió |
|---|---|
| D36 | Limitar l’abast a l’avaluador, configuració i proves. |
| D37 | Quatre llindars configurables per CPU i memòria. |
| D38 | Ignorar contenidors sense stack; estat operatiu no aplicable als stacks simples; avaluar-lo als compostos. |
| D39 | Avaluar health independentment de l’estat operatiu. |
| D40 | No substituir dades absents per zero; distingir inventari buit i absent. |
| D41 | Ajornar l’avaluació de reinicis fins a disposar de criteris temporals. |
| D42 | Mantenir avaluar_docker com a adaptador del contracte antic, reutilitzant la compatibilitat comuna. |
| D43 | Caracteritzar el comportament anterior abans de migrar-lo i validar els canvis aprovats. |
| D44 | CPU numèrica finita no negativa, sense màxim; memòria entre 0 i 100. |
| D45 | Incorporar una mètrica interna de qualitat de l’inventari. |
| D46 | Permetre dues incidències independents per estat i health del mateix contenidor. |
| D47 | Mantenir temporalment l’avaluador i YAML antics durant el pas B; substituir-los al pas C. |
| D48 | Adoptar el mapa YAML thresholds amb low, medium, high i critical. |
| D49 | Considerar provisionalment health absent o None com a no aplicable. |

## 3. Regles i configuració

| Recurs | LOW | MEDIUM | HIGH | CRITICAL |
|---|---:|---:|---:|---:|
| CPU (%) | 70 | 80 | 90 | 95 |
| Memòria (%) | 70 | 80 | 85 | 90 |

Per sota del primer llindar: NORMAL. Els llindars són inclusius i estrictament creixents. Es valida el tipus booleà dels camps enabled i el domini numèric dels llindars.

| Estat operatiu (stack compost) | Severitat |
|---|---|
| running | NORMAL |
| created | MEDIUM |
| restarting, paused, removing | HIGH |
| exited, dead | CRITICAL |
| Absent o desconegut | INVALID_DATA (qualitat, no severitat) |

| Health | Resultat |
|---|---|
| healthy | NORMAL |
| starting | LOW |
| unhealthy | CRITICAL |
| Absent o None | NOT_APPLICABLE |
| Desconegut | INVALID_DATA |

Els contenidors sense stack s’ignoren. Als stacks simples, l’estat operatiu no s’avalua, per permetre aturades voluntàries. El health sí que s’avalua si està habilitat i és aplicable. Un inventari buit vàlid és NORMAL; un inventari absent o malformat és INVALID_DATA. Si un registre invalida l’inventari, no es dedueix la cardinalitat dels stacks a partir d’informació parcial.

## 4. Arquitectura implementada

- `construir_regles_docker(config)`: valida la configuració i construeix les regles comunes.
- `avaluar_servei_docker(dades, config)`: executa Evaluator i retorna ServiceEvaluation mitjançant build_service_evaluation.
- `avaluar_docker(dades, config)`: invoca una vegada el model comú i adapta el resultat al contracte antic.
- `_estat_legacy_contenidor()`: combina els resultats operatiu i health, preservant la semàntica dels stacks simples.

Mètriques: `docker.resources.cpu`, `docker.resources.memory`, `docker.container.state`, `docker.container.health`, `docker.containers.inventory`. Les mètriques per contenidor utilitzen el nom com a instància. L’inventari intern no s’exposa com a mètrica del contracte antic.

## 5. Compatibilitat

NORMAL → verd; LOW i MEDIUM → groc; HIGH i CRITICAL → vermell. Es reutilitzen `to_legacy_evaluation`, `to_legacy_metric_state` i `to_legacy_severity`. Es mantenen les claus `estat`, `incidencies` i `metriques`, amb recursos i contenidors segons configuració. Les dades invàlides d’un contenidor es projecten a vermell; un stack simple amb health normal o no aplicable conserva none. La resta de severitats avaluades es combinen pel màxim. La qualitat del servei també intervé en la conversió comuna de l’estat global.

Canvis funcionals intencionats: nous llindars, absència de zeros artificials, distinció entre inventari absent i buit, health starting com a LOW, incidències independents i tractament explícit de dades invàlides. Els reinicis continuen sense efecte.

## 6. Implementació i validació

| Pas | Resultat | Proves globals |
|---|---|---:|
| Referència inicial | Abans de Docker | 1049 |
| A | Caracterització: 84 casos | 1133 |
| B | Model comú: 322 casos | 1455 |
| C | Compatibilitat: 141 casos (57 més que A) | 1512 |
| D | Revisió final de codi, dependències i Git | 1512 (darrera execució) |

Darrera execució: compatibilitat Docker 141/141 (0,11 s); model comú Docker 322/322 (0,18 s); compatibilitat comuna 88/88 (0,06 s); globals 1512/1512 (1,17 s). Compilació i git diff --check sense errors informats. uv lock --check: 16 paquets resolts. Integració existent a core/services.py preservada. No s’han detectat regressions en les proves executades. Increment net: 463 casos (+44,1%).

## 7. Fitxers

- `software/conf/serveis/docker.yaml`
- `software/src/lgt_tic_supervisor/evaluators/docker.py`
- `software/tests/test_evaluators_docker.py`
- `software/tests/test_evaluators_docker_legacy.py`
- Documents de treball dels passos A.2, B i C i aquest document consolidat.

## 8. Pendents i limitacions

Confirmar amb el productor MQTT el significat dels percentatges CPU superiors al 100% i de health absent o None. Els llindars són decisions de disseny, no una calibració històrica. L’avaluació de reinicis queda ajornada. La validació efectuada és de codi i proves automatitzades; no acredita una execució real amb MQTT ni recepció a Home Assistant. La revisió final de referències als llindars antics s’ha limitat a l’avaluador i el YAML Docker.

## 9. Tancament

Validació tècnica completada. Pendent incorporar aquest document al repositori, decidir la conservació dels documents intermedis i efectuar el commit i push de tancament.
