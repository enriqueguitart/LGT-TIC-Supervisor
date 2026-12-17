# Fita 01.5.3 — Revisió i consolidació de la configuració i les credencials

**Projecte:** LGT-TIC-Supervisor  
**Data:** 17 de desembre de 2026  
**Estat:** implementació i validació de desenvolupament finalitzades; commit pendent.  
**Punt de partida:** Fita 01.5.2 (`ee9e3e4`).

## 1. Objectius i abast

Consolidar la configuració, separar credencials i paràmetres funcionals, reutilitzar els mecanismes d'adquisició i aïllar els errors dels serveis i de publicació. Es mantenen els tres nivells verd, groc i vermell, el registre explícit de serveis i els formats de publicació, amb el canvi semàntic de la memòria QEMU descrit a D08. La migració als cinc nivells queda fora de l'abast.

## 2. Decisions aprovades

| ID | Decisió | Resultat |
|---|---|---|
| D01 | YAML per a configuració funcional; entorn per a connexions, credencials i paràmetres operatius; claus externes | Implementada |
| D02 | Validació de connexions quan el servei les necessita | Implementada |
| D03 | Adquisició SSH i MQTT compartida, sense abstracció genèrica innecessària | Implementada |
| D04 | Temperatura Proxmox remota per SSH i associada al node configurat | Validada |
| D05 | Separació de l'estat supervisat dels errors de publicació | Implementada i provada |
| D06 | Manteniment dels tres nivells i criteris existents, amb l'excepció posterior D08 | Implementada |
| D07 | Verificació TLS Proxmox amb CA específica opcional | Validada |
| D08 | Eliminació de Guest Agent exec, rol PVEAuditor i memòria QEMU informativa | Validada |

## 3. Implementació

### 3.1. Blocs A–C: configuració

- `configuration/loader.py`: càrrega YAML centralitzada i validació estructural; errors explícits per fitxer absent, il·legible, buit o amb estructura incorrecta. No és una validació exhaustiva de l'esquema funcional.
- `configuration/supervisor.py`: interval configurable (`SUPERVISOR_INTERVAL`, 60 s per defecte), enter positiu.
- `configuration/connections.py`: configuracions tipades de MQTT, Proxmox, SSH i Headscale; validació de camps obligatoris, ports, booleans i fitxers de claus. Secrets exclosos de la representació de les configuracions.
- `configuration/environment.py`: càrrega dotenv sense sobreescriure variables preexistents; avís si el fitxer explícit no existeix.
- Es mantenen `LGT_TIC_SUPERVISOR_CONFIG_DIR` i `LGT_TIC_SUPERVISOR_ENV_FILE` per configurar ubicacions externes.
- Es mantenen els YAML funcionals i el registre explícit de serveis.

### 3.2. Blocs D–F: adquisició i publicació

- `acquisition/ssh.py`: execució SSH compartida, BatchMode, IdentitiesOnly, StrictHostKeyChecking, timeout de connexió i timeout total; errors contextualitzats.
- `acquisition/mqtt.py`: recepció compartida amb QoS 1, espera limitada, validació JSON com a diccionari, propagació d'errors de callbacks i neteja de connexions.
- Docker i RRE reutilitzen MQTT; ZFS i PC Asterix reutilitzen SSH. Els topics d'adquisició i el camí remot d'Eines són configurables.
- Proxmox i Headscale utilitzen configuracions centralitzades. Headscale exigeix HTTPS.
- El publisher utilitza configuració tipada, confirmació de publicació QoS 1 i neteja de recursos.
- Es preserven les proteccions de desenvolupament: topic base `lagaliatic/dev/supervisio`, client ID `lgt-tic-supervisor-dev` i Discovery desactivat.

### 3.3. Bloc G: aïllament d'errors

| Error | Comportament |
|---|---|
| Directori general de serveis absent o configuració global invàlida | Aturada de la inicialització |
| YAML individual absent o invàlid | Servei no disponible, estat global afectat; altres serveis continuen |
| Configuració de connexió, adquisició o avaluació | Estat vermell del servei i registre de l'error |
| Construcció del payload o publicació individual | Es conserva l'estat avaluat; error registrat |
| Publicació global d'estat o uptime | Errors independents; el cicle no s'interromp |

Les configuracions YAML es carreguen a l'inici; cal reiniciar per aplicar correccions. No s'incorporen cues ni reintents immediats de publicació. Les proves de recuperació en cicles consecutius són simulades.

### 3.4. D07: TLS Proxmox

`PROXMOX_VERIFY_SSL` és true per defecte. `PROXMOX_CA_FILE` permet indicar una CA externa llegible, transmesa a proxmoxer/requests. La combinació de CA explícita i verificació desactivada es rebutja. La CA del clúster es va copiar a l'entorn de desenvolupament i se'n va comprovar l'empremta. La connexió autenticada HTTPS ha funcionat amb verificació activa, sense modificar la confiança global del sistema.

### 3.5. D08: supervisió Proxmox

S'elimina l'execució de comandes dins les VM via Guest Agent. El nou usuari `lgt-tic-supervisor@pve` i el token de desenvolupament `dev` amb separació de privilegis utilitzen PVEAuditor. No s'ha modificat l'usuari de l'HN-Supervisor.

La memòria QEMU obtinguda de l'API és informativa: es manté `memoria_pct` però no genera incidències per llindars. Les VM en execució són verdes, les aturades tenen estat no avaluat (`None`) i els altres estats generen incidència vermella. La memòria del node físic i dels LXC continua avaluant-se amb els llindars existents. Docker disposa de supervisió interna pròpia per MQTT.

La temperatura es consulta remotament per SSH únicament per al node configurat. Si no està disponible, es retorna None. Els privilegis SSH són independents dels de l'API i encara requereixen revisió.

## 4. Configuració i seguretat

La plantilla `.env.example` documenta els blocs SUPERVISOR, MQTT de publicació i adquisició, Proxmox API i SSH, PC Asterix SSH i Headscale. Les credencials reals no formen part del document ni del repositori. La clau de desenvolupament SSH i la CA es mantenen fora del repositori.

S'ha ampliat `.gitignore` per excloure directoris de credencials, claus SSH habituals i fitxers `.key` i `.pem`. El `.env` local està ignorat i té permisos 600. La cerca final de noms sensibles entre els fitxers seguits només retorna `.env.example`; això no constitueix una auditoria exhaustiva de secrets o de l'historial Git.

## 5. Validació

### 5.1. Proves automatitzades

| Indicador | Resultat |
|---|---:|
| Proves inicials | 61 |
| Proves finals | 286 |
| Increment | 225 |
| Temps final | 0,44 s |

Les proves cobreixen configuració, adquisició SSH/MQTT, collectors, publisher, avaluació Proxmox, aïllament i recuperació simulada. No s'han introduït noves dependències.

### 5.2. Validació individual amb dades reals

| Servei | Protocol | Temps (s) | Resultat |
|---|---|---:|---|
| PC Asterix | SSH | 1,497 | Correcte; Eines disponible |
| Proxmox | HTTPS + SSH | 0,488 | Correcte; 3 VM, 3 LXC, 7 storages |
| ZFS | SSH | 0,401 | Correcte; 2 pools, 36 datasets |
| VPN | HTTPS | 0,263 | Correcte; health pass, 3 nodes actius, 6 inactius |
| RRE | MQTT | 0,047 | Correcte; backup verd, exit code 0 |
| Docker | MQTT | 0,046 | Correcte; recursos i contenidors |

Proxmox VE 9.3.1: connexió API autenticada en 0,049 s; node HN-pve01 online, CPU 7 %, memòria 77,3 %, temperatura 25 °C. Les tres VM i els tres LXC s'han avaluat en verd, sense incidències. Docker presenta memòria QEMU informativa del 88,9 %, sense falsa alarma per aquest valor.

### 5.3. MQTT i cicle integral

Publicació de diagnòstic al broker de desenvolupament, QoS 1, sense retenció: 0,003 s, recepció confirmada. Discovery desactivat.

Cicle integral del 17/12/2026:

| Indicador | Resultat |
|---|---|
| Serveis registrats / configuracions vàlides | 6 / 6 |
| Publicacions individuals | 6 correctes segons logs |
| Publicacions globals | 2 sense errors registrats |
| Estat dels sis serveis i global | Verd |
| Durada | 2,845 s |
| Interval configurat | 60 s |
| Relació durada / interval | 4,74 % |

El bucle espera l'interval després del cicle: la periodicitat efectiva en aquestes condicions seria aproximadament 62,845 s. No s'ha verificat independentment la recepció dels vuit missatges operatius, ni una caiguda real del broker.

### 5.4. Auditoria final del repositori

19 fitxers seguits modificats i 18 fitxers nous (37 fitxers abans d'incorporar aquest document). El diff dels fitxers seguits conté 1.073 insercions i 449 eliminacions; no inclou els fitxers nous. Les 286 proves finals han passat. La sortida aportada no mostra errors de diff, però no inclou el detall complet de les comprovacions de lock i compilació finals.

## 6. Actuacions pendents i limitacions

- Revisar el mínim privilegi SSH: la clau de desenvolupament té accés root a Proxmox; `restrict` no limita les comandes executables. Retirar o substituir l'autorització quan deixi de ser necessària.
- Definir credencials independents de producció, expiració i rotació de tokens; revisar la reutilització temporal de la clau Headscale i de les credencials MQTT d'adquisició.
- Validar ubicacions, permisos, known_hosts i CA en l'entorn definitiu.
- Revisar els consumidors externs de `memoria_pct` QEMU i la supervisió interna de HomeAssistant i MovistarCloud, ara sense avaluació de memòria interna per Proxmox.
- Definir disponibilitat i caducitat de dades: un error d'adquisició pot deixar un payload individual retingut anterior al broker.
- Validar recepció operativa MQTT i comportament sostingut en producció; mantenir les proteccions d'aïllament fins a la fita de desplegament.
- Migrar posteriorment als cinc nivells de supervisió del model LGT.

## 7. Tancament

Els blocs A–G, D07, D08 i les validacions H.1–H.3 es consideren completats en desenvolupament. H.4 queda documentat amb aquest informe. H.5 requereix revisar i incorporar els fitxers al commit mitjançant Antigravity i verificar l'estat final del repositori.

Missatge de commit proposat:

`Fita 01.5.3 - Revisio i consolidacio de la configuracio i les credencials`

La fita no implica autorització de desplegament a producció ni finalització de les actuacions de seguretat pendents.
