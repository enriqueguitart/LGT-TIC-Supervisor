# Fita 01.6.4.5.3 — Pas C: Adaptador de compatibilitat Docker

## Objectiu

Substituir la implementació antiga de `avaluar_docker(dades, config)` per un adaptador del model comú ja validat. Referència inicial: 1.455 proves superades (322 del model comú Docker i 84 de caracterització).

## Abast i restriccions

Treballar des de `software`. Modificar únicament `src/lgt_tic_supervisor/evaluators/docker.py`, `conf/serveis/docker.yaml` i les proves Docker necessàries. No modificar el collector, el motor comú, l'orquestrador, els publishers ni Home Assistant. No fer commit. No introduir un segon motor ni duplicar regles, llindars o conversions de severitat.

## C.1 — Configuració

Conservar els altres camps del YAML existent i substituir `avis` i `critic` de CPU i memòria pels llindars següents:

```yaml
metriques:
  cpu:
    enabled: true
    thresholds:
      low: 70
      medium: 80
      high: 90
      critical: 95
  memoria:
    enabled: true
    thresholds:
      low: 70
      medium: 80
      high: 85
      critical: 90
  contenidors:
    enabled: true
  health:
    enabled: true
  reinicis:
    enabled: true
```

No implementar l'avaluació de reinicis. No mantenir una conversió implícita dels llindars antics.

## C.2 — Adaptador

- Mantenir la signatura pública `avaluar_docker(dades, config)`.
- Invocar `avaluar_servei_docker` una sola vegada. Eliminar tota la lògica antiga de llindars, incidències i agregació.
- Reutilitzar `to_legacy_metric_state` i `to_legacy_evaluation` del mòdul `evaluation.compatibility`. No redefinir el mapa de severitats.
- Indexar els resultats per `(metric, instance)` per evitar col·lisions entre contenidors.
- Retornar exactament les claus `estat`, `incidencies`, `metriques`. Les incidències mantenen `nivell` i `missatge`, amb dues incidències quan estat i health són anòmals simultàniament.
- Reconstruir `metriques.recursos.cpu` i `metriques.recursos.memoria` només si estan habilitades, amb `valor`, `unitat` i `estat`. No inventar zeros quan falten dades. Ometre `recursos` si ambdues estan deshabilitades.
- Incloure `metriques.contenidors` quan està habilitada, encara que sigui buit. Reconstruir els registres a partir de les instàncies avaluades i les metadades originals validades: `stack`, `valor` (estat operatiu original; `unknown` si absent), `health`, `unitat: null`, `estat`. No tornar a classificar els stacks ni avaluar les dades. Si l'inventari és invàlid, retornar la col·lecció buida, sense presentar registres no validats.
- No publicar `docker.containers.inventory` al contracte antic; el resultat ja influeix en el resum comú.
- No modificar les entrades. Gestionar dades absents o malformades sense excepcions accidentals; mantenir els errors explícits de configuració.

### Estat individual dels contenidors

Aplicar les conversions comunes als resultats d'estat i health. Prioritzar INVALID_DATA (vermell); altrament seleccionar la màxima severitat dels resultats EVALUATED i convertir-la amb `to_legacy_severity`. Si no hi ha cap resultat avaluat, retornar `none`. Excepció de presentació aprovada: si l'estat operatiu és NOT_APPLICABLE i el health és NORMAL, retornar `none`, no `verd`. Aquesta excepció no altera el resum comú.

| Estat operatiu | Health | Estat antic |
|---|---|---|
| NOT_APPLICABLE | NOT_APPLICABLE o NO_RULE | none |
| NOT_APPLICABLE | NORMAL | none |
| NOT_APPLICABLE | LOW | groc |
| NOT_APPLICABLE | CRITICAL | vermell |
| NORMAL | NORMAL, NOT_APPLICABLE o NO_RULE | verd |
| HIGH | CRITICAL | vermell |
| INVALID_DATA | qualsevol | vermell |
| qualsevol | INVALID_DATA | vermell |

L'estat global i les incidències han de provenir exclusivament de `to_legacy_evaluation`. Una qualitat PARTIAL amb severitat NORMAL dona groc; INSUFFICIENT o servei no disponible dona vermell. No generar incidències operatives artificials per dades invàlides.

## C.3 — Proves

Conservar les 322 proves del model comú. Revisar individualment les 84 proves de caracterització i migrar-ne les fixtures al nou YAML. Mantenir els casos i les assercions que continuen vigents; actualitzar només les expectatives afectades per decisions aprovades. Renomenar les proves de comportament antic que ara validen el nou comportament. No deixar proves obsoletes saltades ni xfail. Documentar els canvis d'expectatives.

Cobrir explícitament:

- Fronteres dels quatre llindars de CPU i memòria i conversió als tres nivells antics.
- CPU/memòria absents o invàlides: valor original o None, mai zero inventat, estat vermell individual.
- Inventari buit vàlid versus absent o malformat; qualitat parcial o insuficient segons les altres mètriques.
- Stacks simples amb estat operatiu no aplicable, health healthy/starting/unhealthy, absent, desconegut i deshabilitat.
- Stacks compostos amb tots els estats aprovats, inclòs created (groc), estat desconegut (dada invàlida) i dues anomalies simultànies.
- Contenidors sense stack ignorats, múltiples instàncies independents, conservació de metadades i contracte exacte.
- Mètriques deshabilitades, totes les regles deshabilitades, dades buides i malformades, reinicis sense efecte, immutabilitat.
- Verificar amb una prova que l'adaptador invoca el model comú una sola vegada i que el resum global coincideix amb la conversió comuna.
- Carregar el YAML real amb el mecanisme de configuració existent i comprovar que és acceptat per `construir_regles_docker` i per l'adaptador.

## C.4 — Validació

```bash
uv run pytest -q tests/test_evaluators_docker.py tests/test_evaluators_docker_legacy.py
uv run python -m compileall -q src tests
uv run pytest -q
git diff --check
git status --short
git diff --stat
```

Criteris: totes les proves superades, sense regressions ni pèrdua de cobertura; cap canvi fora de l'abast; una única implementació de l'avaluació Docker; contracte antic preservat amb els canvis semàntics aprovats. Informar del nombre final de proves i de qualsevol desviació. Si cal renomenar el fitxer de proves legacy, indicar-ho i adaptar l'ordre de validació.

## Hipòtesis i limitacions

Es mantenen les decisions del pas B: CPU sense màxim artificial, health absent o None com a no aplicable provisionalment fins a confirmar el productor MQTT, inventari malformat invalidat íntegrament. No modificar la configuració de producció desplegada ni iniciar publicacions MQTT en aquest pas. La validació integral correspon al pas D.
