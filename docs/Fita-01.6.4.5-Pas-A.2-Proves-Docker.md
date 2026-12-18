# Fita 01.6.4.5.3 — Pas A.2

## Proves de caracterització de l'avaluador Docker existent

### Objectiu

Crear el fitxer `software/tests/test_evaluators_docker_legacy.py` amb proves unitàries de caracterització de l'avaluador Docker actual.

### Restriccions

- No modificar cap fitxer de `src/`.
- No modificar la configuració YAML.
- No modificar les proves existents.
- No modificar el collector ni els publishers.
- No implementar encara el model comú d'avaluació Docker.
- No efectuar commits.

### Implementació

Utilitzar pytest, fixtures i proves parametritzades, seguint les convencions del projecte.

Importar exclusivament la funció pública `avaluar_docker` del mòdul `lgt_tic_supervisor.evaluators.docker`.

Crear una fixture de configuració amb:

- CPU habilitada: avis 80, critic 95.
- Memòria habilitada: avis 80, critic 90.
- Contenidors habilitats.
- Health habilitat.
- Reinicis habilitats.

Crear una funció auxiliar `dades_docker()` que permeti generar dades de recursos i contenidors per a les diferents proves.

### Casos de prova

**1. Recursos**

Validar els llindars actuals de CPU:

- 0, 50 i 79.9: verd.
- 80 i 94.9: groc.
- 95 i 100: vermell.

Validar els llindars actuals de memòria:

- 0, 50 i 79.9: verd.
- 80 i 89.9: groc.
- 90 i 100: vermell.

Validar el valor, la unitat, l'estat i els missatges d'incidència.

**2. Contenidors sense stack**

Validar que els contenidors sense stack, amb stack buit o amb stack None no s'inclouen en les mètriques de contenidors ni generen incidències, independentment de l'estat operatiu i del health.

**3. Stacks simples**

Validar que un stack d'un únic contenidor:

- No genera incidències per l'estat operatiu.
- Retorna estat `none` si no existeix una incidència de health.
- Genera una incidència vermella si el health és `unhealthy` i està habilitat.
- No genera incidències de health si aquesta mètrica està deshabilitada.

Parametritzar els estats running, exited, paused, restarting, dead i created.

**4. Stacks compostos**

Validar que un stack amb diversos contenidors:

- Retorna verd per als contenidors running sense health unhealthy.
- Retorna vermell per als contenidors que no estan running.
- Retorna vermell per als contenidors running amb health unhealthy, si està habilitat.
- No avalua el health quan està deshabilitat.
- Genera una única incidència per contenidor quan coincideixen un estat no operatiu i un health unhealthy, segons el comportament actual.

**5. Agregació**

Validar:

- Absència d'incidències.
- Incidències grogues.
- Incidències vermelles.
- Combinació d'incidències de recursos i contenidors.
- Prevalença de la severitat màxima.

**6. Mètriques deshabilitades**

Validar que les mètriques deshabilitades no generen resultats ni incidències.

Comprovar també que, quan la supervisió de contenidors està deshabilitada, no s'avalua el health.

**7. Contracte de sortida**

Validar l'estructura completa del diccionari retornat:

- estat
- incidencies
- metriques
- metriques.recursos
- metriques.contenidors

Comprovar els camps stack, valor, health, unitat i estat dels contenidors.

**8. Comportaments que es modificaran deliberadament**

Crear un bloc de proves separat, identificat amb un comentari, per caracteritzar:

- CPU absent interpretada com a zero.
- Memòria absent interpretada com a zero.
- Col·lecció de contenidors absent interpretada com a buida.
- Diccionari de dades buit interpretat com a normal.
- Health starting sense incidència.
- Reinicis sense efecte sobre l'avaluació.

Aquestes proves han de validar el comportament actual, no el futur.

**9. Immutabilitat**

Comprovar mitjançant deepcopy que l'avaluador no modifica les dades ni la configuració rebudes.

### Criteris d'acceptació

- Totes les noves proves han de superar-se amb l'avaluador Docker actual.
- Les 1.049 proves preexistents han de continuar superant-se.
- No hi ha d'haver funcions de prova duplicades.
- L'únic fitxer nou ha de ser `software/tests/test_evaluators_docker_legacy.py`.
- No s'ha de modificar cap altre fitxer.
