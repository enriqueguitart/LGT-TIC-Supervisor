# Fita 01.4 — Revisió i incorporació del codi font

**Projecte:** LGT-TIC-Supervisor  
**Data:** 16 de desembre de 2026  
**Estat:** Validació tècnica completada; commit pendent  
**Referència:** Fita 01.3, commit `ba82d3c`

## 1. Objectiu i abast

Migrar selectivament el codi de HN-Supervisor al nou projecte LGT-TIC-Supervisor, preservant les funcionalitats útils, reduint duplicacions i preparant l'harmonització amb els cinc nivells de LGT-Net-Supervisor. La supervisió ha de detectar anomalies i informar-ne, no administrar els equips ni inventariar informació sense utilitat operativa.

La Fita 01.4 proporciona una base de codi adaptada que preserva el comportament original previst; l’equivalència amb equips reals resta pendent de validació. La consolidació interna i el canvi de severitats es plantegen com a fases diferenciades posteriors, amb validació pròpia. No s'ha modificat el sistema de producció.

## 2. Punt de partida

- Entorn nou: Python 3.14.10, uv i pytest; paquet `lgt-tic-supervisor` 0.1.0.
- Dependències: paho-mqtt, proxmoxer, python-dotenv, pyyaml i requests (suport del backend HTTPS de proxmoxer); pytest per a desenvolupament.
- Origen: còpia de producció `.migracio/hn-supervisor-produccio`, procedent de HN-Supervisor desplegat en LXC Debian 13.
- Referència arquitectònica: `HomeNetwork-HN-Supervisor-Arquitectura.md`, especialment els ADR-01 a ADR-08.
- Sis serveis actius: Proxmox, Docker, ZFS, RRE, VPN i PC Asterix. Temperatura i Eines són components auxiliars, no serveis independents.

## 3. Inventari i classificació

L'inventari inicial conté 85 fitxers i 20 directoris. El recompte de 6.677 línies Python inclou versions antigues i l'històric. El recompte de candidats actius és el següent (línies físiques, segons l'inventari original i `wc -l` dels fitxers revisats):

| Grup | Línies |
|---|---:|
| Collectors (7) | 686 |
| Evaluators (8) | 1.747 |
| Publishers (8) | 828 |
| main.py | 262 |
| config/environment.py | 11 |
| tests/test_eines.py | 185 |
| **Total Python candidat** | **3.719** |
| Resta de l'inventari Python | 2.958 |

Aquest recompte corregeix l'error aritmètic de la revisió inicial (3.649). Els sis YAML actius sumen 151 línies i no formen part del recompte Python.

### 3.1. Codi candidat a incorporar

| Grup | Fitxers |
|---|---|
| Collectors | docker.py, pc_asterix.py, proxmox.py, rre.py, temperatura.py, vpn.py, zfs.py |
| Evaluators | docker.py, eines.py, pc_asterix.py, proxmox.py, rre.py, supervisor.py, vpn.py, zfs.py |
| Publishers | mqtt.py, docker_discovery.py, pc_asterix_discovery.py, proxmox_discovery.py, rre_discovery.py, supervisor_discovery.py, vpn_discovery.py, zfs_discovery.py |
| Configuració | environment.py (adaptar), serveis/{docker,pc-asterix,proxmox,rre,vpn,zfs}.yaml |
| Orquestració | main.py (adaptar) |
| Proves | test_eines.py (convertir a pytest) |

Crear o conservar els `__init__.py` necessaris. No copiar indiscriminadament els scripts d'arrencada ni sobreescriure el pyproject.toml, uv.lock o README del projecte nou.

### 3.2. Exclusions proposades

- `historic/`, còpies de seguretat i versions antigues dels fitxers: conservar només a l'origen.
- `requirements.txt` buit: substituir la seva funció pel pyproject.toml existent.
- `config/estructura.yaml` i configuracions copies, immich, openproject i jellyfin: no referenciades pel flux Python actiu revisat; excloure provisionalment després de comprovar que no tenen consumidors externs.
- Scripts de desenvolupament antics: revisar-ne les funcions útils abans de recrear-los per a uv.
- Secrets, claus SSH, fitxers .env reals i dades temporals: no incorporar al repositori.

## 4. Arquitectura actual

```mermaid
flowchart TD
    M[main.py: cicle seqüencial] --> C[Collectors]
    C --> E[Evaluators]
    Y[Configuració YAML] --> E
    E --> P[Publishers MQTT]
    E --> G[Estat global]
    G --> P
    D[MQTT Discovery] --> P
    P --> H[Home Assistant]
    C --> S[Proxmox API / SSH / MQTT / HTTP]
```

El main carrega sis configuracions, publica Discovery i executa els sis serveis seqüencialment. Cada servei té un bloc de gestió d'excepcions. L'estat global és la severitat màxima i es publica juntament amb l'uptime. L'espera de 60 s es fa després de cada cicle; per tant, el període real és temps d'execució més 60 s.

### 4.1. Decisions arquitectòniques

Es proposa conservar els ADR-01, 02, 03, 04, 06, 07 i 08: separació supervisió/administració, Collector/Evaluator/Publisher, MQTT, Discovery, fonts dinàmiques, aïllament de fallades i HA com a visualització. L'ADR-05 (estat normalitzat) es manté durant la incorporació i s'actualitzarà en la migració funcional.

No es proposa reproduir el motor complet d'adquisició SNMP, normalització i processament de LGT-Net-Supervisor: les fonts TIC són heterogènies i els collectors actuals ja encapsulen les seves particularitats.

## 5. Revisió dels sis subsistemes

### 5.1. Proxmox

Fitxers: collectors/proxmox.py, collectors/temperatura.py, evaluators/proxmox.py, publishers/proxmox_discovery.py i proxmox.yaml (766 línies).

**Actual:** API Proxmox, nodes, CPU, memòria, uptime, VM/CT i emmagatzematge. La memòria de VM intenta utilitzar el guest agent i recorre a les dades API si falla. La temperatura s'obté localment de hwmon. Llindars CPU/memòria 80/95 %, temperatura 70/85 °C i disc 80/90 %. VM/CT aturats voluntàriament no generen incidència.

**Propostes:** conservar adquisició i fallback; validar dades absents en lloc de zero; detectar inventari buit; parametrizar TLS i timeout; verificar accés hwmon des del LXC i evitar atribuir la mateixa temperatura a diversos nodes; no avaluar emmagatzematge deshabilitat; aïllar errors parcials; parametrizar el node fix de Discovery. No crear sensors per cada VM/CT.

### 5.2. Docker

Fitxers: collector, evaluator, discovery i docker.yaml (429 línies).

**Actual:** JSON MQTT, CPU 80/95 %, memòria 80/90 %, estat i healthcheck dels contenidors agrupats per stacks. Els stacks individuals aturats no generen incidència; els múltiples sí quan un contenidor no està operatiu. Els contenidors sense stack s'ignoren.

**Propostes:** conservar inicialment aquestes regles; compartir adquisició MQTT amb RRE; validar frescor del missatge i camps obligatoris; no interpretar absència de CPU/memòria com zero. `reinicis.enabled` no té implementació: ajornar fins a comprovar si el productor proporciona comptadors i si cal calcular increments. Mantenir HN-Docker sense canvis inicialment.

### 5.3. ZFS

Fitxers: collector, evaluator, discovery i zfs.yaml (642 línies).

**Actual:** tres ordres SSH (`zpool list -Hp`, `zpool status -j --json-int`, `zfs list -Hp`); pools, capacitat, errors, scrub, vdevs i datasets. Capacitat 80/90 %. Qualsevol estat de pool o vdev diferent d'ONLINE genera vermell; errors positius també. Els datasets no s'avaluen.

**Propostes:** compartir SSH amb PC Asterix, configurar connexió i timeout d'execució; validar columnes i JSON, inventari buit i comptadors absents; diferenciar DEGRADED de FAULTED/UNAVAIL; revisar scrub normal en curs, cancel·lació i antiguitat; distingir scrub/resilver i verificar semàntica de `processed`; recórrer vdevs recursivament per identificar anomalies. Eliminar datasets només si no hi ha consumidors MQTT/HA (3 a 2 ordres per cicle). L'anàlisi temporal de comptadors i la periodicitat de scrub queden pendents.

### 5.4. RRE

Fitxers: collector, evaluator, discovery i rre.yaml (341 línies).

**Actual:** resultat MQTT de l'última execució. Exit code 0 verd, 70/130 groc, altres vermell. Frescor 26/50 h. No es distingeix l'última execució de l'última còpia correcta.

**Propostes:** compartir collector MQTT amb Docker, però amb criteri de frescor propi; validar dates ISO 8601 amb zona horària i dates futures; separar errors de configuració i de dades. Confirmar codis de retorn, retain i periodicitat del productor. Estudiar si el productor pot proporcionar la data de l'última còpia correcta, sense afegir historial persistent inicialment.

### 5.5. VPN

Fitxers: collector, evaluator, discovery i vpn.yaml (264 línies).

**Actual:** Headscale HTTP, `/health`, `/version` i `/api/v1/node`; health pass i almenys un node actiu. Només s'utilitzen verd i vermell. El bloc `latencia` no té implementació.

**Propostes:** conservar urllib; centralitzar credencials i evitar carregar-les en importar el mòdul; validar JSON i camps online; diferenciar inventari buit d'adquisició fallida; consultar versió fora del cicle ordinari (3 a 2 peticions); eliminar configuració de latència no utilitzada. La connectivitat efectiva del pla de dades queda fora d'abast. No supervisar nodes individualment sense necessitat funcional.

### 5.6. PC Asterix

Fitxers: collector, evaluator, eines.py, discovery, pc-asterix.yaml i test_eines.py (1.010 línies).

**Actual:** cinc ordres SSH: hostname, sensors, snapshots Kopia, versió Kopia i estat.json de les eines. Temperatures CPU 80/100 °C, NVMe 60/70 °C, ACPI 50/60 °C. Kopia selecciona el snapshot més recent per path (6/8 h). Eines valida esquema, resultat, frescor global i individual, consistència i dates futures (30/48 h).

**Propostes:** compartir SSH amb ZFS; consultar hostname i versió fora del cicle ordinari (5 a 3 ordres); aïllar temperatures, Kopia i Eines; parametrizar identificadors de sensors; aplicar enabled general de temperatures i Kopia; validar dates i snapshots complets; mantenir detecció dinàmica de fonts, considerant el risc de desaparició d'una font. Conservar eines.py com a component específic i reutilitzar-ne la validació temporal. Afegir estat agregat Kopia. Convertir les deu proves originals a pytest.

## 6. Components transversals i arquitectura objectiu

| Component | Responsabilitat |
|---|---|
| configuration/loader.py | Carregar i validar configuració general i de serveis |
| configuration/environment.py | Càrrega explícita d'entorn i secrets, sense efectes en imports |
| collectors/mqtt_source.py | Connexió, subscripció, JSON, timeout i errors (Docker/RRE) |
| collectors/ssh_source.py | Execució SSH no interactiva, claus, host keys i timeouts (ZFS/Asterix) |
| evaluators/common.py | Llindars, severitat, incidències i validació temporal |
| publishers/mqtt.py | Connexió, publicació, QoS, retain, timeout i tancament segur |
| publishers/discovery.py | Construcció comuna de topics, IDs i atributs |
| supervisor.py | Orquestració, aïllament, disponibilitat i estat global |

Són noms i responsabilitats proposats; no cal crear abstraccions que no tinguin reutilització real.

```text
software/
├── conf/
│   ├── supervisor.yaml
│   └── serveis/                 # sis YAML actius
├── src/lgt_tic_supervisor/
│   ├── __init__.py
│   ├── main.py
│   ├── supervisor.py
│   ├── configuration/
│   │   ├── loader.py
│   │   └── environment.py
│   ├── collectors/
│   │   ├── mqtt_source.py
│   │   ├── ssh_source.py
│   │   ├── proxmox.py
│   │   ├── temperatura.py
│   │   ├── docker.py
│   │   ├── zfs.py
│   │   ├── rre.py
│   │   ├── vpn.py
│   │   └── pc_asterix.py
│   ├── evaluators/
│   │   ├── common.py
│   │   ├── proxmox.py
│   │   ├── docker.py
│   │   ├── zfs.py
│   │   ├── rre.py
│   │   ├── vpn.py
│   │   ├── pc_asterix.py
│   │   ├── eines.py
│   │   └── supervisor.py
│   └── publishers/
│       ├── mqtt.py
│       ├── discovery.py
│       └── *_discovery.py       # sis serveis i supervisor
├── tests/
├── scripts/
├── pyproject.toml
└── uv.lock
```

```mermaid
flowchart TD
    CLI[main.py] --> O[supervisor.py]
    CFG[configuration] --> O
    O --> C[Collectors específics]
    C --> MQTT[MQTT source]
    C --> SSH[SSH source]
    C --> API[API Proxmox / Headscale]
    C --> E[Evaluators específics]
    E --> COM[common.py]
    E --> O
    O --> P[mqtt.py]
    D[discovery.py i definicions específiques] --> P
    P --> HA[Home Assistant]
```

## 7. Model funcional futur de cinc nivells

La migració conservarà inicialment verd/groc/vermell. En una fase posterior s'adoptarà NORMAL (0), LOW (1), MEDIUM (2), HIGH (3), CRITICAL (4), amb agregació per màxima severitat. La codificació numèrica i el contracte MQTT definitiu s'hauran de contrastar amb LGT-Net-Supervisor. No totes les regles necessiten cinc nivells.

Disponibilitat, qualitat i activació de la regla han de ser dimensions diferenciades de la severitat. Una dada absent, una regla deshabilitada o una adquisició fallida no equivalen a NORMAL. La política d'agregació quan no hi ha dades vàlides queda pendent de definir.

### 7.1. Llindars quantitatius provisionals

| Mètrica | LOW | MEDIUM | HIGH | CRITICAL |
|---|---:|---:|---:|---:|
| Proxmox CPU/memòria (%) | 70 | 80 | 90 | 95 |
| Proxmox temperatura (°C) | 60 | 70 | 80 | 85 |
| Proxmox disc / ZFS capacitat (%) | 70 | 80 | 85 | 90 |
| Docker CPU (%) | 70 | 80 | 90 | 95 |
| Docker memòria (%) | 70 | 80 | 85 | 90 |
| RRE frescor (h) | 24 | 26 | 48 | 50 |
| Asterix CPU (°C) | 70 | 80 | 90 | 100 |
| Asterix NVMe (°C) | 50 | 60 | 65 | 70 |
| Asterix ACPI (°C) | 45 | 50 | 55 | 60 |
| Kopia frescor (h) | 4 | 6 | 7 | 8 |
| Eines frescor (h) | 24 | 30 | 42 | 48 |

Valors orientatius: s'han preservat els llindars originals d'avís com MEDIUM i crític com CRITICAL en les regles quantitatives. Cal validar periodicitat de còpies, característiques tèrmiques i càrrega habitual. Durada i histèresi només quan aportin valor.

### 7.2. Regles categòriques provisionals

| Condició | Proposta |
|---|---|
| Proxmox node offline | CRITICAL |
| VM/CT en estat anòmal; storage habilitat inactiu | HIGH |
| Docker stack múltiple amb contenidor aturat o unhealthy | HIGH |
| ZFS DEGRADED | HIGH |
| ZFS FAULTED/UNAVAIL/SUSPENDED | CRITICAL |
| ZFS scrub normal en curs | NORMAL |
| RRE execució no completada | MEDIUM |
| RRE execució fallida | HIGH |
| VPN nodes actius insuficients | HIGH |
| Headscale no saludable | CRITICAL |

Les propostes que rebaixen una incidència original vermella a HIGH o MEDIUM requereixen aprovació explícita. Els errors ZFS, la pèrdua d'integritat i la disponibilitat necessiten criteris específics; no s'aproven automàticament amb aquesta taula.

## 8. MQTT i Home Assistant

El publicador actual connecta i desconnecta per missatge, utilitza client ID fix, QoS 1 i retain. Cal revisar timeout de publicació, tancament en excepcions, disponibilitat i dades retingudes obsoletes. Una fallada de servei no ha de deixar una publicació antiga aparentment correcta. Una connexió persistent és candidata a simplificació posterior.

Durant desenvolupament, separar els topics de publicació i client IDs de producció. Proposta provisional: client `lgt-tic-supervisor-dev`, topic base `lagaliatic/dev/supervisio`, IDs Discovery `lgt_tic_dev_*`. Discovery desactivat inicialment. Els topics d'adquisició dels productors existents es mantenen. No publicar ni esborrar missatges retinguts de producció durant proves.

| Servei | Discovery: proposta posterior |
|---|---|
| Proxmox | Conservar resum, CPU, memòria, temperatura, uptime i incidències; detall en atributs |
| Docker | Conservar estat, CPU, memòria, contenidors i incidències; bytes de memòria opcionals |
| ZFS | Estat global, incidències, estat i capacitat per pool; errors i scrub en atributs si no cal històric individual |
| RRE | Estat, incidències, última execució; exit code i motiu en atributs; última còpia correcta si disponible |
| VPN | Estat, Headscale, nodes actius i incidències; versió i nodes inactius en atributs |
| PC Asterix | Estat, incidències, tres temperatures, estat Kopia, estat Eines, darrera execució i antiguitat Eines |

Abans de retirar entitats, revisar dashboards, automatitzacions i consumidors MQTT. Els textos llargs d'incidències han d'anar en atributs, no en l'estat del sensor. La simplificació de Discovery no forma part de la incorporació inicial.

## 9. Planificació i estimació

### 9.1. Subfites de la Fita 01.4

| Subfita | Activitat | Estat |
|---|---|---|
| 01.4.1 | Inventari | Completada |
| 01.4.2 | Revisió arquitectura i sis subsistemes | Completada |
| 01.4.3 | Classificació i aprovació d'exclusions | Completada |
| 01.4.4 | Incorporació selectiva | Completada |
| 01.4.5 | Adaptació imports, configuració i dependències | Completada |
| 01.4.6 | Proves | Completada |
| 01.4.7 | Validació tècnica | Completada |
| 01.4.8 | Actualització documental i commit | Document actualitzat; commit pendent |

### 9.2. Seqüència de treball

1. Incorporació: copiar només els candidats aprovats, adaptar imports al paquet, configurar rutes i entorn, preservar regles i payloads originals, aïllar publicació de desenvolupament. Validar equivalència funcional.
2. Consolidació posterior: compartir MQTT/SSH, llindars i dates, simplificar orquestració i Discovery, reforçar disponibilitat i qualitat. Validar regressions després de cada canvi.
3. Migració funcional posterior: aprovar severitats i llindars, adaptar regles, contracte MQTT i HA. Validar els cinc nivells i les transicions.
4. Implantació: planificar coexistència, servei systemd, secrets, permisos, rollback i canvi de consumidors. No executar encara.

### 9.3. Esforç específic orientatiu

| Subsistema | Mínim | Màxim |
|---|---:|---:|
| Proxmox | 3 h 45 min | 7 h |
| Docker | 2 h 35 min | 4 h 55 min |
| ZFS | 3 h 10 min | 6 h |
| RRE | 2 h 5 min | 3 h 50 min |
| VPN | 1 h 40 min | 3 h 5 min |
| PC Asterix | 3 h 40 min | 7 h 20 min |
| **Total** | **16 h 55 min** | **32 h 10 min** |

Suma dels rangs globals de les revisions parcials, no mesura de temps real ni estimació exclusiva de la Fita 01.4. Corregeix el màxim de 32 h 35 min indicat en el resum visual anterior. Els rangs inclouen adaptació, simplificació, canvi de nivells i proves específiques; no inclouen infraestructura comuna, integració global, implantació ni ampliacions dels productors. Cal reestimar per fase després d'aprovar l'abast, ja que els desglossaments parcials no són completament consistents i hi pot haver solapaments.

## 10. Pla de proves i criteris d'acceptació

- Importar tots els mòduls sense connexions ni secrets obligatoris en temps d'importació.
- Executar `uv run pytest` des de software; convertir les deu proves originals d'Eines (10/10 superades també en el nou entorn amb pytest).
- Preparar fixtures de dades representatives i provar regles originals, límits, absència de camps, errors de format i desactivació. Comparar resultats amb HN-Supervisor.
- Simular errors MQTT, SSH, HTTP i API; comprovar aïllament per servei i tancament de recursos.
- Verificar publicació només en namespace de desenvolupament, sense Discovery de producció.
- Validar adquisició real dels sis serveis quan l'entorn i els permisos estiguin preparats; comprovar diversos cicles i recuperació després d'una fallada.
- Documentar resultats, incidències i diferències intencionades. Comprovar `git status` i fer commit des d'Antigravity quan l'usuari validi la fita.

## 11. Decisions pendents i limitacions

- Classificació aplicada a la incorporació; verificar consumidors externs de configuracions, datasets i entitats HA.
- Confirmar payloads i frescor de Docker/RRE, codis RRE i disponibilitat de l'última còpia correcta.
- Verificar versió/format ZFS, topologia, periodicitat scrub i semàntica de comptadors.
- Verificar API Headscale, sensors d'Asterix, snapshots complets i periodicitat de Kopia/Eines.
- Aprovar model de disponibilitat, llindars, severitats, namespaces i contracte de publicació.
- Quantificar components comuns i implantació després de fixar l'abast.

La revisió inicial va ser estàtica. La incorporació i les proves automatitzades posteriors s'han completat, sense adquisicions contra sistemes reals. Les propostes de consolidació i cinc nivells dels apartats anteriors no són funcionalitats implementades.

## 12. Actuacions realitzades

### 12.1. Incorporació i adaptació

- Còpia selectiva dels sis serveis, components auxiliars, sis YAML i proves d'Eines; exclusió de versions històriques i configuracions no utilitzades pel flux actual.
- Imports absoluts sota `lgt_tic_supervisor`; configuració agrupada a `configuration/`.
- Càrrega explícita de l'entorn a l'arrencada amb `carregar_entorn()`, sense sobreescriure variables existents. Fitxer per defecte `software/.env`, configurable amb `LGT_TIC_SUPERVISOR_ENV_FILE`.
- Directori `software/conf` configurable amb `LGT_TIC_SUPERVISOR_CONFIG_DIR`; sis YAML a `conf/serveis/`. Eliminació de les rutes antigues `/opt/hn-supervisor` i `/etc/hn-supervisor`.
- VPN: lectura de credencials en adquirir dades, no en importar el mòdul; error controlat si manquen variables.
- Punt d'entrada `lgt-tic-supervisor = "lgt_tic_supervisor.main:main"`; dependències declarades i lock verificat.
- Es mantenen els tres nivells originals (`verd`, `groc`, `vermell`), payloads i interval d'espera de 60 s. No s'ha redissenyat l'orquestració.

### 12.2. Aïllament MQTT

`configuration/mqtt.py` restringeix la publicació al topic base `lagaliatic/dev/supervisio` i al client ID `lgt-tic-supervisor-dev`. Discovery no es pot activar en aquesta fase. El publicador valida el topic abans de crear el client, manté QoS 1 i retain, comprova els retorns de connexió/publicació i la confirmació amb timeout de 10 s, i tanca recursos en els camins d'error previstos. El timeout no limita tota la durada de connexió i publicació.

Es mantenen els topics d'adquisició `homenetwork/recollida/docker` i `homenetwork/recollida/rre`. Els set mòduls Discovery antics es conserven deshabilitats. L'aïllament s'ha comprovat amb mocks; les ACL del broker i les connexions reals no s'han verificat.

### 12.3. Proves automatitzades

| Fitxer | Proves superades | Abast |
|---|---:|---|
| `test_mqtt_isolation.py` | 10 | Cicle complet simulat, topics, configuració prohibida, errors de connexió/publicació i timeout |
| `test_eines.py` | 10 | Conversió a pytest dels casos originals d'Eines |
| `test_configuration.py` | 13 | Rutes, entorn, prioritat de variables i sis YAML |
| `test_supervisor.py` | 12 | Agregació dels tres nivells i estats desconeguts |
| `test_service_isolation.py` | 9 | Sis errors d'adquisició independents, error d'avaluació Docker, error de publicació ZFS i fallada dels sis serveis |
| **Total** | **54** | **54/54 correctes** |

Els casos d'aïllament comproven que els altres serveis continuen, l'estat global és vermell i s'intenta publicar estat global i uptime abans de l'espera següent. No són proves d'adquisició real ni de totes les regles dels sis avaluadors.

## 13. Validació tècnica final — 16 de desembre de 2026

| Comprovació | Resultat |
|---|---|
| Python / uv | 3.14.10 / 0.13.7 |
| Dependències directes | paho-mqtt 2.2.0, proxmoxer 2.3.0, python-dotenv 1.2.4, pyyaml 6.0.5, requests 2.34.2 |
| pytest | 9.2.0 |
| `uv lock --check` i `uv sync --locked` | Correctes; 16 paquets resolts |
| `compileall -q src tests` | Sense errors |
| Importació recursiva | 31/31 mòduls i subpaquets, més el paquet arrel |
| `uv run pytest -q` | 54 passed in 0.14s |
| `git diff --check` | Sense errors en els fitxers seguits modificats |
| Exclusió Git | `.env`, `.venv/`, `.pytest_cache/`, `__pycache__/` correctament ignorats |
| Fitxers seguits sensibles/generats | Cap coincidència amb el filtre aplicat; no equival a una auditoria de secrets |

Recompte previ al commit: 43 fitxers nous dins `software/` (31 mòduls/subpaquets Python, sis YAML, cinc fitxers de proves i `.env.example`), un document nou i dos fitxers existents modificats (`pyproject.toml` i `__init__.py`): 46 fitxers previstos. Cal revisar l'índex després d'afegir-los, perquè `git diff --check` anterior no inclou fitxers no seguits.

## 14. Limitacions i treball posterior

- Parametritzar hosts, usuaris, claus SSH i timeouts de ZFS i PC Asterix abans de proves reals; revisar TLS de Proxmox i permisos.
- Consolidar adquisició MQTT/SSH, validació de dades i gestió de disponibilitat. Les dades retingudes d'un servei fallit poden continuar aparentment vigents.
- Les excepcions de servei estan aïllades, però les fallades d'arrencada, publicació global o uptime poden interrompre el Supervisor. Una adquisició bloquejada pot retardar el cicle seqüencial.
- L'agregador original retorna verd quan no rep cap estat reconegut; cal revisar aquesta semàntica en la futura gestió de disponibilitat.
- Aprovar els cinc nivells, llindars, contracte MQTT i Discovery abans de modificar-los. Revisar consumidors i entitats HA abans de retirar-los.
- Validar amb equips reals i diversos cicles, credencials, permisos i ACL del broker. No s'ha executat el Supervisor contra producció en aquesta fita.

## 15. Tancament i proper pas

La incorporació selectiva, adaptació i validació tècnica han finalitzat. Resta revisar els fitxers a l'índex Git i fer el commit des d'Antigravity. Missatge proposat: `Fita 01.4 - Revisio i incorporacio del codi font`. El hash es confirmarà després del commit.

La fase següent haurà de definir i aprovar l'abast de la consolidació arquitectònica abans de la migració funcional als cinc nivells i la implantació.
