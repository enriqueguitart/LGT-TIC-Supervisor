# Fita 01.6.4.5.3 — Pas B: Implementació del model comú Docker

## Objectiu i abast
Implementar `construir_regles_docker(config)` i `avaluar_servei_docker(dades, config)` a `software/src/lgt_tic_supervisor/evaluators/docker.py`, seguint el patró VPN i les decisions D36–D43. No substituir encara `avaluar_docker()` ni modificar la configuració de producció: el pas C farà el canvi conjuntament amb l'adaptador. No modificar el motor comú, collector, publishers, nucli ni proves legacy. No fer commits.

## Regles
Definir constants METRIC_CPU, METRIC_MEMORY, METRIC_CONTAINER_STATE, METRIC_CONTAINER_HEALTH i METRIC_INVENTORY amb identificadors `docker.resources.cpu`, `docker.resources.memory`, `docker.container.state`, `docker.container.health`, `docker.containers.inventory`.

Construir una tupla de regles genèriques amb `EvaluationRule`, `Threshold`, `DiscreteValue`, `RuleType` i `validate_rules`. Utilitzar `instance=nom` en avaluar contenidors, no en definir les regles genèriques.

Configuració nova per a les proves del model comú (no substituir encara el YAML existent):

```yaml
servei: docker
metriques:
  cpu:
    enabled: true
    thresholds: {low: 70, medium: 80, high: 90, critical: 95}
  memoria:
    enabled: true
    thresholds: {low: 70, medium: 80, high: 85, critical: 90}
  contenidors:
    enabled: true
  health:
    enabled: true
  reinicis:
    enabled: true
```

Validar estructura, booleans estrictes, quatre llindars numèrics finits i estrictament creixents; memòria entre 0 i 100 i CPU no negativa. Convertir errors de configuració a ErrorConfiguracio. Reinicis sense regla. Health només habilitat si contenidors i health estan habilitats.

Estat: running NORMAL, created MEDIUM, restarting/paused/removing HIGH, exited/dead CRITICAL. Health: healthy NORMAL, starting LOW, unhealthy CRITICAL. Inventari: regla discreta amb True NORMAL, habilitada amb contenidors; inventari absent o invàlid s'avalua amb DataStatus.UNAVAILABLE, no amb False com a anomalia.

## Avaluació
- Disponibilitat del servei: diccionari no buit, com VPN. No modificar entrades.
- CPU i memòria: conservar valor original, unitat %, sense substituir absències per zero. Rebutjar booleans, tipus no numèrics, infinits, NaN, negatius i memòria superior a 100. CPU superior a 100 admesa provisionalment fins a confirmar productor MQTT.
- Inventari: diccionari buit vàlid; absent, null, llista o estructura malformada invàlids. Validar noms no buits i entrades diccionari; no permetre que una entrada malformada provoqui excepció o converteixi un stack compost en simple inadvertidament. Si l'inventari és malformat, marcar-lo invàlid i no inferir cardinalitats.
- Ignorar contenidors sense stack (absent, None o buit); un stack no buit ha de ser una cadena vàlida. Agrupar per stack.
- Estat operatiu de stack simple: applicable=False. Stack compost: avaluar estat; absent o desconegut INVALID_DATA. Health independent; None o camp absent es considera provisionalment sense healthcheck (confirmar contracte productor); valors desconeguts INVALID_DATA. Regles deshabilitades no penalitzen qualitat. No avaluar contenidors si supervisió deshabilitada.
- Utilitzar `dataclasses.replace` per als missatges d'anomalia, conservant els missatges originals de CPU, memòria, estat i unhealthy; missatge específic per starting. Incloure nom i stack. Conservar instance en els resultats.
- Construir `ServiceEvaluation` amb `build_service_evaluation(service="docker", results=..., available=...)`. No implementar agregació paral·lela. Estat i health anòmals generen incidències independents.

## Proves
Crear `software/tests/test_evaluators_docker.py`. Cobrir configuració vàlida i invàlida, regles i activació, fronteres dels quatre llindars, CPU superior a 100, dades numèriques invàlides, inventari buit/absent/malformat, stacks simples/compostos, contenidors sense stack, tots els estats i health, instàncies independents, dues incidències simultànies, qualitat GOOD/PARTIAL/INSUFFICIENT, disponibilitat, regles deshabilitades i immutabilitat. No duplicar noms de proves.

## Acceptació
Les 1.133 proves existents han de continuar superant-se íntegrament durant aquest pas, ja que l'adaptador antic queda intacte. Totes les noves proves han de superar-se. Compilació i git diff --check correctes. Només modificar docker.py i crear el fitxer de proves, a banda d'aquest document. El YAML i les proves legacy s'adaptaran al pas C.

## Decisions tècniques pendents de confirmació
Abans d'executar aquestes instruccions, confirmar la mètrica d'inventari, el domini CPU sense màxim, la interpretació de health absent i el format YAML proposat. No s'ha inspeccionat el productor MQTT. No implementar canvis addicionals sense aprovació.
