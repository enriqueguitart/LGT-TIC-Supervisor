# Fita 01.6.5 — Integració del model comú d'avaluació en el Supervisor

**Projecte:** LagaliaTIC — LGT-TIC-Supervisor  
**Data de validació:** 19 de desembre de 2026  
**Estat tècnic:** completada i validada en desenvolupament  
**Tancament Git:** pendent d'incorporar aquest document i efectuar el commit

## 1. Objectiu i abast

Integrar en l'orquestració real del Supervisor els avaluadors adaptats durant la Fita 01.6.4 i utilitzar el model comú d'avaluació per a la supervisió dels serveis i l'agregació global.

La fita manté la compatibilitat temporal amb el model original de tres colors i amb els missatges MQTT existents. No modifica les regles ni els llindars dels serveis, el Discovery de Home Assistant, els dashboards ni el desplegament en producció.

El criteri transversal aplicat és mantindre el programari senzill, entenedor, efectiu i fàcil de mantindre: reutilitzar els models i constructors existents, evitar avaluacions duplicades i limitar les adaptacions al contracte, l'orquestració, l'agregació i la publicació.

## 2. Punt de partida

- Branca `main`, sincronitzada amb `origin/main`.
- Commit de referència: `d13effa` — Fita 01.6.4.9 - Adaptacio de l'avaluador ZFS al model comu.
- Sis avaluadors adaptats al model comú: Proxmox, Docker, ZFS, RRE, VPN / Headscale i PC Asterix.
- Suite inicial: 3.926 proves, superades també després d'introduir el contracte complet.

El nucli encara consumia diccionaris legacy i agregava els serveis exclusivament a partir dels colors verd, groc i vermell.

## 3. Decisions tècniques

Les decisions D50–D63 es van aprovar durant el disseny. La D54 es va revisar i aprovar abans de la integració en el nucli, per preservar les particularitats dels adaptadors legacy.

| Decisió | Criteri adoptat |
|---|---|
| D50 | `ServiceEvaluation` és la font principal dels resultats de supervisió. |
| D51 | Una única avaluació de cada servei per cicle. |
| D52 | Contracte transitori basat en una tupla amb el resultat comú i el diccionari legacy. |
| D53 | Preservació de les quatre fases d'execució del servei. |
| D54 (revisada) | `executar_servei()` retorna una tupla `(ServiceEvaluation, str)` amb el resultat comú i el color legacy. |
| D55 | Els errors de configuració, adquisició i avaluació es representen com a supervisió no disponible. |
| D56 | Agregació de la severitat mitjançant `aggregate_severity()`. |
| D57 | Agregació de la qualitat dels serveis, diferenciant GOOD, PARTIAL i INSUFFICIENT. |
| D58 | Disponibilitat global afirmativa únicament amb almenys un servei i tots els serveis disponibles. |
| D59 | Preservació dels estats, incidències i payloads legacy sense repetir l'avaluació. |
| D60 | Incorporació progressiva dels camps comuns als missatges MQTT. |
| D61 | Aïllament de fallades i preservació de la recuperació entre cicles. |
| D62 | Proves proporcionades, reutilitzant i adaptant les existents. |
| D63 | Discovery, dashboards i implantació en producció fora de l'abast. |

## 4. Implementació

### 4.1. Contracte complet dels avaluadors

Els sis avaluadors disposen d'una interfície pública homogènia:

| Servei | Funció completa |
|---|---|
| Proxmox | `avaluar_complet_proxmox()` |
| Docker | `avaluar_complet_docker()` |
| ZFS | `avaluar_complet_zfs()` |
| RRE | `avaluar_complet_rre()` |
| VPN | `avaluar_complet_vpn()` |
| PC Asterix | `avaluar_complet_pc()` |

Cada funció retorna:

```python
tuple[ServiceEvaluation, dict]
```

El nucli tipa aquest resultat com a `ResultatAvaluacio = tuple[ServiceEvaluation, Avaluacio]`. Es mantenen les interfícies públiques comunes i legacy existents, amb els mateixos resultats. RRE i PC Asterix preserven la referència temporal opcional `now`.

### 4.2. Orquestració

El registre de serveis utilitza els avaluadors complets. `executar_servei()` manté les fases actuals:

1. Adquisició de dades.
2. Avaluació única i obtenció del resultat comú i legacy.
3. Construcció del payload i incorporació dels camps comuns.
4. Publicació MQTT.

El resultat retornat al cicle és `(ServiceEvaluation, estat_legacy)`. El Supervisor no torna a avaluar les dades ni dedueix la severitat comuna a partir del color legacy.

`executar_cicle()` retorna un `EvaluationSummary` agregat i manté la publicació de l'estat i l'uptime globals.

### 4.3. Agregació global

La funció `agregar_avaluacions()`, ubicada a `evaluators/supervisor.py`, reutilitza els models i components comuns.

| Dimensió | Comportament |
|---|---|
| Severitat | Màxima severitat determinada dels serveis; `None` si no n'hi ha cap. |
| Qualitat | GOOD si tots els serveis tenen qualitat GOOD; INSUFFICIENT si no hi ha serveis o tots tenen qualitat INSUFFICIENT; PARTIAL en la resta de combinacions. |
| Disponibilitat | Existeix almenys un servei i tots estan disponibles. |
| Incidències | Conjunt de les incidències comunes dels serveis, mantenint-les totes. |
| Color legacy | Agregació independent dels colors legacy originals dels serveis. |

Els nivells comuns són NORMAL (0), LOW (1), MEDIUM (2), HIGH (3) i CRITICAL (4). La severitat indeterminada no equival a NORMAL ni a CRITICAL.

Quan la llista de serveis és buida, el model comú retorna severitat indeterminada, qualitat INSUFFICIENT i disponibilitat falsa. El color global legacy conserva temporalment el comportament anterior (verd).

### 4.4. Errors i recuperació

| Fase amb error | Resultat comú | Compatibilitat |
|---|---|---|
| Configuració | No disponible; INSUFFICIENT sense severitat determinada | Vermell |
| Adquisició | No disponible; INSUFFICIENT sense severitat determinada | Vermell |
| Avaluació | No disponible; INSUFFICIENT sense severitat determinada | Vermell |
| Construcció del payload | Preserva el resultat d'avaluació obtingut | Preserva el color |
| Publicació MQTT | Preserva el resultat d'avaluació obtingut | Preserva el color |

Els errors s'enregistren al log i no interrompen la supervisió de la resta dels serveis. No es creen incidències operatives artificials ni s'assignen severitats crítiques a recursos dels quals no es disposa d'informació.

## 5. Contracte MQTT de transició

Es mantenen els topics i els identificadors existents, el comportament del publicador, la publicació amb QoS 1 i retain, i les proteccions vigents de l'entorn de desenvolupament.

### 5.1. Camps comuns

| Camp | Tipus JSON | Significat |
|---|---|---|
| `severitat` | Enter 0–4 o `null` | Severitat real del model comú; `null` representa severitat indeterminada. |
| `qualitat` | Text | GOOD, PARTIAL o INSUFFICIENT. |
| `disponible` | Booleà | Disponibilitat de la supervisió. |

### 5.2. Serveis individuals

Topic en desenvolupament: `lagaliatic/dev/supervisio/<servei>/estat`.

Es mantenen els camps legacy `estat`, `incidencies`, `metriques` i les dades específiques de cadascun dels serveis. PC Asterix conserva el seu constructor particular, inclosos els camps `informacio` i `kopia`.

S'incorporen els tres camps comuns i `incidencies_comunes`, que conté la serialització d'`Incident.to_dict()`. La llista legacy `incidencies` no es reemplaça.

Exemple parcial d'un estat individual normal:

```json
{
  "estat": "verd",
  "severitat": 0,
  "qualitat": "GOOD",
  "disponible": true,
  "incidencies": [],
  "incidencies_comunes": []
}
```

### 5.3. Supervisor global

Topic en desenvolupament: `lagaliatic/dev/supervisio/estat`.

Payload validat durant la prova real:

```json
{
  "estat": "verd",
  "severitat": 0,
  "qualitat": "GOOD",
  "disponible": true,
  "incidencies": [],
  "timestamp": "2026-12-19T15:33:12.247512+00:00"
}
```

Cada incidència global identifica el servei d'origen mitjançant el camp `servei`, juntament amb el nivell numèric `nivell`, el `missatge` i, quan estan disponibles, `metrica` i `instancia`.

El topic `lagaliatic/dev/supervisio/uptime` conserva el seu contracte anterior: `{"uptime_s": ...}`.

### 5.4. Limitacions de la transició

- El color legacy pot reflectir una penalització particular d'un adaptador que no equival a una severitat comuna. No s'ha d'utilitzar per reconstruir el model de cinc nivells.
- Davant d'una fallada de configuració, adquisició o avaluació que impedisca generar el payload individual, no es força una nova publicació del servei. L'últim missatge individual retingut pot continuar visible; el resum global reflecteix la reducció de cobertura.
- Els camps comuns ja estan disponibles en MQTT, però en aquesta fita no s'han creat les entitats Discovery corresponents ni adaptat les visualitzacions de Home Assistant.

## 6. Validació

### 6.1. Proves automatitzades

| Subfita | Validació | Total acumulat |
|---|---|---:|
| 01.6.5.3 | Contracte complet: 12 proves noves | 3.938 |
| 01.6.5.4 | Integració i agregació global: 15 proves noves | 3.953 |
| 01.6.5.5 | Publicació comuna: 2 proves noves | 3.955 |

**Resultat final:** 3.955 proves superades en 3,64 s, amb 29 casos addicionals respecte de les 3.926 proves de partida.

També s'han validat `uv lock --check`, la compilació amb `compileall` i `git diff --check`.

Les proves existents i noves cobreixen les interfícies comunes i legacy, l'execució única, la referència temporal, els cinc nivells de severitat, les combinacions de qualitat/disponibilitat, l'agregació d'incidències, les fallades d'adquisició/avaluació/publicació i la recuperació, la serialització JSON i l'aïllament MQTT.

### 6.2. Validació operativa a Asterix

S'ha executat un cicle real el 19/12/2026, al voltant de les 16:33 (hora local), amb el Discovery desactivat i els topics de desenvolupament.

| Servei | Legacy | Severitat | Qualitat | Disponible | Incidències comunes |
|---|---|---|---|---|---:|
| Proxmox | Verd | NORMAL (0) | GOOD | Sí | 0 |
| Docker | Verd | NORMAL (0) | GOOD | Sí | 0 |
| ZFS | Verd | NORMAL (0) | GOOD | Sí | 0 |
| RRE | Verd | NORMAL (0) | GOOD | Sí | 0 |
| VPN | Verd | NORMAL (0) | GOOD | Sí | 0 |
| PC Asterix | Verd | NORMAL (0) | GOOD | Sí | 0 |
| Supervisor global | Verd | NORMAL (0) | GOOD | Sí | 0 |

- Serveis registrats: 6.
- Configuracions carregades: 6.
- Publicacions MQTT confirmades pel publicador: 8/8 (sis individuals, estat global i uptime).
- Publicacions pendents: cap.
- Uptime publicat al final del cicle: 2 s.
- Aïllament MQTT de desenvolupament: comprovat.

La prova real valida l'adquisició, l'avaluació, l'agregació i la publicació normal dels sis serveis. Les anomalies i fallades es validen amb les proves automatitzades; no s'han provocat anomalies en els recursos reals. La confirmació MQTT no acredita, per si sola, que Home Assistant haja consumit o representat els missatges.

## 7. Estat de les subfites

| Subfita | Descripció | Estat |
|---|---|---|
| 01.6.5.1 | Revisió de l'orquestració | Completada |
| 01.6.5.2 | Disseny i decisions tècniques | Completada |
| 01.6.5.3 | Contracte únic dels avaluadors | Completada |
| 01.6.5.4 | Integració i agregació global | Completada |
| 01.6.5.5 | Publicació i compatibilitat | Completada |
| 01.6.5.6 | Validació integral i documentació | Completada tècnicament; commit pendent |

## 8. Fitxers afectats

Codi productiu (sota `software/src/lgt_tic_supervisor/`):

- `core/models.py`
- `core/services.py`
- `core/supervisor.py`
- `evaluators/proxmox.py`
- `evaluators/docker.py`
- `evaluators/zfs.py`
- `evaluators/rre.py`
- `evaluators/vpn.py`
- `evaluators/pc_asterix.py`
- `evaluators/supervisor.py`

Proves (sota `software/tests/`):

- `test_evaluation_complete.py` (nou)
- `test_core.py`
- `test_supervisor.py`
- `test_service_isolation.py`
- `test_mqtt_isolation.py`

No s'han modificat els models comuns, les regles i els llindars dels serveis, els col·lectors, les dependències, el publicador MQTT ni el Discovery de Home Assistant.

## 9. Conclusions i actuacions posteriors

El Supervisor utilitza el model comú de cinc nivells com a font principal de l'avaluació, conserva els resultats independents dels sis serveis, calcula el resum global i publica els resultats per MQTT. La compatibilitat legacy queda confinada a la transició del contracte i la publicació.

Queden fora d'aquesta fita:

- Incorporació del model comú en el Discovery i els dashboards de Home Assistant.
- Validació de la recepció i representació efectiva en Home Assistant de desenvolupament.
- Eliminació definitiva dels adaptadors legacy, quan ja no siguen necessaris.
- Implantació i validació en producció.

Missatge de commit proposat:

```text
Fita 01.6.5 - Integracio del model comu d'avaluacio en el Supervisor
```
