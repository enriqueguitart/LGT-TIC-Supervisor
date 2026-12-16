# Fita 01.5.2 — Simplificació de l'orquestració del Supervisor

**Projecte:** LGT-TIC-Supervisor  
**Data:** 16 de desembre de 2026  
**Estat:** Completada  
**Validació:** 61 proves automatitzades superades

## 1. Objectiu

Simplificar l'orquestració del Supervisor LagaliaTIC mitjançant la separació de les responsabilitats d'inicialització, definició dels serveis i execució dels cicles de supervisió.

La refactorització es realitza preservant el comportament funcional existent, els contractes de publicació MQTT i les garanties d'aïllament de l'entorn de desenvolupament.

## 2. Situació inicial

El fitxer `main.py` concentrava les responsabilitats següents:

- Inicialització de l'entorn.
- Càrrega de configuracions.
- Inicialització del Discovery.
- Execució individual dels sis serveis.
- Gestió d'excepcions.
- Consolidació de l'estat global.
- Publicació MQTT.
- Control de la periodicitat.

Aquesta estructura generava duplicació de codi i un acoblament directe entre l'orquestració i els serveis supervisats.

## 3. Arquitectura implementada

```text
src/lgt_tic_supervisor/
├── main.py
├── core/
│   ├── __init__.py
│   ├── models.py
│   ├── services.py
│   └── supervisor.py
├── configuration/
├── collectors/
├── evaluators/
└── publishers/
```

### 3.1. Relació entre components

```mermaid
flowchart TD
    MAIN["main.py"]
    CONF["configuration/"]
    CAT["core/services.py"]
    MODEL["core/models.py"]
    MOTOR["core/supervisor.py"]
    COL["collectors/"]
    EVA["evaluators/"]
    PUB["publishers/"]
    HA["MQTT / Home Assistant"]

    MAIN --> CONF
    MAIN --> CAT
    MAIN --> MOTOR
    CAT --> MODEL
    CAT --> COL
    CAT --> EVA
    CAT --> PUB
    MOTOR --> MODEL
    MOTOR -->|Adquisició| COL
    MOTOR -->|Avaluació| EVA
    MOTOR -->|Publicació| PUB
    PUB --> HA
```

## 4. Components del nucli

### 4.1. models.py

Defineix el contracte comú dels serveis mitjançant una dataclass immutable.

El model `Servei` incorpora:

- Identificador.
- Nom descriptiu.
- Fitxer de configuració.
- Funció d'adquisició.
- Funció d'avaluació.
- Funció Discovery.
- Constructor opcional del payload.

### 4.2. services.py

Centralitza el catàleg estàtic dels serveis supervisats.

L'ordre d'execució es manté respecte de la implementació original:

1. Proxmox.
2. Docker.
3. ZFS.
4. RRE.
5. VPN.
6. PC Asterix.

El catàleg es genera mitjançant la funció `obtenir_serveis()`.

El servei PC Asterix incorpora un constructor específic del payload per preservar el contracte MQTT existent.

### 4.3. supervisor.py

Implementa el motor comú d'execució.

Funcions principals:

- `construir_payload()`: genera el payload estàndard.
- `executar_servei()`: executa l'adquisició, l'avaluació i la publicació.
- `executar_cicle()`: executa els serveis, gestiona les excepcions individuals i consolida l'estat global.

El motor no incorpora condicionals ni dependències directes dels serveis concrets.

### 4.4. main.py

Es limita a les responsabilitats del punt d'entrada:

- Inicialització del registre d'activitat.
- Càrrega de l'entorn.
- Validació de la configuració MQTT.
- Obtenció del catàleg de serveis.
- Càrrega dels fitxers YAML.
- Inicialització del Discovery.
- Execució periòdica dels cicles.

## 5. Flux d'execució

```mermaid
flowchart TD
    A["Inicialització"]
    B["Càrrega del catàleg i configuracions"]
    C["Inicialització Discovery"]
    D["Següent servei"]
    E["Adquisició"]
    F["Avaluació"]
    G["Construcció del payload"]
    H["Publicació MQTT"]
    I["Registrar estat del servei"]
    J["Registrar estat vermell"]
    K{"Queden serveis?"}
    L["Consolidació estat global"]
    M["Publicació estat global i uptime"]
    N["Espera de 60 segons"]

    A --> B --> C --> D
    D --> E --> F --> G --> H --> I
    E -. Excepció .-> J
    F -. Excepció .-> J
    G -. Excepció .-> J
    H -. Excepció .-> J
    I --> K
    J --> K
    K -->|Sí| D
    K -->|No| L
    L --> M --> N --> D
```

## 6. Compatibilitat funcional

Es mantenen:

- Els sis serveis originals.
- L'ordre d'execució.
- L'interval de supervisió de 60 segons.
- Els fitxers de configuració.
- Els identificadors i topics MQTT.
- Els formats dels payloads.
- Els tres nivells de severitat originals.
- L'aïllament dels errors individuals.
- Les restriccions MQTT de l'entorn de desenvolupament.
- La publicació de l'estat global i l'uptime.

S'incorpora el sistema estàndard de logging de Python en substitució dels mecanismes de registre de l'orquestració original.

## 7. Validació

### 7.1. Adaptació de les proves existents

S'han adaptat els punts de substitució de dependències dels fitxers:

- `tests/test_service_isolation.py`
- `tests/test_mqtt_isolation.py`

L'adaptació respon a la nova ubicació dels components dins del nucli.

### 7.2. Noves proves

S'incorpora `tests/test_core.py`, amb set proves:

1. Catàleg de serveis.
2. Unicitat dels identificadors.
3. Correspondència dels fitxers de configuració.
4. Payload estàndard.
5. Payload específic de PC Asterix.
6. Execució estàndard d'un servei.
7. Execució amb constructor de payload personalitzat.

### 7.3. Resultats

| Indicador | Resultat |
|---|---:|
| Proves originals superades | 54 |
| Noves proves superades | 7 |
| Total de proves superades | 61 |
| Errors | 0 |
| Temps d'execució | 0,14 s |

La validació automatitzada es realitza sense connexions als dispositius reals ni al broker MQTT de producció.

## 8. Balanç de la refactorització

| Indicador | Inicial | Final |
|---|---:|---:|
| Línies de main.py | 276 | 107 |
| Línies del nou nucli | 0 | 262 |
| Total de línies d'orquestració i nucli | 276 | 369 |
| Funcions específiques d'execució | 6 | 0 |
| Proves automatitzades | 54 | 61 |

La mida del punt d'entrada es redueix un 61,2 %.

El conjunt del codi d'orquestració augmenta en 93 línies a conseqüència de la separació de responsabilitats, la definició explícita dels contractes i el catàleg de serveis.

La simplificació assolida és principalment arquitectònica i no una reducció absoluta del volum de codi.

## 9. Aspectes pendents

Queden fora de l'abast d'aquesta fita:

- Consolidació de la configuració i les credencials.
- Revisió dels collectors.
- Revisió dels models de dades i el processament.
- Harmonització dels nivells de severitat.
- Optimització de les connexions MQTT.
- Gestió de les publicacions globals fallides.
- Tractament dels estats individuals obsolets.
- Validació amb dispositius reals.
- Desplegament en producció.

## 10. Conclusions

La Fita 01.5.2 estableix un nucli d'execució comú, desacoblat dels serveis concrets i verificable mitjançant proves unitàries.

La nova arquitectura facilita la revisió progressiva dels components del Supervisor sense necessitat de modificar repetidament el punt d'entrada de l'aplicació.

La fita es considera completada pel que fa a la implementació i la validació automatitzada.

La següent actuació correspon a la Fita 01.5.3 — Revisió i consolidació de la configuració i les credencials.
